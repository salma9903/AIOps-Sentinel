"""Générateur de métriques d'infrastructure synthétiques.

Trois scénarios :
  - normal            : fonctionnement habituel
  - resource_overload : surcharge CPU / RAM, latence qui monte progressivement
  - network_degradation : latence élevée, perte de paquets, débit en baisse

Les plages sont des valeurs de démonstration, pas des seuils universels.

Usage :
    python -m data_generator.generate_metrics
"""
import numpy as np
import pandas as pd

from config import DATA_DIR, DEVICES, LABELS_FILE, METRICS_FILE

NORMAL = "normal"
OVERLOAD = "resource_overload"
NETWORK = "network_degradation"


def _normal_values(rng, n, t0=0):
    """Valeurs normales avec un léger cycle (charge jour/nuit) + bruit."""
    t = np.arange(t0, t0 + n)
    cycle = np.sin(2 * np.pi * t / 1440)  # cycle de 24 h (1 point = 1 min)
    return {
        "cpu_usage": np.clip(40 + 12 * cycle + rng.normal(0, 5, n), 20, 60),
        "memory_usage": np.clip(50 + 10 * cycle + rng.normal(0, 5, n), 30, 70),
        "latency_ms": np.clip(28 + 6 * cycle + rng.normal(0, 6, n), 10, 50),
        "packet_loss": np.clip(np.abs(rng.normal(0.15, 0.12, n)), 0, 0.5),
        "bandwidth_mbps": np.clip(600 + 80 * cycle + rng.normal(0, 40, n), 400, 800),
    }


def _apply_overload(rng, values, n):
    ramp = np.linspace(0, 1, n)  # montée progressive
    values["cpu_usage"] = rng.uniform(90, 100, n)
    values["memory_usage"] = rng.uniform(85, 98, n)
    values["latency_ms"] = 50 + ramp * 130 + rng.normal(0, 8, n)
    values["packet_loss"] = np.clip(0.3 + ramp * 1.5 + rng.normal(0, 0.2, n), 0, 3)
    return values


def _apply_network(rng, values, n):
    values["latency_ms"] = rng.uniform(150, 300, n)
    values["packet_loss"] = rng.uniform(2, 8, n)
    values["bandwidth_mbps"] = rng.uniform(80, 300, n)
    return values


def generate_points(device, start, n, scenario=NORMAL, seed=None, t0=0):
    """Génère n points (1/min) pour un équipement et un scénario donné.
    Réutilisé par le simulateur temps réel du dashboard."""
    rng = np.random.default_rng(seed)
    values = _normal_values(rng, n, t0)
    if scenario == OVERLOAD:
        values = _apply_overload(rng, values, n)
    elif scenario == NETWORK:
        values = _apply_network(rng, values, n)
    elif scenario == "combined":  # surcharge + dégradation réseau (démo finale)
        values = _apply_overload(rng, values, n)
        values = _apply_network(rng, values, n)
        scenario = "combined_incident"
    df = pd.DataFrame(values)
    df.insert(0, "device", device)
    df.insert(0, "timestamp", pd.date_range(start, periods=n, freq="min"))
    df["scenario_label"] = scenario
    num = df.select_dtypes("number").columns
    df[num] = df[num].round(2)
    return df


def generate_dataset(n_minutes=2000, n_incidents=24, seed=42, start="2026-12-01 00:00"):
    """Dataset complet : n_minutes points par équipement (4 équipements => 8000 lignes)."""
    rng = np.random.default_rng(seed)
    frames = []
    for i, device in enumerate(DEVICES):
        frames.append(generate_points(device, start, n_minutes, NORMAL, seed=seed + i))
    df = pd.concat(frames, ignore_index=True)

    # Injection d'incidents à des positions aléatoires (pas dans les 300 premières minutes)
    for k in range(n_incidents):
        device = DEVICES[k % len(DEVICES)]
        # Serveurs -> surtout surcharge ; équipements réseau -> dégradation réseau
        if "Server" in device:
            scenario = OVERLOAD if rng.random() < 0.7 else NETWORK
        else:
            scenario = NETWORK
        length = int(rng.integers(10, 28))
        offset = int(rng.integers(300, n_minutes - length))
        idx = df.index[df["device"] == device][offset:offset + length]
        start_ts = df.loc[idx[0], "timestamp"]
        incident = generate_points(device, start_ts, length, scenario, seed=seed + 100 + k)
        df.loc[idx, incident.columns[2:]] = incident.iloc[:, 2:].values

    df = df.sort_values(["timestamp", "device"]).reset_index(drop=True)
    return df


def main():
    DATA_DIR.mkdir(exist_ok=True)
    df = generate_dataset()
    # Le label est séparé des métriques pour éviter toute fuite de données
    df.drop(columns="scenario_label").to_csv(METRICS_FILE, index=False)
    df[["timestamp", "device", "scenario_label"]].to_csv(LABELS_FILE, index=False)
    print(f"{len(df)} observations -> {METRICS_FILE.name}")
    print(df["scenario_label"].value_counts().to_string())


if __name__ == "__main__":
    main()
