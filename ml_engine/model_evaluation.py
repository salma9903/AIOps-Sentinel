"""Évaluation du détecteur avec les labels des scénarios simulés.

Les labels ne servent QU'À l'évaluation : ils ne sont jamais donnés au modèle.

Usage :
    python -m ml_engine.model_evaluation
"""
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from config import LABELS_FILE, METRICS_FILE
from ml_engine.anomaly_detector import AnomalyDetector
from preprocessing.data_processor import add_features, load_metrics


def evaluate(detected, labels):
    merged = detected.merge(labels, on=["timestamp", "device"], how="inner")
    y_true = (merged["scenario_label"] != "normal").astype(int)
    y_pred = merged["is_anomaly"].astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "precision": round(precision_score(y_true, y_pred, zero_division=0), 3),
        "recall": round(recall_score(y_true, y_pred, zero_division=0), 3),
        "f1": round(f1_score(y_true, y_pred, zero_division=0), 3),
        "false_positive_rate": round(fp / (fp + tn), 3) if (fp + tn) else 0.0,
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "recall_by_scenario": merged[y_true == 1].groupby("scenario_label")["is_anomaly"]
                                                .mean().round(3).to_dict(),
    }


def train_and_evaluate(contamination=None):
    df = add_features(load_metrics(METRICS_FILE))
    labels = pd.read_csv(LABELS_FILE, parse_dates=["timestamp"])
    detector = AnomalyDetector(contamination) if contamination else AnomalyDetector()
    detector.fit(df)
    detected = detector.detect(df)
    return detector, detected, evaluate(detected, labels)


def main():
    for c in [0.03, 0.05, 0.06, 0.08, 0.10]:
        _, _, m = train_and_evaluate(c)
        print(f"contamination={c:.2f}  P={m['precision']}  R={m['recall']}  "
              f"F1={m['f1']}  FPR={m['false_positive_rate']}")


if __name__ == "__main__":
    main()
