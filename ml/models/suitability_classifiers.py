"""Multi-class suitability classifiers (LogReg, RandomForest, XGBoost, PyTorch MLP) with calibration."""

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, log_loss
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from xgboost import XGBClassifier

SUITABILITY_LABELS: dict[int, str] = {
    0: "Not suitable",
    1: "Weak match",
    2: "Moderate match",
    3: "Strong match",
}


class SuitabilityMLP(nn.Module):
    """Compact PyTorch tabular neural network for 4-class suitability classification."""

    def __init__(self, input_dim: int, hidden_dim: int = 32, dropout: float = 0.15) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, max(16, hidden_dim // 2)),
            nn.ReLU(),
            nn.Linear(max(16, hidden_dim // 2), 4),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class PyTorchSuitabilityClassifier(ClassifierMixin, BaseEstimator):
    """Scikit-learn compatible wrapper around SuitabilityMLP with class-weighted loss."""

    def __init__(
        self,
        *,
        hidden_dim: int = 32,
        dropout: float = 0.15,
        lr: float = 3e-3,
        weight_decay: float = 1e-4,
        epochs: int = 80,
        batch_size: int = 32,
        random_state: int = 42,
    ) -> None:
        self.hidden_dim = hidden_dim
        self.dropout = dropout
        self.lr = lr
        self.weight_decay = weight_decay
        self.epochs = epochs
        self.batch_size = batch_size
        self.random_state = random_state
        self.classes_ = np.array([0, 1, 2, 3])
        self._scaler = StandardScaler()
        self._model: SuitabilityMLP | None = None

    def fit(
        self,
        X: np.ndarray,
        y: np.ndarray,
        *,
        X_val: np.ndarray | None = None,
        y_val: np.ndarray | None = None,
    ) -> "PyTorchSuitabilityClassifier":
        torch.manual_seed(self.random_state)
        np.random.seed(self.random_state)

        X_arr = np.asarray(X, dtype=np.float32)
        y_arr = np.asarray(y, dtype=np.int64)
        X_scaled = self._scaler.fit_transform(X_arr).astype(np.float32)

        counts = np.bincount(y_arr, minlength=4).astype(np.float32)
        counts = np.maximum(counts, 1.0)
        inv_weights = counts.sum() / (4.0 * counts)
        class_weights = torch.tensor(inv_weights, dtype=torch.float32)

        model = SuitabilityMLP(X_scaled.shape[1], hidden_dim=self.hidden_dim, dropout=self.dropout)
        criterion = nn.CrossEntropyLoss(weight=class_weights)
        optimizer = torch.optim.AdamW(model.parameters(), lr=self.lr, weight_decay=self.weight_decay)

        dataset = TensorDataset(torch.from_numpy(X_scaled), torch.from_numpy(y_arr))
        loader = DataLoader(dataset, batch_size=self.batch_size, shuffle=True)

        best_val_loss = float("inf")
        best_state = {k: v.clone() for k, v in model.state_dict().items()}

        X_val_t = None
        y_val_t = None
        if X_val is not None and y_val is not None:
            X_val_scaled = self._scaler.transform(np.asarray(X_val, dtype=np.float32)).astype(np.float32)
            X_val_t = torch.from_numpy(X_val_scaled)
            y_val_t = torch.from_numpy(np.asarray(y_val, dtype=np.int64))

        for _epoch in range(self.epochs):
            model.train()
            for xb, yb in loader:
                optimizer.zero_grad()
                logits = model(xb)
                loss = criterion(logits, yb)
                loss.backward()
                optimizer.step()

            if X_val_t is not None and y_val_t is not None:
                model.eval()
                with torch.no_grad():
                    val_logits = model(X_val_t)
                    val_loss = float(nn.functional.cross_entropy(val_logits, y_val_t).item())
                if val_loss < best_val_loss:
                    best_val_loss = val_loss
                    best_state = {k: v.clone() for k, v in model.state_dict().items()}

        if X_val_t is not None:
            model.load_state_dict(best_state)
        model.eval()
        self._model = model
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        if self._model is None:
            raise RuntimeError("PyTorchSuitabilityClassifier must be fitted before predict_proba.")
        X_scaled = self._scaler.transform(np.asarray(X, dtype=np.float32)).astype(np.float32)
        self._model.eval()
        with torch.no_grad():
            logits = self._model(torch.from_numpy(X_scaled))
            probs = torch.softmax(logits, dim=-1).cpu().numpy()
        return probs

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.argmax(self.predict_proba(X), axis=1)


class TemperatureScaledCalibrator:
    """Validation-split post-hoc probability calibration (temperature scaling + class bias)."""

    def __init__(self, estimator: Any) -> None:
        self.estimator = estimator
        self.temperature: float = 1.0
        self.bias: np.ndarray = np.zeros(4, dtype=np.float64)

    def fit_calibration(self, X_val: np.ndarray, y_val: np.ndarray) -> "TemperatureScaledCalibrator":
        raw_probs = np.clip(self.estimator.predict_proba(X_val), 1e-7, 1.0 - 1e-7)
        log_probs = np.log(raw_probs)
        y_arr = np.asarray(y_val, dtype=np.int64)

        def nll_objective(params: np.ndarray) -> float:
            temp = max(0.05, float(params[0]))
            bias = params[1:5]
            scaled_logits = (log_probs / temp) + bias
            probs = softmax(scaled_logits, axis=1)
            probs = np.clip(probs, 1e-7, 1.0 - 1e-7)
            nll = -np.mean(np.log(probs[np.arange(len(y_arr)), y_arr]))
            reg = 1e-3 * float(np.sum(bias ** 2))
            return float(nll + reg)

        init_params = np.array([1.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
        bounds = [(0.1, 10.0), (-3.0, 3.0), (-3.0, 3.0), (-3.0, 3.0), (-3.0, 3.0)]
        res = minimize(nll_objective, init_params, method="L-BFGS-B", bounds=bounds)
        self.temperature = float(res.x[0])
        self.bias = np.asarray(res.x[1:5], dtype=np.float64)
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        raw_probs = np.clip(self.estimator.predict_proba(X), 1e-7, 1.0 - 1e-7)
        scaled_logits = (np.log(raw_probs) / self.temperature) + self.bias
        probs = softmax(scaled_logits, axis=1)
        probs = probs / np.sum(probs, axis=1, keepdims=True)
        return probs

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.argmax(self.predict_proba(X), axis=1)


def multiclass_brier_score(y_true: Sequence[int], probs: np.ndarray) -> float:
    """Compute multi-class Brier score across 4 suitability classes."""
    y_arr = np.asarray(y_true, dtype=np.int64)
    one_hot = np.eye(4, dtype=np.float64)[y_arr]
    return float(np.mean(np.sum((probs - one_hot) ** 2, axis=1)))


def expected_calibration_error(y_true: Sequence[int], probs: np.ndarray, *, n_bins: int = 10) -> float:
    """Compute top-label Expected Calibration Error (ECE)."""
    y_arr = np.asarray(y_true, dtype=np.int64)
    confidences = np.max(probs, axis=1)
    predictions = np.argmax(probs, axis=1)
    accuracies = (predictions == y_arr).astype(np.float64)

    bin_edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_arr)
    for lo, hi in zip(bin_edges[:-1], bin_edges[1:], strict=True):
        if hi == 1.0:
            mask = (confidences >= lo) & (confidences <= hi)
        else:
            mask = (confidences >= lo) & (confidences < hi)
        if np.any(mask):
            bin_acc = float(np.mean(accuracies[mask]))
            bin_conf = float(np.mean(confidences[mask]))
            ece += (float(np.sum(mask)) / max(1, n)) * abs(bin_acc - bin_conf)
    return float(ece)


@dataclass(frozen=True)
class ModelEvaluationMetrics:
    model_family: str
    best_hyperparameters: dict[str, Any]
    split_name: str
    accuracy: float
    macro_f1: float
    weighted_f1: float
    uncalibrated_log_loss: float
    calibrated_log_loss: float
    uncalibrated_brier: float
    calibrated_brier: float
    uncalibrated_ece: float
    calibrated_ece: float


def evaluate_classifier(
    *,
    model_family: str,
    best_hyperparameters: dict[str, Any],
    base_estimator: Any,
    calibrated_estimator: TemperatureScaledCalibrator,
    X: np.ndarray,
    y: np.ndarray,
    split_name: str = "test",
) -> ModelEvaluationMetrics:
    """Compute classification + pre/post-calibration probabilistic metrics."""
    raw_probs = np.clip(base_estimator.predict_proba(X), 1e-7, 1.0 - 1e-7)
    cal_probs = np.clip(calibrated_estimator.predict_proba(X), 1e-7, 1.0 - 1e-7)
    preds = np.argmax(cal_probs, axis=1)

    labels = [0, 1, 2, 3]
    return ModelEvaluationMetrics(
        model_family=model_family,
        best_hyperparameters=best_hyperparameters,
        split_name=split_name,
        accuracy=round(float(accuracy_score(y, preds)), 4),
        macro_f1=round(float(f1_score(y, preds, labels=labels, average="macro", zero_division=0)), 4),
        weighted_f1=round(float(f1_score(y, preds, labels=labels, average="weighted", zero_division=0)), 4),
        uncalibrated_log_loss=round(float(log_loss(y, raw_probs, labels=labels)), 4),
        calibrated_log_loss=round(float(log_loss(y, cal_probs, labels=labels)), 4),
        uncalibrated_brier=round(multiclass_brier_score(y, raw_probs), 4),
        calibrated_brier=round(multiclass_brier_score(y, cal_probs), 4),
        uncalibrated_ece=round(expected_calibration_error(y, raw_probs), 4),
        calibrated_ece=round(expected_calibration_error(y, cal_probs), 4),
    )


def tune_and_train_models(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
) -> dict[str, tuple[Any, TemperatureScaledCalibrator, dict[str, Any]]]:
    """Train, tune hyperparameters on val, and calibrate all 4 model families."""
    results: dict[str, tuple[Any, TemperatureScaledCalibrator, dict[str, Any]]] = {}

    # 1. Logistic Regression (scaled inside pipeline-like wrapper)
    scaler_lr = StandardScaler()
    X_tr_scaled = scaler_lr.fit_transform(X_train)
    X_va_scaled = scaler_lr.transform(X_val)

    best_lr = None
    best_lr_f1 = -1.0
    best_lr_params: dict[str, Any] = {}
    for c_val in (0.1, 0.5, 1.0, 3.0, 10.0):
        lr = LogisticRegression(
            C=c_val,
            class_weight="balanced",
            max_iter=1000,
            random_state=42,
        )
        lr.fit(X_tr_scaled, y_train)
        val_pred = lr.predict(X_va_scaled)
        score = float(f1_score(y_val, val_pred, average="macro", zero_division=0))
        if score > best_lr_f1:
            best_lr_f1 = score
            best_lr = _ScaledSklearnWrapper(scaler_lr, lr)
            best_lr_params = {"C": c_val, "class_weight": "balanced"}
    assert best_lr is not None
    cal_lr = TemperatureScaledCalibrator(best_lr).fit_calibration(X_val, y_val)
    results["logistic_regression"] = (best_lr, cal_lr, best_lr_params)

    # 2. Random Forest
    best_rf = None
    best_rf_f1 = -1.0
    best_rf_params: dict[str, Any] = {}
    for n_est in (100, 200):
        for max_depth in (4, 6, 10):
            rf = RandomForestClassifier(
                n_estimators=n_est,
                max_depth=max_depth,
                class_weight="balanced_subsample",
                random_state=42,
            )
            rf.fit(X_train, y_train)
            val_pred = rf.predict(X_val)
            score = float(f1_score(y_val, val_pred, average="macro", zero_division=0))
            if score > best_rf_f1:
                best_rf_f1 = score
                best_rf = rf
                best_rf_params = {
                    "n_estimators": n_est,
                    "max_depth": max_depth,
                    "class_weight": "balanced_subsample",
                }
    assert best_rf is not None
    cal_rf = TemperatureScaledCalibrator(best_rf).fit_calibration(X_val, y_val)
    results["random_forest"] = (best_rf, cal_rf, best_rf_params)

    # 3. XGBoost (with sample weights for class imbalance)
    sample_weights = compute_sample_weight(class_weight="balanced", y=y_train)
    best_xgb = None
    best_xgb_f1 = -1.0
    best_xgb_params: dict[str, Any] = {}
    for max_depth in (3, 5):
        for lr_val in (0.05, 0.15):
            for n_est in (80, 150):
                xgb = XGBClassifier(
                    n_estimators=n_est,
                    max_depth=max_depth,
                    learning_rate=lr_val,
                    subsample=0.9,
                    colsample_bytree=0.9,
                    objective="multi:softprob",
                    num_class=4,
                    eval_metric="mlogloss",
                    random_state=42,
                    n_jobs=1,
                )
                xgb.fit(X_train, y_train, sample_weight=sample_weights)
                val_pred = xgb.predict(X_val)
                score = float(f1_score(y_val, val_pred, average="macro", zero_division=0))
                if score > best_xgb_f1:
                    best_xgb_f1 = score
                    best_xgb = xgb
                    best_xgb_params = {
                        "n_estimators": n_est,
                        "max_depth": max_depth,
                        "learning_rate": lr_val,
                        "sample_weight": "balanced",
                    }
    assert best_xgb is not None
    cal_xgb = TemperatureScaledCalibrator(best_xgb).fit_calibration(X_val, y_val)
    results["xgboost"] = (best_xgb, cal_xgb, best_xgb_params)

    # 4. Small PyTorch Neural Network (SuitabilityMLP)
    best_mlp = None
    best_mlp_f1 = -1.0
    best_mlp_params: dict[str, Any] = {}
    for hidden_dim in (32, 64):
        for lr_val in (3e-3, 1e-3):
            mlp = PyTorchSuitabilityClassifier(
                hidden_dim=hidden_dim,
                dropout=0.15,
                lr=lr_val,
                epochs=90,
                batch_size=32,
                random_state=42,
            )
            mlp.fit(X_train, y_train, X_val=X_val, y_val=y_val)
            val_pred = mlp.predict(X_val)
            score = float(f1_score(y_val, val_pred, average="macro", zero_division=0))
            if score > best_mlp_f1:
                best_mlp_f1 = score
                best_mlp = mlp
                best_mlp_params = {
                    "hidden_dim": hidden_dim,
                    "lr": lr_val,
                    "epochs": 90,
                    "class_weight": "inverse_frequency",
                }
    assert best_mlp is not None
    cal_mlp = TemperatureScaledCalibrator(best_mlp).fit_calibration(X_val, y_val)
    results["pytorch_mlp"] = (best_mlp, cal_mlp, best_mlp_params)

    return results


class _ScaledSklearnWrapper:
    """Pairs a fitted StandardScaler with an sklearn classifier cleanly for pickling."""

    def __init__(self, scaler: StandardScaler, estimator: Any) -> None:
        self.scaler = scaler
        self.estimator = estimator

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return self.estimator.predict_proba(self.scaler.transform(X))

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.estimator.predict(self.scaler.transform(X))
