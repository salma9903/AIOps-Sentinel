"""Collecteur de métriques.

Pour le MVP, il lit l'historique simulé et produit de nouveaux points
(fonctionnement normal ou incident injecté). En V2/V3, cette classe sera
remplacée par une collecte Prometheus / Node Exporter sans toucher au reste.
"""
import pandas as pd

from config import DEVICES, METRICS_FILE
from data_generator.generate_metrics import generate_points
from preprocessing.data_processor import load_metrics


class MetricsCollector:
    def __init__(self, path=METRICS_FILE):
        self.history = load_metrics(path)
        self._seed = 1000

    def next_batch(self, minutes=10, incident=None, target="Cloud-Server-01"):
        """Génère `minutes` nouvelles minutes pour tous les équipements.
        incident : None, 'resource_overload', 'network_degradation' ou 'combined'."""
        start = self.history["timestamp"].max() + pd.Timedelta(minutes=1)
        t0 = len(self.history) // len(DEVICES)
        frames = []
        for device in DEVICES:
            self._seed += 1
            scenario = incident if (incident and device == target) else "normal"
            frames.append(generate_points(device, start, minutes, scenario,
                                          seed=self._seed, t0=t0))
        batch = pd.concat(frames, ignore_index=True).drop(columns="scenario_label")
        self.history = pd.concat([self.history, batch], ignore_index=True)
        return batch
