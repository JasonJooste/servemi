# servemi-import-mlflow

`servemi import mlflow <ref>` (or `servemi-import-mlflow <ref>`): reads an MLflow model's `MLmodel`, `requirements.txt` and `python_env.yaml`
(never importing `mlflow` or the model) and writes a ServeMI spec whose artifact group `mlflow_model` holds
the model's files. `<ref>` is a model directory, `runs:/<run_id>/<path>`, `models:/<name>/<version>` or
`models:/m-<logged model id>`, the last three against the tracking server in `MLFLOW_TRACKING_URI`,
for models logged with MLflow 2 or MLflow 3.
