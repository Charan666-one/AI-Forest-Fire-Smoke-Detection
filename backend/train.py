"""Reproducible training pipeline for the fire/smoke classifier.

Run from the backend/ directory:

    python train.py

Produces:
    forest_fire_model.pkl   the serialized RandomForest classifier
    metrics.json            a model card with evaluation metrics

The random seed and split are fixed so the artifact is byte-for-byte
reproducible on the same scikit-learn version.
"""

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import cross_val_score, train_test_split

TARGET = "fire_label"
RANDOM_STATE = 42
DEFAULT_DATASET = Path(__file__).resolve().parents[1] / "dataset" / "Forest Fire Smoke Dataset - Sheet1 (1).csv"
MODEL_OUT = Path(__file__).resolve().parent / "forest_fire_model.pkl"
METRICS_OUT = Path(__file__).resolve().parent / "metrics.json"


def train(dataset: Path) -> dict:
    df = pd.read_csv(dataset)
    y = df[TARGET]
    x = df.drop(columns=[TARGET])

    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )

    model = RandomForestClassifier(n_estimators=100, random_state=RANDOM_STATE)
    model.fit(x_train, y_train)

    y_pred = model.predict(x_test)
    y_prob = model.predict_proba(x_test)[:, 1]
    cv_scores = cross_val_score(model, x, y, cv=5, scoring="roc_auc")

    metrics = {
        "algorithm": "RandomForestClassifier",
        "sklearn_version": sklearn.__version__,
        "n_samples": int(len(df)),
        "n_features": int(x.shape[1]),
        "features": list(x.columns),
        "test_size": 0.2,
        "random_state": RANDOM_STATE,
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision_fire": round(float(precision_score(y_test, y_pred)), 4),
        "recall_fire": round(float(recall_score(y_test, y_pred)), 4),
        "f1_fire": round(float(f1_score(y_test, y_pred)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "roc_auc_cv_mean": round(float(cv_scores.mean()), 4),
        "roc_auc_cv_std": round(float(cv_scores.std()), 4),
        "feature_importance": {
            name: round(float(score), 4)
            for name, score in sorted(
                zip(x.columns, model.feature_importances_, strict=True),
                key=lambda t: t[1],
                reverse=True,
            )
        },
    }

    joblib.dump(model, MODEL_OUT)
    METRICS_OUT.write_text(json.dumps(metrics, indent=2))
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the fire/smoke classifier")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    args = parser.parse_args()

    if not args.dataset.exists():
        raise SystemExit(f"Dataset not found: {args.dataset}")

    metrics = train(args.dataset)
    print(f"Saved model  -> {MODEL_OUT}")
    print(f"Saved metrics -> {METRICS_OUT}")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
