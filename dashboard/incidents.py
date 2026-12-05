"""Page AI Incident Analysis + historique des incidents."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config import METRIC_LABELS
from storage.incident_history import STATUSES

STATUS_ICON = {"open": "🔴", "acknowledged": "🟠", "resolved": "🟢"}


def _incident_chart(detected, inc):
    start = pd.Timestamp(inc["start_time"]) - pd.Timedelta(minutes=30)
    end = pd.Timestamp(inc["end_time"]) + pd.Timedelta(minutes=15)
    d = detected[(detected["device"] == inc["device"])
                 & detected["timestamp"].between(start, end)]
    fig = go.Figure()
    for m in ["cpu_usage", "memory_usage", "latency_ms", "packet_loss"]:
        fig.add_trace(go.Scatter(x=d["timestamp"], y=d[m], name=METRIC_LABELS[m]))
    fig.add_vrect(x0=inc["start_time"], x1=inc["end_time"], fillcolor="red", opacity=0.12,
                  line_width=0)
    fig.update_layout(height=300, margin=dict(t=10, b=10), legend=dict(orientation="h"))
    return fig


def render(store, analyzer, detected):
    st.title("AI Incident Analysis")
    incidents = store.all()
    if not incidents:
        st.info("Aucun incident. Déclenche un incident depuis la barre latérale.")
        return

    tab_detail, tab_history = st.tabs(["Analyse d'un incident", "Historique & rapport"])

    with tab_detail:
        labels = {i["id"]: f"{STATUS_ICON[i['status']]} #{i['id']} — {i['device']} — "
                           f"{i['start_time']}" for i in incidents}
        inc_id = st.selectbox("Incident", list(labels), format_func=labels.get)
        inc = next(i for i in incidents if i["id"] == inc_id)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Mesures anormales", inc["n_points"])
        c2.metric("Score min.", inc["min_score"])
        c3.metric("CPU pic", f"{inc['peak']['cpu_usage']}%")
        c4.metric("Latence pic", f"{inc['peak']['latency_ms']} ms")
        st.caption("Métriques signalées par le moteur ML : "
                   + (", ".join(METRIC_LABELS[m] for m in inc["abnormal_metrics"])
                      or "combinaison de métriques"))
        st.plotly_chart(_incident_chart(detected, inc))

        col_a, col_b = st.columns([1, 1])
        if col_a.button("🤖 Analyser / ré-analyser avec l'IA"):
            with st.spinner("Analyse LLM en cours..."):
                inc["analysis"] = analyzer.analyze(inc)
                store.update(inc["id"], analysis=inc["analysis"])
        new_status = col_b.selectbox("Statut", STATUSES, index=STATUSES.index(inc["status"]),
                                    key=f"status_{inc_id}")
        if new_status != inc["status"]:
            store.update(inc["id"], status=new_status)
            st.rerun()

        st.subheader("Analyse générée")
        if inc["analysis"]:
            st.markdown(inc["analysis"])
            st.caption(f"Généré par : {analyzer.mode}. Les causes sont des pistes de diagnostic, "
                       "pas une cause racine confirmée.")
        else:
            st.info("Pas encore analysé. Clique sur « Analyser avec l'IA ».")

    with tab_history:
        df = pd.DataFrame([{
            "id": i["id"], "statut": i["status"], "équipement": i["device"],
            "début": i["start_time"], "fin": i["end_time"], "mesures": i["n_points"],
            "score_min": i["min_score"], "métriques": ", ".join(i["abnormal_metrics"]),
            "analysé": bool(i["analysis"])} for i in incidents])
        st.dataframe(df, hide_index=True)
        st.bar_chart(df.groupby("équipement").size())

        report = "# Rapport d'incidents — AIOps Sentinel\n\n" + "\n\n---\n\n".join(
            f"## Incident #{i['id']} — {i['device']} ({i['status']})\n"
            f"Période : {i['start_time']} → {i['end_time']}\n\n"
            + (i["analysis"] or "_Non analysé_") for i in incidents)
        c1, c2 = st.columns(2)
        c1.download_button("⬇️ Export CSV", df.to_csv(index=False), "incidents.csv")
        c2.download_button("⬇️ Rapport Markdown", report, "rapport_incidents.md")
