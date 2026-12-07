# `servemi import`

`servemi import <importer> <ref>` turns a model into a **spec workspace**: its code, its example and
bundled files, a complete `spec.yaml`, and the files that explain how it was made. The MVP has two
importers, `python` (a directory of Python code) and `mlflow`; any other source fails with
`no importer '<x>'; available: python, mlflow`.

```text
servemi import python ./knn --config knn.yaml
```

Each importer is also a command named after its distribution: `servemi-import-python ./knn` and
`servemi-import-mlflow <ref>` do what `servemi import python ./knn` and `servemi import mlflow <ref>` do
(the pure-Python importer ships in `servemi-cli`, the distribution of `servemi` itself).

Import is automatic: it never prompts, takes every value from the levels below, and fails listing
every field still missing. `-i`/`--interactive` is not available yet.

## Levels

The spec is built from these levels, lowest first; each overrides the one below:

1. field defaults (each is logged: `default: <path> = <value> (<reason>)`)
2. user defaults, `~/.config/servemi/defaults.yaml` (spec fields only)
3. values extracted from the model's code and examples
4. environment variables, `SERVEMI__SPEC__<PATH>`; import prints each one it used as
   `env: <path> = <value> (<variable>)`
5. `--config <file>`, repeatable, later files win
6. field flags, `--metadata.version 1.2.0` (see [Field flags](flags.md))

Only the merged result is validated, so a level may be incomplete.

## What the code and the files give

For the pure-Python importer the model is a class with `predict`, found as the only class with a
`predict` method or named by `--importer.entry module:Class`. Its `__init__(artifact_paths,
inference_args)`, its `predict` arguments and its return annotation give the IO, the parameters and
the inference arguments; the artifact names must equal the `artifact_paths` fields. A field whose default is a relative `Path("weights.bin")` naming a file beside the code is suggested as that artifact in `suggested-config.yaml`, with the file's `file://` source, checksum and size; nothing applies it until you pass the config back. A tensor's shape is written as numpydantic's string, `Shape["3, 4"]`; a free dimension (`*`) is a gap that a config file fills with its name, min and max, and a dtype must be one of the fixed-width ones (`np.float32`, not `float`). Numpydantic's type-checker spelling, `Shape[L[3], L[4]]`, is read the same way. `--importer.venv ./venv` names a virtual environment of the model (without it, a `.venv` or `venv` in the model's directory is used, and import says so and writes its path into the suggested config): import reads its files (it never runs it) and suggests `environment.python` from its Python version and `environment.dependencies` from the installed packages whose modules your code imports, as `name==version`. The suggestions go in `suggested-config.yaml`; nothing applies them until you pass it back. An input or output without a description is written into the spec as `description: null`, and import warns once for each (`io.outputs.predictions: no description`), so you can see which ones to fill in. The model's
`*.py` and `py.typed` files are copied into `code/`; any other file is skipped with a warning.

For the MLflow importer the IO comes from the model's signature (`MLmodel`). A model without one, or with gaps in it, takes what is missing from the config: state `io.inputs` and `io.outputs` there, and the way the model is called follows from the inputs (one tensor as an array, one table as a data frame, one python value as a column, several tensors as a dictionary of arrays). `runs:/<run id>/<path>`, `models:/<name>/<version>` and `models:/m-<logged model id>` work against the tracking server in `MLFLOW_TRACKING_URI`, for models logged with MLflow 2 or MLflow 3; aliases (`models:/<name>@<alias>`) are not supported. ServeMI reads the server without credentials, so it must be readable anonymously, and a published package needs it to be reached over `https://`.

A bundled artifact's `path` and an example's `file` name files **in the model directory**
(`weights.bin`, `examples/first.npy`); a relative example `file` is looked for first in the directory
of the config file that gives it, so a suggested config copied out of a workspace works as written. Import copies them into the workspace and fills in the
`sha256` (and a bundled artifact's `size`); a checksum you state that disagrees with the file fails.
An example file over 10 MiB fails with a hint to use a smaller input.

## The workspace

```text
specs/<spec name>/<UTC timestamp>/
    spec.yaml               the spec, with its integrity block (only when the import succeeded)
    code/                   your code and _servemi_steps.py
    bundled/  examples/     the files the spec points at
    spec-provenance.yaml    what produced it: versions, importer config, revision, generated_at
    suggested-config.yaml   what shaped it, as a file to feed back with --config
specs/<spec name>/latest    a symlink to the newest run, successful or not
```

A failed run holds only the last two files, plus an `examples/` folder in two cases. The first is when the model's inputs are complete and no example was given. Import then suggests an example request of zero-filled tensors and the smallest valid python values, and writes the tensors there; `--config` accepts those paths (and no absolute path outside the specs directory). The values are made up, so replace them with real data before you rely on them. The second is when a config gave example files from beside itself (or by such an absolute path). Import copies them there, so the run's suggested config can be passed back as it is. This is a stopgap: a later version keeps examples apart from import runs. At most `import.keep_failed_workspaces` (default 5) failed runs are
kept per spec name. If the spec name isn't known, nothing is written.

## The suggested config

`suggested-config.yaml` has one line per value. Lines from flags (and from a suggested config you
passed back) are live; every other value is a commented line with its origin (`# default`,
`# user default`, `# extracted`, `# env`), and other `--config` files are named by a `# config:`
line. A failed import adds every missing field as an empty key, with a `# suggested` line beside
it when ServeMI can offer one. Uncomment a line to pin its value (every commented line has its `#` in the first column, so deleting the `# ` leaves the line exactly where it belongs); a mapping whose lines are all
commented is commented too, so uncomment its ancestors as well.

Wherever a collection is empty or a field is unset, a commented line marked `# template` shows what
fills it, with every key and `<placeholders>` (`tags: [<tag>]`, `parameters: {<name>: {type: <type>,
default: <default>}}`); a `shape` has its long form beside it, and `inputs` and `outputs` have a line for
each kind (`python`, `tensor`, `table`). Uncomment a template in place of the line it stands for, and fill in
the placeholders.

Pass it back with `--config` (and the other config files) to reproduce the same spec, or copy it out
as your own config.

## `servemi spec validate`

`servemi spec validate <spec.yaml>` checks the spec, its integrity block and every file it points
at. It exits 0 for a valid spec and 2 otherwise, naming what changed since import.
