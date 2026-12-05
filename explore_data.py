import pandas as pd
from config import METRICS_FILE, LABELS_FILE
from preprocessing.data_processor import load_metrics, add_features

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", None)

# 1. Chargement + nettoyage
df = load_metrics(METRICS_FILE)
print("Lignes après nettoyage :", len(df))
print("Valeurs manquantes :", df.isna().sum().sum())

# 2. Ajout des variations (features)
df = add_features(df)
print("\n=== Les 5 premières lignes avec les nouvelles colonnes ===")
print(df[["timestamp", "device", "cpu_usage", "cpu_change",
          "latency_ms", "latency_change"]].head())

# 3. Moyennes par scénario (avec les labels, juste pour comprendre)
labels = pd.read_csv(LABELS_FILE, parse_dates=["timestamp"])
m = df.merge(labels, on=["timestamp", "device"])
print("\n=== Moyenne des métriques par scénario ===")
print(m.groupby("scenario_label")[["cpu_usage", "memory_usage", "latency_ms",
                                   "packet_loss", "bandwidth_mbps"]].mean().round(1))

# 4. Zoom sur le début d'un incident
debut = m[m["scenario_label"] != "normal"].iloc[0]
fenetre = m[(m["device"] == debut["device"]) &
            m["timestamp"].between(debut["timestamp"] - pd.Timedelta(minutes=3),
                                   debut["timestamp"] + pd.Timedelta(minutes=3))]
print(f"\n=== Début d'incident sur {debut['device']} ===")
print(fenetre[["timestamp", "cpu_usage", "cpu_change", "latency_ms",
               "latency_change", "scenario_label"]])