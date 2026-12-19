"""Page 2 : derniers evenements et sante des flux, rafraichis toutes les 10 secondes."""
import pandas as pd
import streamlit as st

from dashboard.components import charts as ch
from dashboard.components import ui
from dashboard.utils.db import query
from dashboard.utils.format import label, mad, number, pct

ui.header("Suivi en temps réel", "Événements reçus par Kafka et traités par Spark Structured Streaming. La page se rafraîchit toutes les 10 secondes.")


def ago(ts) -> str:
    if ts is None or pd.isna(ts):
        return "jamais"
    s = max(0, (pd.Timestamp.now(tz="UTC") - pd.to_datetime(ts, utc=True)).total_seconds())
    return f"il y a {s:.0f} s" if s < 90 else f"il y a {s / 60:.0f} min" if s < 5400 else f"il y a {s / 3600:.0f} h" if s < 172800 else f"il y a {s / 86400:.0f} j"


@st.fragment(run_every=10)
def live() -> None:
    last = query("SELECT max(measured_at) AS t FROM monitoring.ingestion_metrics WHERE source_type='stream'")
    if last is None or last.empty or pd.isna(last.t[0]):
        ui.empty("Aucun micro-lot reçu pour l'instant", "Démarrez le streaming puis la simulation.", ".\\scripts\\run_streaming.ps1")
        return
    age = (pd.Timestamp.now(tz="UTC") - pd.to_datetime(last.t[0], utc=True)).total_seconds()
    m = query("""SELECT coalesce(sum(received),0) AS received, coalesce(sum(rejected),0) AS rejected, coalesce(sum(duplicates),0) AS duplicates, max(latency_p95_s) AS p95
      FROM monitoring.ingestion_metrics WHERE source_type='stream' AND measured_at > now() - interval '15 minutes'""").iloc[0]
    today = query("""SELECT coalesce(sum(served_drinks),0) AS s, coalesce(sum(billed_drinks),0) AS b, coalesce(sum(gap),0) AS g, coalesce(sum(revenue),0) AS r, max(business_date) AS d
      FROM gold.gold_transaction_reconciliation WHERE business_date=(SELECT max(business_date) FROM gold.gold_transaction_reconciliation)""").iloc[0]
    prov = query("SELECT coalesce(sum(gap),0) AS g, count(*) AS n FROM gold.gold_transaction_reconciliation WHERE gap_status='provisoire'").iloc[0]
    ui.kpis([
        {"label": "Statut du flux", "value": "Actif" if age < 300 else "En attente", "note": f"Dernier micro-lot {ago(last.t[0])}"},
        {"label": "Messages reçus, 15 min", "value": number(m.received), "note": f"{number(m.received / 15, 1)} par minute"},
        {"label": f"Servies le {pd.to_datetime(today.d):%d/%m}", "value": number(today.s)},
        {"label": f"Facturées le {pd.to_datetime(today.d):%d/%m}", "value": number(today.b), "note": mad(today.r)},
        {"label": "Écart provisoire", "value": number(prov.g), "unit": "boissons", "note": f"{int(prov.n)} fenêtre(s) encore ouverte(s)"},
        {"label": "Latence d'ingestion, p95", "value": number(m.p95, 1), "unit": "s", "note": f"{number(m.rejected)} rejet(s), {number(m.duplicates)} doublon(s)"}])
    rate = query("""SELECT date_trunc('minute', measured_at) AS t, sum(received) AS n FROM monitoring.ingestion_metrics
      WHERE source_type='stream' AND measured_at > now() - interval '60 minutes' GROUP BY 1 ORDER BY 1""")
    if not rate.empty:
        rate["t"] = pd.to_datetime(rate.t, utc=True).dt.tz_convert("Africa/Casablanca").dt.tz_localize(None)
        import plotly.graph_objects as go
        fig = go.Figure(go.Bar(x=rate.t, y=rate.n, marker_color=ch.CARAMEL, hovertemplate="%{x|%H:%M} : %{y} messages<extra></extra>"))
        ch.show(fig, "Messages traités par minute, dernière heure", "debit", 240, "Messages")
    a, b = st.columns(2)
    with a:
        st.subheader("Derniers services observés")
        e = query("""SELECT event_ts AT TIME ZONE 'Africa/Casablanca' AS heure, cafe_id, object_type, confidence, lambda_origin FROM dw.fact_services ORDER BY event_ts DESC LIMIT 15""")
        if ui.ok(e):
            e["lambda_origin"] = e.lambda_origin.map(label)
            st.dataframe(e, hide_index=True, width="stretch", column_config={"heure": st.column_config.DatetimeColumn("Heure locale", format="DD/MM HH:mm:ss"), "cafe_id": "Café", "object_type": "Objet",
                         "confidence": st.column_config.NumberColumn("Confiance", format="%.2f"), "lambda_origin": "Chemin"})
    with b:
        st.subheader("Dernières transactions")
        t = query("""SELECT transaction_ts AT TIME ZONE 'Africa/Casablanca' AS heure, cafe_id, transaction_id, status, sum(quantity) AS q, sum(net_amount) AS net FROM dw.fact_sales
          GROUP BY 1,2,3,4 ORDER BY 1 DESC LIMIT 15""")
        if ui.ok(t):
            st.dataframe(t, hide_index=True, width="stretch", column_config={"heure": st.column_config.DatetimeColumn("Heure locale", format="DD/MM HH:mm:ss"), "cafe_id": "Café", "transaction_id": "Ticket",
                         "status": "Statut", "q": "Boissons", "net": st.column_config.NumberColumn("Net (MAD)", format="%.2f")})
    st.subheader("Écarts provisoires")
    g = query("""SELECT business_date, business_hour, cafe_id, served_drinks, billed_drinks, gap, gap_rate_pct FROM gold.gold_transaction_reconciliation
      WHERE gap_status='provisoire' ORDER BY business_date DESC, business_hour DESC, cafe_id LIMIT 20""")
    if ui.ok(g, "Aucune fenêtre ouverte", "Les écarts restent provisoires pendant 2 heures, le temps de recevoir les facturations tardives."):
        g["gap_rate_pct"] = g.gap_rate_pct.map(pct)
        st.dataframe(g, hide_index=True, width="stretch", column_config={"business_date": "Date", "business_hour": "Heure", "cafe_id": "Café", "served_drinks": "Servies", "billed_drinks": "Facturées",
                     "gap": "Écart", "gap_rate_pct": "Taux"})


live()
