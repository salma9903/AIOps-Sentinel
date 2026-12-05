"""AIOps Sentinel — point d'entrée Streamlit.

    streamlit run app.py
"""
import streamlit as st

from config import DEVICES, LABELS_FILE, METRICS_FILE, MODEL_FILE
from dashboard import assistant, evaluation, incidents, monitoring, overview
from data_generator.generate_metrics import main as generate_data
from llm_engine.incident_analyzer import IncidentAnalyzer
from ml_engine.anomaly_detector import AnomalyDetector, group_incidents
from ml_engine.model_evaluation import train_and_evaluate
from monitoring.metrics_collector import MetricsCollector
from preprocessing.data_processor import add_features
from storage.incident_history import IncidentStore

st.set_page_config(page_title="AIOps Sentinel", page_icon="🛰️", layout="wide")


# ------------------------------------------------------------------ initialisation
@st.cache_resource(show_spinner="Entraînement du modèle Isolation Forest...")
def load_detector():
    if not METRICS_FILE.exists() or not LABELS_FILE.exists():
        generate_data()
    if MODEL_FILE.exists():
        return AnomalyDetector.load()
    detector, _, _ = train_and_evaluate()
    detector.save()
    return detector


def run_detection():
    """Détection ML sur tout l'historique + enregistrement des nouveaux incidents."""
    s = st.session_state
    s.detected = s.detector.detect(add_features(s.collector.history))
    new = 0
    for inc in group_incidents(s.detected):
        new += s.store.add(inc)
    return new


def init_state():
    s = st.session_state
    if "collector" in s:
        return
    s.detector = load_detector()
    s.collector = MetricsCollector()
    s.store = IncidentStore()
    s.analyzer = IncidentAnalyzer(s.detector.baseline["median"])
    s.chat = []
    if run_detection():          # premier lancement : l'historique vient d'être chargé
        s.store.resolve_all()    # les incidents passés sont considérés comme traités


init_state()
s = st.session_state

# ------------------------------------------------------------------ barre latérale
st.sidebar.title("🛰️ AIOps Sentinel")
st.sidebar.caption("Monitoring • ML Anomaly Detection • LLM Incident Analysis")
page = st.sidebar.radio("Navigation", ["Overview", "Infrastructure Monitoring",
                                       "AI Incident Analysis", "AI Assistant", "ML Evaluation"])

st.sidebar.divider()
st.sidebar.subheader("Simulation")
if st.sidebar.button("▶️ Avancer de 10 min (normal)"):
    s.collector.next_batch(10)
    run_detection()

scenario = st.sidebar.selectbox("Scénario d'incident", ["combined", "resource_overload",
                                                        "network_degradation"],
                                format_func={"combined": "Surcharge CPU + dégradation réseau",
                                             "resource_overload": "Surcharge de ressources",
                                             "network_degradation": "Dégradation réseau"}.get)
target = st.sidebar.selectbox("Équipement cible", DEVICES)
if st.sidebar.button("🔥 Déclencher l'incident", type="primary"):
    s.collector.next_batch(10, incident=scenario, target=target)
    new = run_detection()
    # Analyse LLM automatique des nouveaux incidents
    for inc in s.store.all()[:new]:
        if not inc["analysis"]:
            with st.spinner(f"Analyse LLM de l'incident sur {inc['device']}..."):
                s.store.update(inc["id"], analysis=s.analyzer.analyze(inc))
    if new:
        st.sidebar.success(f"{new} nouvel(s) incident(s) détecté(s) par le ML")
    else:
        st.sidebar.info("Aucune anomalie détectée par le ML sur cette période")

if st.sidebar.button("♻️ Réinitialiser la démo"):
    s.store.clear()
    for k in list(s.keys()):
        del s[k]
    st.rerun()

st.sidebar.divider()
st.sidebar.caption(f"LLM : **{s.analyzer.mode}**")
if s.analyzer.client.last_error:
    st.sidebar.warning("Erreur API LLM, bascule en mode démo.")

# ------------------------------------------------------------------ pages
if page == "Overview":
    overview.render(s.detected, s.store.all())
elif page == "Infrastructure Monitoring":
    monitoring.render(s.detected)
elif page == "AI Incident Analysis":
    incidents.render(s.store, s.analyzer, s.detected)
elif page == "AI Assistant":
    assistant.render(s.analyzer, s.store, s.detected)
else:
    evaluation.render()
