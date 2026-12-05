"""Configuration centrale d'AIOps Sentinel."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"

METRICS_FILE = DATA_DIR / "infrastructure_metrics.csv"
LABELS_FILE = DATA_DIR / "test_scenarios.csv"
DB_FILE = DATA_DIR / "incidents.db"
MODEL_FILE = MODELS_DIR / "isolation_forest.pkl"

DEVICES = ["Cloud-Server-01", "Cloud-Server-02", "Network-Router-01", "Network-Gateway"]

# Métriques brutes collectées
RAW_METRICS = ["cpu_usage", "memory_usage", "latency_ms", "packet_loss", "bandwidth_mbps"]
# Caractéristiques envoyées au modèle (brutes + variations)
FEATURES = RAW_METRICS + ["cpu_change", "latency_change"]

METRIC_LABELS = {
    "cpu_usage": "CPU (%)",
    "memory_usage": "RAM (%)",
    "latency_ms": "Latence (ms)",
    "packet_loss": "Perte de paquets (%)",
    "bandwidth_mbps": "Débit (Mbps)",
    "cpu_change": "Variation CPU",
    "latency_change": "Variation latence",
}

# ML
CONTAMINATION = float(os.getenv("CONTAMINATION", "0.06"))
RANDOM_STATE = 42

# LLM : "demo" (sans API), "gemini" ou "groq"
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "demo").lower()
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
