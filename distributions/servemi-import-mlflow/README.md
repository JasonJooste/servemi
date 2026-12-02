# servemi-import-mlflow

`servemi import mlflow <ref>` (or `servemi-import-mlflow <ref>`): reads an MLflow model's `MLmodel`, `requirements.txt` and `python_env.yaml`
(never importing `mlflow` or the model) and writes a ServeMI spec whose artifact group `mlflow_model` holds
the model's files. `<ref>` is a model directory, `runs:/<run_id>/<path>` or `models:/<name>/<version>`, the
last two against the tracking server in `MLFLOW_TRACKING_URI`.
