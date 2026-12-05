from config import METRICS_FILE
from ml_engine.anomaly_detector import AnomalyDetector, group_incidents
from preprocessing.data_processor import load_metrics, add_features
from llm_engine.incident_analyzer import IncidentAnalyzer

detector = AnomalyDetector.load()
incidents = group_incidents(detector.detect(add_features(load_metrics(METRICS_FILE))))
analyzer = IncidentAnalyzer(detector.baseline["median"])

print("Mode LLM :", analyzer.mode)
print("\n=== PROMPT ENVOYÉ AU LLM ===")
print(analyzer.build_prompt(incidents[0]))
print("\n=== RÉPONSE ===")
print(analyzer.analyze(incidents[0]))
if analyzer.client.last_error:
    print("\n ERREUR API :", analyzer.client.last_error)