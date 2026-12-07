# servemi-inference-runtime

The one ServeMI library a generated Python package imports at run time (R-FUNC-PKG-002). It holds
what is the same for every model, as functions the generated `Model` and `cli.py` call by name:
the configuration levels, the wire format and its tensor and table adapters, serve sessions,
artifact fetching and verification, and the example runner. What depends on the spec (the IO
classes, the plain `Model` class with its typed `predict`, the `argparse` command line, the config)
is rendered into the package itself.

Its dependencies have lower bounds and no upper ones, so it adds as little as possible to the
environment of the packaged model. Library versions are tested at their lowest bounds on Python
3.11 to 3.15 (MVP-D-049).
