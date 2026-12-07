# Security: when your code runs

ServeMI turns a model's files into packages without trusting them. This page says exactly when code
you wrote or downloaded runs, and when it doesn't.

## Never while importing or validating

`servemi import` and `servemi spec validate` **never import or run your code**. The pure-Python
importer reads the code directory as text, with a static analyser, and reads annotations from the
syntax tree: it doesn't import a module, call a function or evaluate a default. A module that raises
on import, deletes files or opens a socket does nothing when you import or validate it. Example
files are read for their headers only (`.npy` and `.safetensors` carry their dtype and shape up
front), and the steps module import writes is never run either.

The price is that an annotation that only exists at run time (a type computed by a function, a bound
read from a file) can't be read. Import reports it as a missing field and you state the field in a
config file; it never falls back to running the code (`servemi import python --help` lists the
`extract_io` setting that turns annotation reading off altogether).

Other commands that read a spec (`servemi package`, `servemi package test`) don't run your code
either, except in the cases below.

## When it does run

Your code runs where the model runs, and only there:

- **In a generated package:** when you call it (`import <package>` followed by `load`, the generated
  command line, a serve session, the REST server). The model's `__init__` and `predict` are your
  code, and so is everything they import.
- **In `servemi package test`:** it installs the package it just built into a clean environment, or
  a container for a Debian package, and calls the examples through it. This is the first time import's
  output runs, and it runs there, not in ServeMI.

Artifacts are files, not code, but a pickled artifact is code in disguise: loading one runs whatever
it names. ServeMI checks each artifact's sha256 before it is used, so a file that isn't the one you
specified doesn't load, but it can't vouch for what the file you specified does. Prefer formats that
hold only data (`.npy`, safetensors, JSON).

## What you can rely on

- A spec's integrity block holds the checksum of its data and of every file under `code/`.
  `servemi spec validate` and every packaging command refuse a spec whose data or code changed since
  import, so the code you reviewed is the code that gets packaged.
- Import copies only `*.py` and `py.typed` files into the workspace and warns about every other file
  it skips.
- Packages declare their dependencies in the spec; ServeMI installs exactly what the lock names.
