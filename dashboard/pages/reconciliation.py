"""Page 4 : services observes contre ventes, anomalies, causes possibles et estimation des pertes."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import charts as ch
from dashboard.components import ui
from dashboard.utils.db import query
from dashboard.utils.format import label, mad, number, pct

ui.header("Réconciliation et anomalies", "Comparaison des boissons vues par la caméra et facturées en caisse, par café et par heure.")
f = ui.filters()
r = query(f"""SELECT business_date AS d, sum(served_drinks) FILTER (WHERE is_comparable) AS served, sum(billed_drinks) FILTER (WHERE is_comparable) AS billed,
  sum(offered_drinks) FILTER (WHERE is_comparable) AS offered, sum(gap) FILTER (WHERE is_comparable) AS gap, sum(gap) FILTER (WHERE is_comparable AND gap_status='provisoire') AS prov,
  count(*) FILTER (WHERE NOT is_comparable) AS blind, count(*) FILTER (WHERE is_comparable AND gap<>0) AS windows,
  sum(estimated_loss) AS loss, sum(estimated_loss_low) AS low, sum(estimated_loss_high) AS high FROM gold.gold_transaction_reconciliation WHERE {ui.WHERE} GROUP BY 1 ORDER BY 1""", f)
if not ui.ok(r):
    st.stop()
t = r.drop(columns="d").sum()
a = query(f"""SELECT anomaly_id, business_date, business_hour, cafe_id, anomaly_type, priority, magnitude, served_drinks, billed_drinks, offered_drinks, estimated_loss, gap_status, possible_causes
  FROM gold.gold_anomalies WHERE {ui.WHERE} ORDER BY business_date DESC, business_hour DESC NULLS LAST""", f)
ui.kpis([{"label": "Écart total", "value": number(t.gap), "unit": "boissons", "note": f"dont {number(t.prov)} provisoire(s)"},
         {"label": "Taux d'écart", "value": pct(100 * t.gap / t.served if t.served else None), "note": "Écart / boissons servies"},
         {"label": "Boissons offertes", "value": number(t.offered), "note": "Expliquent une partie de l'écart"},
         {"label": "Fenêtres en écart", "value": number(t.windows), "note": "Café × heure, écart non nul"},
         {"label": "Perte potentielle estimée", "value": mad(t.loss), "note": f"entre {mad(t.low)} et {mad(t.high)}"},
         {"label": "Anomalies à vérifier", "value": number(0 if a is None else len(a)), "note": f"{number(t.blind)} h sans caméra exclues"}])
st.caption("L'estimation applique le prix moyen du café ce jour-là aux boissons non expliquées, avec une fourchette du premier au troisième quartile des prix : la caméra ne connaît pas le produit exact. "
           "Un écart peut venir d'une erreur de détection, d'une offre non saisie, d'une annulation ou d'un retard de facturation.")
x, y = st.columns(2)
with x:
    ch.show(ch.lines(r, "d", {"served": ("Servies", ch.CARAMEL), "billed": ("Facturées", ch.ESPRESSO)}), "Services et ventes, heures comparables", "cmp", 330, "Boissons par jour")
with y:
    fig = go.Figure()
    for name, mask, color in (("Servies > facturées", r.gap > 0, ch.CARAMEL), ("Facturées > servies", r.gap <= 0, ch.SERIES[1])):
        fig.add_bar(x=r.d[mask], y=r.gap[mask], name=name, marker_color=color, hovertemplate="%{x} : %{y:+.0f} boissons<extra></extra>")
    ch.show(fig, "Écart journalier, positif ou négatif", "ecart", 330, "Boissons")
st.subheader("Historique des anomalies")
if ui.ok(a, "Aucune anomalie sur cette période", "Les écarts restent sous les seuils définis dans configs/application.yaml."):
    c1, c2, c3 = st.columns(3)
    kinds = c1.multiselect("Type", sorted(a.anomaly_type.unique()), format_func=label, placeholder="Tous")
    prio = c2.multiselect("Priorité", ["haute", "moyenne", "basse"], placeholder="Toutes")
    stat = c3.multiselect("Statut", ["confirme", "provisoire"], format_func=label, placeholder="Tous")
    for col, sel in (("anomaly_type", kinds), ("priority", prio), ("gap_status", stat)):
        a = a[a[col].isin(sel)] if sel else a
    d = a.assign(anomaly_type=a.anomaly_type.map(label), gap_status=a.gap_status.map(label), priority=a.priority.str.capitalize())
    N = st.column_config.NumberColumn
    ui.table(d, "anomalies", 460, {"anomaly_id": None, "business_date": "Date", "business_hour": N("Heure", format="%d"), "cafe_id": "Café", "anomaly_type": "Type", "priority": "Priorité",
             "magnitude": N("Ampleur", format="%.0f", help="Boissons inexpliquées, ou taux d'annulation en %"), "served_drinks": "Servies", "billed_drinks": "Facturées", "offered_drinks": "Offertes",
             "estimated_loss": N("Perte estimée (MAD)", format="%.0f"), "gap_status": "Statut", "possible_causes": st.column_config.TextColumn("Causes possibles", width="large")})
    if len(a):
        by = a.groupby(["business_date", "anomaly_type"], as_index=False).size()
        fig = go.Figure()
        palette = ch.color_map(["ecart_negatif", "ecart_positif", "panne_camera_suspectee", "taux_annulation_eleve"])
        for k, g in by.groupby("anomaly_type"):
            fig.add_bar(x=pd.to_datetime(g.business_date), y=g["size"], name=label(k), marker_color=palette[k], hovertemplate="%{x|%d/%m} : %{y}<extra>" + label(k) + "</extra>")
        fig.update_layout(barmode="stack")
        ch.show(fig, "Anomalies par jour et par type", "histo", 300, "Anomalies")
