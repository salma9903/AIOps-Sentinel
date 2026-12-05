"""Détection d'anomalies avec Isolation Forest (non supervisé).

predict() renvoie  1 = normal, -1 = anomalie.
decision_function() renvoie un score : plus il est bas, plus l'observation
est inhabituelle. Ce n'est PAS une probabilité de panne.
"""
import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import CONTAMINATION, FEATURES, MODEL_FILE, MODELS_DIR, RANDOM_STATE, RAW_METRICS


class AnomalyDetector:
    def __init__(self, contamination=CONTAMINATION):
        self.pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("model", IsolationForest(n_estimators=200, contamination=contamination,
                                      random_state=RANDOM_STATE)),
        ])
        self.baseline = None  # statistiques "normales" pour expliquer les anomalies

    def fit(self, df):
        X = df[FEATURES]
        self.pipeline.fit(X)
        # Baseline robuste (médiane / écart interquartile) des données d'entraînement
        q1, q3 = df[RAW_METRICS].quantile(0.25), df[RAW_METRICS].quantile(0.75)
        self.baseline = {"median": df[RAW_METRICS].median(), "iqr": (q3 - q1).replace(0, 1)}
        return self

    def detect(self, df):
        """Ajoute les colonnes prediction, anomaly_score, is_anomaly, abnormal_metrics."""
        out = df.copy()
        X = out[FEATURES]
        out["prediction"] = self.pipeline.predict(X)
        out["anomaly_score"] = self.pipeline.decision_function(X).round(4)
        out["is_anomaly"] = out["prediction"] == -1
        out["abnormal_metrics"] = [
            ", ".join(self.explain_row(row)) if a else ""
            for (_, row), a in zip(out.iterrows(), out["is_anomaly"])
        ]
        return out

    def explain_row(self, row, threshold=3.0):
        """Indicateurs associés à une anomalie : métriques très éloignées de la
        baseline (score robuste |x - médiane| / IQR > seuil)."""
        z = (row[RAW_METRICS] - self.baseline["median"]).abs() / self.baseline["iqr"]
        z = z[z > threshold].sort_values(ascending=False)
        return list(z.index)

    def save(self, path=MODEL_FILE):
        MODELS_DIR.mkdir(exist_ok=True)
        joblib.dump(self, path)

    @staticmethod
    def load(path=MODEL_FILE):
        return joblib.load(path)


def group_incidents(detected, max_gap_minutes=3, min_points=2):
    """Regroupe les anomalies consécutives d'un même équipement en incidents."""
    anomalies = detected[detected["is_anomaly"]].sort_values(["device", "timestamp"])
    incidents = []
    for device, grp in anomalies.groupby("device"):
        gap = grp["timestamp"].diff() > pd.Timedelta(minutes=max_gap_minutes)
        for _, block in grp.groupby(gap.cumsum()):
            if len(block) < min_points:
                continue  # un point isolé = probablement du bruit
            metrics = sorted({m for s in block["abnormal_metrics"] for m in s.split(", ") if m})
            incidents.append({
                "device": device,
                "start_time": block["timestamp"].min(),
                "end_time": block["timestamp"].max(),
                "n_points": len(block),
                "min_score": float(block["anomaly_score"].min()),
                "abnormal_metrics": metrics,
                "peak": {k: round(float(block[k].max()), 2) for k in
                         ["cpu_usage", "memory_usage", "latency_ms", "packet_loss"]}
                        | {"bandwidth_mbps": round(float(block["bandwidth_mbps"].min()), 2)},
            })
    return sorted(incidents, key=lambda i: i["start_time"])
