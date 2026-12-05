"""Page AI Assistant : chatbot ancré sur les données de l'application."""
import streamlit as st

from config import RAW_METRICS

SUGGESTIONS = ["Why was an anomaly detected?", "What could explain this high latency?",
               "Which metrics are abnormal?", "What should I investigate first?"]


def _metrics_summary(detected):
    last = detected.sort_values("timestamp").groupby("device").tail(1)
    lines = ["État actuel (dernière mesure par équipement) :"]
    for _, r in last.iterrows():
        vals = ", ".join(f"{m}={r[m]}" for m in RAW_METRICS)
        lines.append(f"- {r['device']} : {vals} | anomalie={bool(r['is_anomaly'])}")
    lines.append("Incidents enregistrés :")
    return "\n".join(lines)


def render(analyzer, store, detected):
    st.title("AI Assistant")
    st.caption("L'assistant répond à partir des métriques et incidents de l'application.")

    cols = st.columns(len(SUGGESTIONS))
    clicked = None
    for col, q in zip(cols, SUGGESTIONS):
        if col.button(q):
            clicked = q

    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    question = st.chat_input("Pose une question sur l'infrastructure...") or clicked
    if question:
        st.session_state.chat.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"), st.spinner("Réflexion..."):
            answer = analyzer.ask(question, store.all(), _metrics_summary(detected))
            st.markdown(answer)
        st.session_state.chat.append({"role": "assistant", "content": answer})
