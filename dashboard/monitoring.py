"""Page Infrastructure Monitoring : séries temporelles + anomalies ML."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config import DEVICES, METRIC_LABELS, RAW_METRICS


def render(detected):
    st.title("Infrastructure Monitoring")
    c1, c2 = st.columns([2, 1])
    devices = c1.multiselect("Équipements", DEVICES, default=DEVICES)
    hours = c2.slider("Fenêtre (heures)", 1, 36, 6)

    end = detected["timestamp"].max()
    view = detected[(detected["timestamp"] > end - pd.Timedelta(hours=hours))
                    & detected["device"].isin(devices)]

    for metric in RAW_METRICS:
        fig = go.Figure()
        for dev in devices:
            d = view[view["device"] == dev]
            fig.add_trace(go.Scatter(x=d["timestamp"], y=d[metric], mode="lines",
                                     name=dev, line=dict(width=1.5)))
                # On ne marque que les points où CETTE métrique est en cause
        anom = view[view["is_anomaly"] & view["abnormal_metrics"].str.contains(metric)]
        fig.add_trace(go.Scatter(x=anom["timestamp"], y=anom[metric], mode="markers",
                                 name="Anomalie ML", marker=dict(color="red", size=7,
                                                                 symbol="x")))
        fig.update_layout(title=METRIC_LABELS[metric], height=280,
                          margin=dict(t=40, b=10), legend=dict(orientation="h", y=-0.2))
        st.plotly_chart(fig)

    with st.expander("Données brutes et score d'anomalie"):
        st.caption("Le score d'anomalie (decision_function) n'est pas une probabilité de panne : "
                   "plus il est bas, plus l'observation est inhabituelle.")
        st.dataframe(view.sort_values("timestamp", ascending=False).head(500),
                     hide_index=True)
