"""Nettoyage des données et extraction des caractéristiques."""
import pandas as pd

from config import FEATURES, RAW_METRICS


def load_metrics(path):
    df = pd.read_csv(path, parse_dates=["timestamp"])
    return clean(df)


def clean(df):
    """Valeurs manquantes, valeurs invalides, types."""
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.dropna(subset=["timestamp", "device"])
    # Interpolation des trous éventuels, par équipement
    df[RAW_METRICS] = df.groupby("device")[RAW_METRICS].transform(
        lambda s: s.interpolate(limit_direction="both"))
    # Bornes physiques : un pourcentage n'est jamais < 0 ou > 100
    for col in ["cpu_usage", "memory_usage", "packet_loss"]:
        df = df[(df[col] >= 0) & (df[col] <= 100)]
    df = df[(df["latency_ms"] >= 0) & (df["bandwidth_mbps"] >= 0)]
    return df.sort_values(["device", "timestamp"]).reset_index(drop=True)


def add_features(df):
    """Ajoute les variations : une hausse brutale est souvent plus parlante
    qu'une valeur élevée isolée."""
    df = df.sort_values(["device", "timestamp"]).copy()
    g = df.groupby("device")
    df["cpu_change"] = g["cpu_usage"].diff().fillna(0)
    df["latency_change"] = g["latency_ms"].diff().fillna(0)
    return df.reset_index(drop=True)


def get_feature_matrix(df):
    return df[FEATURES]
