"""Page 1 : indicateurs cles, evolution des ventes, classement et alertes."""
import pandas as pd
import streamlit as st

from dashboard.components import charts as ch
from dashboard.components import ui
from dashboard.utils.db import query
from dashboard.utils.format import label, mad, number, pct

ui.header("Vue d'ensemble", "Activité de la chaîne, écart entre boissons servies et facturées, et points à vérifier en priorité.")
f = ui.filters()
SQL = f"""SELECT sum(revenue) AS revenue, sum(tickets) AS tickets, sum(served_drinks) AS served, sum(billed_drinks) AS billed,
 sum(gap) FILTER (WHERE is_comparable) AS gap, sum(served_drinks) FILTER (WHERE is_comparable) AS served_ok, count(DISTINCT business_date) AS days
 FROM gold.gold_transaction_reconciliation WHERE {ui.WHERE}"""
now, before = query(SQL, f), query(SQL, ui.previous(f))
if not ui.ok(now) or not now.days[0]:
    st.stop()
n, p = now.iloc[0], before.iloc[0]
full = p.days == n.days  # variation affichee seulement si la periode precedente est complete


def var(col):
    return 100 * (n[col] / p[col] - 1) if full and p[col] else None


def rate(r):
    return 100 * r.gap / r.served_ok if r.served_ok else None


pred = query("""SELECT sum(predicted_drinks) AS s, min(business_date) AS d, min(target_hour) AS h FROM gold.gold_predictions
 WHERE prediction_type='prochaine_heure' AND is_champion AND cafe_id = ANY(:cafes) AND training_id=(SELECT max(training_id) FROM gold.gold_predictions)
 AND (business_date, target_hour) = (SELECT business_date, target_hour FROM gold.gold_predictions WHERE prediction_type='prochaine_heure' ORDER BY 1 DESC, 2 DESC LIMIT 1)""", f)
has_pred = pred is not None and not pred.empty and pd.notna(pred.s[0])
r0, r1 = rate(n), rate(p) if full else None
ui.kpis([
    {"label": "Chiffre d'affaires", "value": mad(n.revenue), "delta": var("revenue")},
    {"label": "Panier moyen", "value": mad(n.revenue / n.tickets if n.tickets else None, 2), "note": f"{number(n.tickets)} tickets valides"},
    {"label": "Boissons servies", "value": number(n.served), "delta": var("served")},
    {"label": "Boissons facturées", "value": number(n.billed), "delta": var("billed")},
    {"label": "Taux d'écart", "value": pct(r0), "delta": r0 - r1 if r0 is not None and r1 is not None else None, "delta_unit": "pt", "good": "down", "note": "Écart / boissons servies"},
    {"label": "Prévision, prochaine heure d'ouverture", "value": number(pred.s[0]) if has_pred else "n. d.", "unit": "boissons" if has_pred else "",
     "note": f"{pd.to_datetime(pred.d[0]):%d/%m} à {int(pred.h[0])} h" if has_pred else "Modèle pas encore exécuté"}])

names = ui.cafes()
label_of, colors = dict(zip(names.cafe_id, names.cafe_name)), ch.color_map(list(names.cafe_id))
daily = query(f"SELECT business_date AS d, cafe_id, sum(revenue) AS revenue, sum(served_drinks) AS served, sum(billed_drinks) AS billed FROM gold.gold_transaction_reconciliation WHERE {ui.WHERE} GROUP BY 1,2 ORDER BY 1", f)
a, b = st.columns([3, 2])
with a:
    if daily.cafe_id.nunique() <= 5:
        fig = ch.lines_by(daily, "d", "revenue", "cafe_id", colors, label_of)
    else:
        fig = ch.lines(daily.groupby("d", as_index=False).revenue.sum(), "d", {"revenue": ("Chaîne", ch.CARAMEL)})
    ch.show(fig, "Chiffre d'affaires journalier", "ca", 350, "MAD")
with b:
    rank = daily.groupby("cafe_id", as_index=False).revenue.sum()
    rank["name"] = rank.cafe_id.map(label_of)
    ch.show(ch.hbar(rank, "name", "revenue", " MAD"), "Classement des établissements", "rang", 350)
tot = daily.groupby("d", as_index=False)[["served", "billed"]].sum()
a, b = st.columns([3, 2])
with a:
    ch.show(ch.lines(tot, "d", {"served": ("Servies (caméra)", ch.CARAMEL), "billed": ("Facturées (caisse)", ch.ESPRESSO)}), "Boissons servies et facturées", "sv", 330, "Boissons par jour")
with b:
    st.subheader("Alertes principales")
    al = query(f"""SELECT business_date, business_hour, cafe_id, anomaly_type, magnitude, gap_status FROM gold.gold_anomalies WHERE {ui.WHERE} AND priority='haute'
      ORDER BY business_date DESC, business_hour DESC LIMIT 4""", f)
    if ui.ok(al, "Aucune alerte de priorité haute", "Aucun écart important sur la période choisie."):
        for r in al.itertuples():
            hour = "" if pd.isna(r.business_hour) else f", {int(r.business_hour)} h"
            st.html(f"<div class='cv-status'><div><b>{label(r.anomaly_type)}</b><br><small>{label_of.get(r.cafe_id, r.cafe_id)}, {pd.to_datetime(r.business_date):%d/%m}{hour}</small></div>"
                    f"<div class='ko'>{abs(r.magnitude):.0f} boissons<br><small>{label(r.gap_status)}</small></div></div>")
        st.caption("Un écart est un point à vérifier, pas une preuve de fraude.")
