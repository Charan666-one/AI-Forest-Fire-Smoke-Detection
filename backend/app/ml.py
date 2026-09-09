"""Model service layer: loading, inference, and derived metadata.

Keeping all scikit-learn interaction here means the API layer never touches the
estimator directly, which makes the model easy to swap or mock in tests.
"""

import hashlib
import logging
from pathlib import Path

import joblib
import pandas as pd

from .schemas import FEATURE_NAMES

logger = logging.getLogger(__name__)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            digest.update(chunk)
    return digest.hexdigest()

# Probability thresholds → human-readable risk band.
RISK_BANDS = ((0.30, "Low"), (0.60, "Moderate"), (0.85, "High"))


def get_risk_level(probability: float) -> str:
    for threshold, label in RISK_BANDS:
        if probability < threshold:
            return label
    return "Critical"


class ModelNotLoadedError(RuntimeError):
    """Raised when inference is attempted before the model is loaded."""


class FireModel:
    """Wraps the serialized RandomForest classifier and its inference logic."""

    def __init__(self, model_path: str | Path) -> None:
        self.model_path = Path(model_path)
        self._model = None
        self.sha256: str | None = None

    def load(self) -> "FireModel":
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Model artifact not found at '{self.model_path}'. "
                "Train it first with `python train.py`."
            )
        self.sha256 = _sha256(self.model_path)
        logger.info("Loading model from %s (sha256=%s)", self.model_path, self.sha256[:12])
        self._model = joblib.load(self.model_path)
        n_features = getattr(self._model, "n_features_in_", "unknown")
        logger.info("Model loaded (n_features=%s)", n_features)
        return self

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def _to_frame(self, rows: list[list[float]]) -> pd.DataFrame:
        # Named columns silence sklearn's missing-feature-names warning and make
        # column ordering explicit rather than positional.
        return pd.DataFrame(rows, columns=FEATURE_NAMES)

    def _require_loaded(self) -> None:
        if not self.is_loaded:
            raise ModelNotLoadedError("Model is not loaded")

    @staticmethod
    def _result(prediction: int, probability: float) -> dict:
        confidence = probability if prediction == 1 else 1 - probability
        return {
            "fire_detected": bool(prediction),
            "fire_probability": round(probability, 4),
            "confidence": round(confidence, 4),
            "risk_level": get_risk_level(probability),
        }

    def predict(self, features: dict) -> dict:
        self._require_loaded()
        frame = self._to_frame([[features[name] for name in FEATURE_NAMES]])
        prediction = int(self._model.predict(frame)[0])
        probability = float(self._model.predict_proba(frame)[0][1])
        return self._result(prediction, probability)

    def predict_batch(self, samples: list[dict]) -> list[dict]:
        self._require_loaded()
        rows = [[s[name] for name in FEATURE_NAMES] for s in samples]
        frame = self._to_frame(rows)
        predictions = self._model.predict(frame)
        probabilities = self._model.predict_proba(frame)[:, 1]
        return [
            self._result(int(pred), float(prob))
            for pred, prob in zip(predictions, probabilities, strict=True)
        ]

    def feature_importance(self) -> list[dict]:
        self._require_loaded()
        importances = getattr(self._model, "feature_importances_", None)
        if importances is None:
            return []
        pairs = [
            {"name": name, "importance": round(float(score), 4)}
            for name, score in zip(FEATURE_NAMES, importances, strict=True)
        ]
        return sorted(pairs, key=lambda d: d["importance"], reverse=True)
