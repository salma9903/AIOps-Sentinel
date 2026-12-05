"""Page ML Evaluation : performance du détecteur sur les scénarios simulés."""
import plotly.express as px
import streamlit as st

from ml_engine.model_evaluation import train_and_evaluate


@st.cache_data(show_spinner="Évaluation du modèle...")
def _evaluate(contamination):
    _, _, metrics = train_and_evaluate(contamination)
    return metrics


def render():
    st.title("ML Evaluation")
    st.caption("Isolation Forest est non supervisé : les labels des scénarios simulés servent "
               "uniquement à l'évaluation, jamais à l'entraînement (pas de data leakage).")
    c = st.slider("contamination (hypothèse de proportion d'anomalies)", 0.01, 0.15, 0.06, 0.01)
    m = _evaluate(c)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Precision", m["precision"])
    k2.metric("Recall", m["recall"])
    k3.metric("F1-score", m["f1"])
    k4.metric("False Positive Rate", m["false_positive_rate"])

    left, right = st.columns(2)
    fig = px.imshow(m["confusion_matrix"], text_auto=True, color_continuous_scale="Blues",
                    x=["Prédit normal", "Prédit anomalie"], y=["Réel normal", "Réel anomalie"])
    fig.update_layout(title="Matrice de confusion", height=380, coloraxis_showscale=False)
    left.plotly_chart(fig)
    right.subheader("Rappel par scénario")
    right.json(m["recall_by_scenario"])
    right.info("Contamination trop basse → anomalies manquées (recall ↓). "
               "Trop haute → fausses alertes (precision ↓).")
