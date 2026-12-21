# ApplyPilot ML Experiments & MLflow Tracking

Local MLflow tracking runs are stored under `ml/experiments/mlruns/` and summarized in `ml/experiments/evaluation_report.json`.

To inspect experiments in the MLflow UI:

```powershell
cd backend
.\.venv\Scripts\mlflow.exe ui --backend-store-uri file:///D:/projects/ApplyPilot/ml/experiments/mlruns
```
