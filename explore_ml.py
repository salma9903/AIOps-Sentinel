import pandas as pd
from config import METRICS_FILE, LABELS_FILE
from ml_engine.anomaly_detector import AnomalyDetector, group_incidents
from preprocessing.data_processor import load_metrics, add_features

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", None)

detector = AnomalyDetector.load()
df = detector.detect(add_features(load_metrics(METRICS_FILE)))
labels = pd.read_csv(LABELS_FILE, parse_dates=["timestamp"])
m = df.merge(labels, on=["timestamp", "device"])

print("=== Score d'anomalie moyen par scénario (plus bas = plus anormal) ===")
print(m.groupby("scenario_label")["anomaly_score"].agg(["mean", "min", "max"]).round(3))

print("\n=== Exemple de fausse alerte (normal mais signalé) ===")
print(m[(m.scenario_label == "normal") & m.is_anomaly]
      [["timestamp", "device", "cpu_usage", "latency_ms", "cpu_change",
        "latency_change", "anomaly_score"]].head(3))

print("\n=== Premier incident regroupé ===")
inc = group_incidents(df)[0]
for k, v in inc.items():
    print(f"{k:18}: {v}")