"""Tests : python -m pytest -q"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from data_generator.generate_metrics import generate_dataset, generate_points  # noqa: E402
from llm_engine.incident_analyzer import IncidentAnalyzer  # noqa: E402
from ml_engine.anomaly_detector import AnomalyDetector, group_incidents  # noqa: E402
from ml_engine.model_evaluation import evaluate  # noqa: E402
from preprocessing.data_processor import add_features, clean  # noqa: E402
from storage.incident_history import IncidentStore  # noqa: E402


def _trained():
    df = generate_dataset(n_minutes=800, n_incidents=10, seed=1)
    labels = df[["timestamp", "device", "scenario_label"]]
    feats = add_features(clean(df.drop(columns="scenario_label")))
    det = AnomalyDetector(contamination=0.06).fit(feats)
    return det, feats, labels


def test_label_not_in_features():
    det, feats, _ = _trained()
    assert "scenario_label" not in feats.columns


def test_detector_quality():
    det, feats, labels = _trained()
    m = evaluate(det.detect(feats), labels)
    assert m["recall"] > 0.8 and m["precision"] > 0.6


def test_injected_incident_is_detected():
    det, feats, _ = _trained()
    start = feats["timestamp"].max() + pd.Timedelta(minutes=1)
    new = generate_points("Cloud-Server-01", start, 10, "combined", seed=7)
    full = add_features(pd.concat([feats, new.drop(columns="scenario_label")]))
    detected = det.detect(full)
    incidents = group_incidents(detected[detected["timestamp"] >= start])
    assert any(i["device"] == "Cloud-Server-01" for i in incidents)


def test_demo_analysis_and_store(tmp_path):
    det, feats, _ = _trained()
    inc = group_incidents(det.detect(feats))[0]
    text = IncidentAnalyzer(det.baseline["median"], provider="demo").analyze(inc)
    assert "Causes possibles" in text
    store = IncidentStore(tmp_path / "t.db")
    assert store.add(inc, text) and not store.add(inc, text)  # pas de doublon
    assert len(store.all()) == 1
