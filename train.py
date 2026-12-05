"""Pipeline complet hors dashboard : génération -> entraînement -> évaluation -> sauvegarde.

Usage :
    python train.py
"""
from config import LABELS_FILE, METRICS_FILE, MODEL_FILE
from data_generator.generate_metrics import main as generate
from ml_engine.anomaly_detector import group_incidents
from ml_engine.model_evaluation import train_and_evaluate


def main():
    if not METRICS_FILE.exists() or not LABELS_FILE.exists():
        generate()
    detector, detected, m = train_and_evaluate()
    detector.save()
    print(f"Modèle sauvegardé -> {MODEL_FILE}")
    print(f"Precision={m['precision']}  Recall={m['recall']}  F1={m['f1']}  "
          f"FPR={m['false_positive_rate']}")
    print(f"Matrice de confusion [[TN, FP], [FN, TP]] = {m['confusion_matrix']}")
    print(f"Rappel par scénario : {m['recall_by_scenario']}")
    print(f"{len(group_incidents(detected))} incidents regroupés")


if __name__ == "__main__":
    main()
