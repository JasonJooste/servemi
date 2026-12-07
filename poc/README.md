# Proofs of concept

Both pass before feature 2 (`mvp-spec`) starts (MVP SRS §2.6). Each needs only `uv` and runs with
`./run.sh` from its directory.

| Directory | Requirement | What it shows |
|-----------|-------------|---------------|
| [`serve-session/`](serve-session/) | R-POC-001 | `serve --stdio` of a package in one uv environment, driven by a client in another: 1000 mixed single and batch requests in order, a model that prints to stdout, exit 0 after stdin closes, a killed session reported as "serve session exited (code n)", and the session ending with its killed parent. |
| [`codegen/`](codegen/) | R-POC-002 | A hand-written spec and user code become a Python package with a throwaway generator (Jinja templates, pydantic, numpydantic); the package installs in a clean environment, runs its example and refuses a wrong-shaped request before the model runs. |

The POCs are kept as references. The real code does not import from them.
