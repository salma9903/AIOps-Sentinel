"""Page Overview : vue globale de l'infrastructure."""
import pandas as pd
import plotly.express as px
import streamlit as st

from config import DEVICES


def render(detected, incidents):
    st.title("Overview")
    last_ts = detected["timestamp"].max()
    recent = detected[detected["timestamp"] > last_ts - pd.Timedelta(minutes=15)]
    open_inc = [i for i in incidents if i["status"] != "resolved"]
    devices_in_alert = sorted(recent.loc[recent["is_anomaly"], "device"].unique())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Équipements supervisés", len(DEVICES))
    c2.metric("État global", "⚠️ Dégradé" if devices_in_alert else "✅ Normal")
    c3.metric("Incidents ouverts", len(open_inc))
    c4.metric("Mesures anormales (total)", int(detected["is_anomaly"].sum()))

    if devices_in_alert:
        st.error(f"Anomalie en cours (15 dernières minutes) : {', '.join(devices_in_alert)}")

    st.subheader("État par équipement (dernière mesure)")
    last = detected.sort_values("timestamp").groupby("device").tail(1).set_index("device")
    cols = st.columns(len(DEVICES))
    for col, dev in zip(cols, DEVICES):
        r = last.loc[dev]
        icon = "🔴" if dev in devices_in_alert else "🟢"
        col.markdown(f"**{icon} {dev}**")
        col.caption(f"CPU {r['cpu_usage']:.0f}% · RAM {r['memory_usage']:.0f}%  \n"
                    f"Latence {r['latency_ms']:.0f} ms · Perte {r['packet_loss']:.1f}%")

    st.subheader("Dernières alertes")
    if incidents:
        st.dataframe(
            [{"Équipement": i["device"], "Début": i["start_time"], "Fin": i["end_time"],
              "Score": i["min_score"], "Métriques": ", ".join(i["abnormal_metrics"]),
              "Statut": i["status"]} for i in incidents[:8]],
            hide_index=True)
    else:
        st.info("Aucune alerte.")

    st.subheader("Anomalies détectées par heure")
    hourly = (detected.set_index("timestamp").groupby("device")["is_anomaly"]
              .resample("1h").sum().reset_index())
    fig = px.bar(hourly, x="timestamp", y="is_anomaly", color="device",
                 labels={"is_anomaly": "Mesures anormales", "timestamp": ""})
    fig.update_layout(height=320, margin=dict(t=10, b=10), legend_title_text="")
    st.plotly_chart(fig)
