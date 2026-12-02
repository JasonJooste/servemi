# Field flags

Every field of the spec and of the package config, and every ServeMI setting, can be set from the
command line with a *field flag*: two dashes, the field's path, then its value.

```console
$ servemi import python ./knn --config knn.yaml --metadata.version 1.2.0 --io.parameters.top-k.default 3
...
imported knn-model into specs/knn-model/...
...
$ servemi import python ./knn --config knn.yaml --metadata.version=1.3.0
...
imported knn-model into specs/knn-model/...
...
```

The flags of the spec and the package config fields are not in `--help`; ServeMI's own config fields are listed
at the end of the `--help` of each command that reads them (the others are still accepted), and the importers' config at the end of
`servemi import --help`. Field flags are the highest
precedence level: they override `--config` files, environment variables, values extracted from the
model and every default.

## Paths

A path is the field's YAML keys joined with `.`, in **kebab-case** (`top_k` is written `top-k`). A
list element is selected with `[i]`, counting from 0, and must already exist: a flag can change an
element but can't add one.

| YAML | Flag |
|------|------|
| `metadata: {version: 1.2.0}` | `--metadata.version 1.2.0` |
| `io: {parameters: {top_k: {default: 3}}}` | `--io.parameters.top-k.default 3` |
| `model: {inference_args: {leaf_size: {default: 40}}}` | `--model.inference-args.leaf-size.default 40` |
| the `max` of the second dimension of `image` | `--io.inputs.image.shape[1].max 64` |
| `log: {level: debug}` (a ServeMI setting) | `--log.level debug` |
| `deb: {release: noble}` (a package-config field) | `--deb.release noble` |
| `importer: {entry: knn.model:Knn}` (an importer setting) | `--importer.entry knn.model:Knn` |

A snake_case flag is refused with the spelling to use:

```console
$ servemi import python ./knn --config knn.yaml --io.parameters.top_k.default 3
servemi import: unknown flag --io.parameters.top_k.default: use --io.parameters.top-k.default
```

A key with capitals, `-`, `.` or `/` (a table column such as `sepal length (cm)`, a group file such
as `MLmodel`) can't be addressed by a flag or an environment variable; set it in a `--config` file.

## Values

A value is read as YAML 1.2 flow: `3` is a number, `true` a boolean, `null` null, `[cpu]` a list,
`{min: 1, max: 8}` a mapping. The value of a string field is taken as it is written, so
`--metadata.version 1.10` is the string `"1.10"`, not the number 1.1; for an optional string field,
`null` (or `~`, or nothing) is null.

A list is always set whole: `--environment.dependencies "[numpy>=1.26, scipy>=1.11]"`. A mapping means
its leaves, as in a file: `--io.inputs.image.shape[1] "{max: 64}"` changes `max` and keeps `name` and
`min`. `!replace` can only be used in a file.

## Which flags a command takes

| Command | Field flags for |
|---------|-----------------|
| `servemi import`, `servemi import-and-package` | the spec, the importer's config, ServeMI's config |
| `servemi package`, `servemi import-and-package` | the package config (but not `packager`, which is named after the command: `servemi package deb`), ServeMI's config |
| every other command | ServeMI's config |

A flag for a field of another scope fails and says where that field belongs, for example
`--device` given to `servemi import` is a runtime setting of the generated package. No flag can set
an `integrity` block: ServeMI computes it.

## Environment variables

The same paths can be set with environment variables, upper-case, with `__` between segments and a
list index as its own segment: `SERVEMI__SPEC__METADATA__VERSION=1.2.0`,
`SERVEMI__SPEC__IO__INPUTS__IMAGE__SHAPE__1__MAX=64`, `SERVEMI__PACKAGE__DEB__RELEASE=noble`,
`SERVEMI__LOG__LEVEL=debug`. A variable under `SERVEMI__` that names no field fails every command,
unless `env.reject_unknown` is `false`, which turns the error into a warning.
