"""The pure-Python importer's extraction: the call shape and the IO of the user's class, read
statically (MVP-D-010, R-FUNC-IMP-004, R-FUNC-IMP-019). Nothing in the code directory is imported.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import griffe

from servemi.importers.python.code import skip_directory
from servemi.importers.python.typemap import FieldInfo, TypeMapper, Unreadable, Unrepresentable
from servemi.importers.python.venv import imported_modules, read_venv
from servemi.importing.example_facts import Fact, PythonFact, TensorFact, observe, schema_from_value
from servemi.importing.example_facts import Unreadable as UnreadableFact
from servemi.interfaces import Extraction
from servemi_spec.integrity import sha256_file
from servemi_spec.names import ENTRY as ENTRY_PATTERN
from servemi_spec.yamlconf import Assignment, FieldPath, assignments_from_mapping

__all__ = ["CallShape", "extract", "griffe_version"]

STEPS_MODULE = "_servemi_steps"
EXTRACTED = "extracted"
_IGNORED_FOR_DETECTION = re.compile(r"^(tests?|conftest|test_.*)$")

log = logging.getLogger("servemi")


@dataclass
class ClassRef:
    module: str
    name: str


@dataclass
class CallShape:
    """What the steps module needs to know about the user's class (MVP-D-009)."""

    entry: str
    cls: ClassRef
    init_params: dict[str, ClassRef | None] = field(default_factory=dict)  # artifact_paths / inference_args
    inputs_mode: str = "named"  # named | class
    input_names: list[str] = field(default_factory=list)
    inputs_cls: ClassRef | None = None
    parameters_cls: ClassRef | None = None
    takes_parameters: bool = False
    return_form: str | None = None  # model | value | dict
    artifact_names: list[str] | None = None


def griffe_version() -> str:
    from importlib.metadata import version

    try:
        return version("griffelib")
    except Exception:  # noqa: BLE001
        return version("griffe")


def top_level_names(root: Path, skip: tuple[Path, ...]) -> list[str]:
    names: list[str] = []
    for path in sorted(root.iterdir()):
        if path.is_file() and path.suffix == ".py" and path.stem.isidentifier():
            names.append(path.stem)
        elif (
            path.is_dir()
            and path.name.isidentifier()
            and not skip_directory(path, skip)
            and any(path.rglob("*.py"))
        ):
            names.append(path.name)
    return names


def load_code(root: Path, skip: tuple[Path, ...], errors: list[str]) -> griffe.ModulesCollection:
    logging.getLogger("griffe").setLevel(logging.CRITICAL)
    loader = griffe.GriffeLoader(search_paths=[root], allow_inspection=False)
    for name in top_level_names(root, skip):
        try:
            loader.load(name)
        except Exception as error:  # noqa: BLE001 - a file griffe can't parse is an error in the code
            errors.append(f"{name}: can't read the code ({type(error).__name__}: {error})")
    try:
        loader.resolve_aliases(implicit=True, external=False)
    except Exception:  # noqa: BLE001 - an alias that doesn't resolve is reported where it is used
        pass
    return loader.modules_collection


def _classes(obj: Any, found: list[Any]) -> None:
    for member in obj.members.values():
        if isinstance(member, griffe.Alias):
            continue
        if isinstance(member, griffe.Class):
            found.append(member)
            _classes(member, found)
        elif isinstance(member, griffe.Module):
            _classes(member, found)


def _with_predict(modules: griffe.ModulesCollection) -> list[Any]:
    found: list[Any] = []
    for module in list(modules.members.values()):
        _classes(module, found)
    return [
        c
        for c in found
        if "predict" in c.members
        and not any(_IGNORED_FOR_DETECTION.match(part) for part in c.module.path.split("."))
    ]


def _find_entry(modules: griffe.ModulesCollection, entry: str) -> Any:
    module_path, _, class_name = entry.partition(":")
    try:
        module = modules[module_path]
    except KeyError:
        raise Unrepresentable(f"importer.entry: no module `{module_path}` in the code directory") from None
    member = module.members.get(class_name)
    target = TypeMapper.final(member) if member is not None else None
    if not isinstance(target, griffe.Class):
        raise Unrepresentable(f"importer.entry: module `{module_path}` has no class `{class_name}`")
    return target


def _ref(cls: Any) -> ClassRef:
    return ClassRef(cls.module.path, cls.name)


def _add(extraction: Extraction, path: FieldPath, value: Any) -> None:
    if isinstance(value, dict):
        extraction.extracted.extend(assignments_from_mapping(value, EXTRACTED, prefix=path))
        if not value:
            extraction.extracted.append(Assignment(path, {}, EXTRACTED))
    else:
        extraction.extracted.append(Assignment(path, value, EXTRACTED))


def _observe_examples(examples: Any, root: Path) -> tuple[dict[str, Fact], dict[str, Fact]]:
    """What the first example (and the first with a response) say about the inputs and the outputs."""
    inputs: dict[str, Fact] = {}
    outputs: dict[str, Fact] = {}
    if not isinstance(examples, list):
        return inputs, outputs
    for example in examples:
        request = example.get("request") if isinstance(example, dict) else None
        if isinstance(request, dict) and isinstance(request.get("inputs"), dict) and not inputs:
            inputs = {name: observe(value, root) for name, value in request["inputs"].items()}
        response = example.get("response") if isinstance(example, dict) else None
        if isinstance(response, dict) and isinstance(response.get("outputs"), dict):
            outputs = {name: observe(value, root) for name, value in response["outputs"].items()}
            break
    return inputs, outputs


class _Extractor:
    def __init__(self, root: Path, config: Any, given: dict[str, Any], skip: tuple[Path, ...]) -> None:
        self.root = root
        self.config = config
        self.out = Extraction()
        self.errors = self.out.errors
        self.skip = skip
        self.mapper = TypeMapper(root)
        self.example_inputs, self.example_outputs = _observe_examples(given.get("examples"), root)
        self.shape: CallShape | None = None

    # --- entry ---------------------------------------------------------------------------------

    def run(self) -> Extraction:
        modules = load_code(self.root, self.skip, self.errors)
        if self.errors:
            return self.out
        cls = self._entry_class(modules)
        if cls is None:
            return self.out
        try:
            self._extract_class(cls)
        except Unrepresentable as error:
            self.errors.append(str(error))
        self.out.state = self.shape
        self._drop_redundant_empties()
        return self.out

    def _drop_redundant_empties(self) -> None:
        """An empty mapping only makes sure the mapping exists: not needed once it has entries."""
        paths = [a.path for a in self.out.extracted]
        self.out.extracted = [
            a
            for a in self.out.extracted
            if not (a.value == {} and any(len(p) > len(a.path) and p[: len(a.path)] == a.path for p in paths))
        ]

    def _entry_class(self, modules: griffe.ModulesCollection) -> Any:
        entry = self.config.entry
        try:
            if entry is not None:
                if not ENTRY_PATTERN.match(entry):
                    raise Unrepresentable(
                        f"importer.entry: {entry!r} isn't `module:Class` (expected module.path:ClassName)"
                    )
                return _find_entry(modules, entry)
            found = _with_predict(modules)
            if len(found) == 1:
                cls = found[0]
                self.out.importer.append(
                    Assignment(("importer", "entry"), f"{cls.module.path}:{cls.name}", EXTRACTED)
                )
                return cls
            reason = (
                "no class with a `predict` method in the code directory"
                if not found
                else "several classes have a `predict` method ("
                + ", ".join(f"{c.module.path}:{c.name}" for c in found)
                + ")"
            )
            self.out.notes[("importer", "entry")] = f"{reason}; set importer.entry to `module:Class`"
            return None
        except Unrepresentable as error:
            self.errors.append(str(error))
            return None

    # --- the class -----------------------------------------------------------------------------

    def _method(self, cls: Any, name: str) -> Any:
        for owner in reversed(self.mapper.chain(cls)):
            member = owner.members.get(name)
            if isinstance(member, griffe.Function):
                return member
        return None

    def _extract_class(self, cls: Any) -> None:
        mapper, out = self.mapper, self.out
        entry = f"{cls.module.path}:{cls.name}"
        self.shape = CallShape(entry=entry, cls=_ref(cls))
        _add(out, ("model", "code", "dir"), "code")
        _add(out, ("model", "code", "entry"), entry)
        _add(out, ("model", "code", "steps"), STEPS_MODULE)
        out.defaults.append(
            (Assignment(("io", "batched"), False, "default"), "a pure-Python model takes one item at a time")
        )
        out.suggestions[("environment", "python")] = ">=3.11"
        self._suggest_environment()

        try:
            mapper.chain(cls)
        except Unreadable as reason:
            raise Unrepresentable(f"{mapper.where(cls)}: {reason}") from None
        predict = self._method(cls, "predict")
        if predict is None:
            raise Unrepresentable(f"{mapper.where(cls)}: `{cls.name}` has no `predict` method")
        init = self._method(cls, "__init__")
        read = self.config.extract_io

        self._init(init, read)
        inputs_info, parameters_info = self._predict_arguments(predict)
        self._inputs(inputs_info, read, predict)
        self._parameters(parameters_info, read)
        self._outputs(predict, read)
        if read:
            _add(out, ("$defs",), dict(mapper.defs))
        else:
            out.defaults.append((Assignment(("$defs",), {}, "default"), "no records"))

    # --- __init__ ------------------------------------------------------------------------------

    def _init(self, init: Any, read: bool) -> None:
        mapper, out, shape = self.mapper, self.out, self.shape
        assert shape is not None
        names: list[str] | None = []
        if init is not None:
            for parameter in list(init.parameters)[1:]:
                if parameter.name not in ("artifact_paths", "inference_args"):
                    raise Unrepresentable(
                        f"{mapper.where(init)}: `__init__` takes `{parameter.name}`; it can only take "
                        "`artifact_paths` and `inference_args`"
                    )
                shape.init_params[parameter.name] = None
        # artifact paths: the names must equal the spec's artifacts
        if "artifact_paths" in shape.init_params:
            names = self._artifact_names(init)
        shape.artifact_names = names
        if names is not None:
            _add(out, ("artifacts",), {})
            for name in names:
                out.notes[("artifacts", name)] = (
                    f"`artifact_paths.{name}` of the code needs an artifact: give its source, sha256 and size"
                )
        # inference args
        if "inference_args" not in shape.init_params:
            if read:
                _add(out, ("model", "inference_args"), {})
            else:
                out.defaults.append(
                    (
                        Assignment(("model", "inference_args"), {}, "default"),
                        "`__init__` takes no inference_args",
                    )
                )
            return
        if not read:
            out.notes[("model", "inference_args")] = (
                "extract_io is false: state the inference args in a config file"
            )
            return
        parameter = init.parameters["inference_args"]
        try:
            target = self._class_of(parameter.annotation, "inference_args")
            shape.init_params["inference_args"] = _ref(target)
            args: dict[str, Any] = {}
            for info in mapper.class_fields(target):
                if info.name == "device":
                    args["device"] = {"type": "string"}
                    if info.description:
                        args["device"]["description"] = info.description
                else:
                    args[info.name] = mapper.field_schema(info)
            _add(out, ("model", "inference_args"), args)
        except Unreadable as reason:
            out.notes[("model", "inference_args")] = (
                f"`inference_args` can't be read ({reason}); set the field in a config file"
            )

    def _artifact_names(self, init: Any) -> list[str] | None:
        mapper, shape = self.mapper, self.shape
        assert shape is not None
        parameter = init.parameters["artifact_paths"]
        try:
            target = self._class_of(parameter.annotation, "artifact_paths", allow_dataclass=True)
        except Unreadable:
            return None  # the names can't be read: nothing to check against
        shape.init_params["artifact_paths"] = _ref(target)
        names: list[str] = []
        for owner in mapper.chain(target):
            for name, member in owner.members.items():
                if (
                    not isinstance(member, griffe.Attribute)
                    or member.annotation is None
                    or name.startswith("_")
                ):
                    continue
                if mapper.canon(member.annotation) != "pathlib.Path":
                    raise Unrepresentable(
                        f"{mapper.where(member)}: artifact path `{name}` is annotated `{member.annotation}` "
                        "(expected pathlib.Path)"
                    )
                if name not in names:
                    names.append(name)
                    self._suggest_artifact(name, member)
        return names

    def _code_files(self) -> list[Path]:
        """The model's Python files: the ones import copies, so not a venv, a cache or a workspace."""
        found: list[Path] = []
        stack = [self.root]
        while stack:
            for entry in sorted(stack.pop().iterdir()):
                if entry.is_dir():
                    if not skip_directory(entry, self.skip):
                        stack.append(entry)
                elif entry.suffix == ".py":
                    found.append(entry)
        return found

    def _found_venv(self) -> str | None:
        """``.venv``, then ``venv``, in the model's directory, the first with a ``pyvenv.cfg`` (MVP-D-064).
        The active environment isn't looked at: the import's result mustn't depend on the shell."""
        for name in (".venv", "venv"):
            if (self.root / name / "pyvenv.cfg").is_file():
                found = str(self.root / name)
                log.info(f"using the virtual environment at {found}; set importer.venv to choose another")
                self.out.importer.append(Assignment(("importer", "venv"), found, EXTRACTED))
                return found
        return None

    def _suggest_environment(self) -> None:
        """The Python range and the dependencies a virtual environment shows (MVP-D-046)."""
        venv = self.config.venv
        if venv is None:
            venv = self._found_venv()
            if venv is None:
                return
        try:
            facts = read_venv(Path(venv).expanduser(), imported_modules(self._code_files()))
        except ValueError as error:
            self.errors.append(f"importer.venv: {error}")
            return
        if facts.python is None:
            log.warning(
                f"importer.venv: {venv} gives no Python version, so environment.python isn't suggested"
            )
        elif tuple(int(n) for n in facts.python[2:].split(",")[0].split(".")) < (3, 11):
            log.warning(
                f"importer.venv: its Python is {facts.python[2:].split(',')[0]}, below ServeMI's 3.11, "
                "so environment.python isn't suggested from it"
            )
        else:
            self.out.suggestions[("environment", "python")] = facts.python
        if facts.dependencies:
            self.out.suggestions[("environment", "dependencies")] = facts.dependencies
        else:
            log.warning(f"importer.venv: {venv} has no installed package that the code imports")

    def _suggest_artifact(self, name: str, member: Any) -> None:
        """A relative ``Path("weights.bin")`` default is where the author kept the file: if it is in
        the model directory, the artifact's source, checksum and size are suggested (MVP-D-043)."""
        text = self._path_default(member.value)
        if text is None or Path(text).is_absolute():
            return
        file = (self.root / text).resolve()
        if not file.is_file() or not file.is_relative_to(self.root.resolve()):
            return
        self.out.suggestions[("artifacts", name)] = {
            "source": file.as_uri(),
            "sha256": sha256_file(file),
            "size": file.stat().st_size,
        }

    @staticmethod
    def _path_default(value: Any) -> str | None:
        """The string in ``Path("x")`` or ``Field(Path("x"), …)`` / ``Field(default=Path("x"))``."""
        if isinstance(value, griffe.ExprCall) and str(value.function).endswith("Field"):
            args = [a for a in value.arguments if not isinstance(a, griffe.ExprKeyword)]
            keyword = [
                a.value for a in value.arguments if isinstance(a, griffe.ExprKeyword) and a.name == "default"
            ]
            value = keyword[0] if keyword else (args[0] if args else None)
        if (
            isinstance(value, griffe.ExprCall)
            and str(value.function).endswith("Path")
            and len(value.arguments) == 1
        ):
            text = str(value.arguments[0]).strip("'\"")
            return text or None
        return None

    def _class_of(self, annotation: Any, what: str, *, allow_dataclass: bool = False) -> Any:
        """The class in the code directory an annotation names (a pydantic model, or a dataclass)."""
        mapper = self.mapper
        if annotation is None:
            raise Unreadable(f"`{what}` has no annotation")
        path = mapper.canon(annotation)
        if path in ("dict", "typing.Dict") or (
            isinstance(annotation, griffe.ExprSubscript)
            and mapper.canon(annotation.left) in ("dict", "typing.Dict")
        ):
            raise Unrepresentable(
                f"`{what}` is annotated `{annotation}`: a plain dict can't be a spec's parameters; "
                "use a pydantic class"
            )
        target = mapper.target(annotation)
        if not isinstance(target, griffe.Class):
            raise Unreadable(f"the annotation `{annotation}` doesn't resolve to a class in the code")
        is_dataclass = any(
            (mapper.canon(d.value) or "").split("(")[0] in ("dataclasses.dataclass",)
            or "dataclass" in str(d.value)
            for d in target.decorators
        )
        if not (mapper.is_pydantic(target) or (allow_dataclass and is_dataclass)):
            raise Unrepresentable(
                f"{mapper.where(target)}: `{target.name}` (the annotation of `{what}`) must be a pydantic "
                f"model{' or a dataclass' if allow_dataclass else ''}"
            )
        return target

    # --- predict -------------------------------------------------------------------------------

    def _predict_arguments(self, predict: Any) -> tuple[list[Any], Any]:
        mapper, shape = self.mapper, self.shape
        assert shape is not None
        inputs: list[Any] = []
        parameters: Any = None
        for parameter in list(predict.parameters)[1:]:
            if parameter.kind in (griffe.ParameterKind.var_positional, griffe.ParameterKind.var_keyword):
                raise Unrepresentable(
                    f"{mapper.where(predict)}: `predict` takes `*{parameter.name}`; use named arguments"
                )
            if parameter.default is not None:
                raise Unrepresentable(
                    f"{mapper.where(predict)}: argument `{parameter.name}` of `predict` has a default; "
                    "inputs have none (put an optional value in a `parameters` class)"
                )
            if parameter.name == "parameters":
                parameters = parameter
            else:
                inputs.append(parameter)
        shape.takes_parameters = parameters is not None
        return inputs, parameters

    def _inputs(self, arguments: list[Any], read: bool, predict: Any) -> None:
        mapper, out, shape = self.mapper, self.out, self.shape
        assert shape is not None
        # `inputs: <pydantic class>` is the class shape; any other arguments are named inputs
        class_argument = None
        if len(arguments) == 1 and arguments[0].name == "inputs":
            target = mapper.target(arguments[0].annotation) if read else None
            if not read or (isinstance(target, griffe.Class) and mapper.is_pydantic(target)):
                class_argument = arguments[0]
        infos: list[FieldInfo] = []
        if class_argument is None:
            infos = [FieldInfo(a.name, a.annotation, where=mapper.where(predict)) for a in arguments]
        else:
            shape.inputs_mode = "class"
            if not read:
                out.notes[("io", "inputs")] = "extract_io is false: state the inputs in a config file"
                return
            target = mapper.target(class_argument.annotation)
            shape.inputs_cls = _ref(target)
            try:
                infos = mapper.class_fields(target)
            except Unreadable as reason:
                out.notes[("io", "inputs")] = (
                    f"the `inputs` class can't be read ({reason}); set the inputs in a config file"
                )
                return
        shape.input_names = [info.name for info in infos]
        _add(out, ("io", "inputs"), {})
        for info in infos:
            self._io_entry("inputs", info, read, self.example_inputs)

    def _parameters(self, parameter: Any, read: bool) -> None:
        mapper, out, shape = self.mapper, self.out, self.shape
        assert shape is not None
        if parameter is None:
            if read:
                _add(out, ("io", "parameters"), {})
            else:
                out.defaults.append(
                    (Assignment(("io", "parameters"), {}, "default"), "`predict` takes no parameters")
                )
            return
        if not read:
            out.notes[("io", "parameters")] = "extract_io is false: state the parameters in a config file"
            return
        try:
            target = self._class_of(parameter.annotation, "parameters")
            shape.parameters_cls = _ref(target)
            _add(
                out,
                ("io", "parameters"),
                {info.name: mapper.field_schema(info) for info in mapper.class_fields(target)},
            )
        except Unreadable as reason:
            out.notes[("io", "parameters")] = (
                f"`parameters` can't be read ({reason}); set the parameters in a config file"
            )

    def _io_entry(self, section: str, info: FieldInfo, read: bool, facts: dict[str, Fact]) -> None:
        """One input or output field: from its annotation when readable, else from the example."""
        out = self.out
        path: FieldPath = ("io", section, info.name)
        fact = facts.get(info.name)
        if read and info.annotation is not None:
            try:
                value, gaps = self.mapper.io_field(info)
            except Unreadable as reason:
                out.notes[path] = (
                    f"the annotation of `{info.name}` can't be read ({reason}); "
                    "set the field in a config file"
                )
                self._from_fact(path, fact, out.notes[path])
                return
            _add(out, path, value)
            for relative, reason in gaps.items():
                out.notes[(*path, *relative)] = reason
                if relative == ("shape",) and isinstance(fact, TensorFact):
                    out.suggestions[(*path, "shape")] = [
                        {"name": f"dim{i}", "min": n, "max": n} for i, n in enumerate(fact.shape)
                    ]
            self._compare(path, value, fact)
            return
        reason = (
            "extract_io is false" if not read else f"`{info.name}` has no annotation"
        ) + ": state the field in a config file"
        self._from_fact(path, fact, reason)

    def _from_fact(self, path: FieldPath, fact: Fact | None, reason: str) -> None:
        """What an example shows of a field the code doesn't describe: a tensor is read (dtype and
        rank are facts); anything else is a gap with a suggestion."""
        out = self.out
        if isinstance(fact, TensorFact):
            out.notes.pop(path, None)
            _add(out, path, {"kind": "tensor", "dtype": fact.dtype, "shape": list(fact.shape)})
        elif isinstance(fact, PythonFact):
            out.notes.setdefault(path, f"{reason} (the example's value is `{fact.value!r}`)")
            out.suggestions[path] = {"kind": "python", "schema": schema_from_value(fact.value)}
        elif isinstance(fact, UnreadableFact):
            out.notes.setdefault(path, f"{reason} ({fact.reason})")
        else:
            out.notes.setdefault(path, reason)

    def _compare(self, path: FieldPath, value: dict[str, Any], fact: Fact | None) -> None:
        """A signature and an example must agree (R-FUNC-IMP-004): fail naming both."""
        if not isinstance(fact, TensorFact) or value.get("kind") != "tensor":
            return
        name = ".".join(str(p) for p in path)
        expected_dtype, expected_shape = value.get("dtype"), value.get("shape")
        if expected_dtype is not None and expected_dtype != fact.dtype:
            self.errors.append(
                f"{name}: the code says dtype {expected_dtype} but {fact.where} has dtype {fact.dtype}"
            )
        if expected_shape is not None:
            if len(expected_shape) != len(fact.shape):
                self.errors.append(
                    f"{name}: the code says rank {len(expected_shape)} (shape {expected_shape}) but "
                    f"{fact.where} has shape {list(fact.shape)}"
                )
            elif any(e != a for e, a in zip(expected_shape, fact.shape, strict=True)):
                self.errors.append(
                    f"{name}: the code says shape {expected_shape} "
                    f"but {fact.where} has shape {list(fact.shape)}"
                )

    # --- outputs -------------------------------------------------------------------------------

    def _outputs(self, predict: Any, read: bool) -> None:
        mapper, out, shape = self.mapper, self.out, self.shape
        assert shape is not None
        wanted = self.config.return_form
        form: str | None = None
        infos: list[FieldInfo] = []
        reason = "extract_io is false" if not read else "`predict` has no return annotation"
        if read and predict.returns is not None:
            returns = predict.returns
            head = (
                mapper.canon(returns.left)
                if isinstance(returns, griffe.ExprSubscript)
                else mapper.canon(returns)
            )
            target = mapper.target(returns)
            try:
                if head in ("dict", "typing.Dict"):
                    form = "dict"
                elif isinstance(target, griffe.Class) and mapper.is_pydantic(target):
                    form = "model"
                    infos = mapper.class_fields(target)
                else:
                    form = "value"
                    infos = [FieldInfo("predictions", returns, where=mapper.where(predict))]
            except Unreadable as why:
                form, reason = None, f"the return annotation can't be read ({why})"
        if form is not None and wanted is not None and wanted != form:
            self.errors.append(
                f"importer.return_form: {wanted!r} but `predict` is annotated `{predict.returns}`, "
                f"which is the {form!r} form"
            )
            return
        if form is None:
            form = wanted
            if form is None:
                out.notes[("importer", "return_form")] = (
                    f"{reason}; set importer.return_form to model, value or dict"
                )
        shape.return_form = form
        if form is None:
            return
        _add(out, ("io", "outputs"), {})
        if infos:  # read from the annotation
            if form == "value":
                out.defaults.append(
                    (
                        Assignment(("io", "outputs", "predictions"), {}, "default"),
                        "a bare output is named predictions",
                    )
                )
            for info in infos:
                self._io_entry("outputs", info, True, self.example_outputs)
            return
        # from the example: the names are facts
        if not self.example_outputs:
            out.notes[("io", "outputs")] = (
                f"{reason}, and no example has a response: state the outputs in a config file"
            )
            return
        if form == "value":
            if len(self.example_outputs) != 1:
                out.notes[("io", "outputs")] = (
                    "predict returns one value, but the example's response has several outputs"
                )
                return
            out.defaults.append(
                (
                    Assignment(("io", "outputs", "predictions"), {}, "default"),
                    "a bare output is named predictions",
                )
            )
            names = {"predictions": next(iter(self.example_outputs.values()))}
        else:
            names = self.example_outputs
        for name, fact in names.items():
            self._from_fact(("io", "outputs", name), fact, f"the type of `{name}` isn't in the code")


def extract(root: Path, config: Any, given: dict[str, Any], skip: tuple[Path, ...]) -> Extraction:
    extraction = _Extractor(root, config, given, skip).run()
    extraction.meta["libraries"] = {"griffe": griffe_version()}
    return extraction
