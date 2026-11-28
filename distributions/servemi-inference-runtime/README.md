# servemi-inference-runtime

The one ServeMI library a generated Python package imports at run time (R-FUNC-PKG-002). It holds
what is the same for every model: the configuration levels, the wire format and its tensor and
table adapters, the command line, serve sessions, artifact fetching and verification, the example
runner, and the base class of the generated wrapper. What depends on the spec (the IO classes,
the wrapper's typed `predict`, the settings) is rendered into the package itself.

Its dependencies have lower bounds and no upper ones, so it adds as little as possible to the
environment of the packaged model. Library versions are tested at their lowest bounds on Python
3.11 to 3.15 (MVP-D-049).
