"""Page 3 : ventes par periode, produit, etablissement et heure."""
import streamlit as st

from dashboard.components import charts as ch
from dashboard.components import ui
from dashboard.utils.db import query
from dashboard.utils.format import mad, number

ui.header("Analyse commerciale", "Ventes nettes des remises, annulations et remboursements.")
f = ui.filters()
DAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
grain = st.segmented_control("Regrouper par", ["Jour", "Semaine", "Mois"], default="Jour") or "Jour"
unit = {"Jour": "day", "Semaine": "week", "Mois": "month"}[grain]
s = query(f"""SELECT date_trunc('{unit}', business_date::date)::date AS d, sum(revenue) AS revenue, sum(tickets) AS tickets, sum(billed_drinks) AS drinks, count(DISTINCT business_date) AS days
  FROM gold.gold_daily_sales WHERE {ui.WHERE} GROUP BY 1 ORDER BY 1""", f)
if not ui.ok(s):
    st.stop()
hours = query(f"SELECT business_hour AS h, sum(billed_drinks) AS n FROM gold.gold_hourly_sales WHERE {ui.WHERE} GROUP BY 1 ORDER BY n DESC", f)
ui.kpis([{"label": "Chiffre d'affaires", "value": mad(s.revenue.sum())}, {"label": "Chiffre d'affaires par jour", "value": mad(s.revenue.sum() / s.days.sum())},
         {"label": "Tickets valides", "value": number(s.tickets.sum())}, {"label": "Panier moyen", "value": mad(s.revenue.sum() / s.tickets.sum() if s.tickets.sum() else None, 2)},
         {"label": "Heure de pointe", "value": f"{int(hours.h[0])} h" if not hours.empty else "n. d.", "note": "Boissons facturées"}])
a, b = st.columns(2)
s["basket"] = s.revenue / s.tickets.where(s.tickets > 0)
markers = "lines+markers" if len(s) < 12 else "lines"
with a:
    ch.show(ch.lines(s, "d", {"revenue": ("Chiffre d'affaires", ch.CARAMEL)}, mode=markers), f"Chiffre d'affaires par {grain.lower()}", "ca", 320, "MAD")
with b:
    ch.show(ch.lines(s, "d", {"basket": ("Panier moyen", ch.ESPRESSO)}, mode=markers), f"Panier moyen par {grain.lower()}", "panier", 320, "MAD par ticket")
if unit != "day":
    st.caption("La première et la dernière période peuvent être incomplètes.")
a, b = st.columns(2)
p = query(f"SELECT product_name, category, sum(billed_drinks) AS drinks, sum(revenue) AS revenue FROM gold.gold_product_performance WHERE {ui.WHERE} GROUP BY 1,2", f)
with a:
    measure = st.radio("Mesure", ["Boissons", "Chiffre d'affaires"], horizontal=True, label_visibility="collapsed")
    ch.show(ch.hbar(p, "product_name", "drinks" if measure == "Boissons" else "revenue", "" if measure == "Boissons" else " MAD"), "Produits les plus vendus", "prod", 400)
with b:
    geo = query(f"""SELECT l.city, sum(d.revenue) AS revenue FROM gold.gold_daily_sales d JOIN dw.dim_cafe c USING (cafe_id) JOIN dw.dim_location l USING (location_id)
      WHERE d.{ui.WHERE.replace('cafe_id', 'd.cafe_id')} GROUP BY 1""", f)
    st.html("<div style='height:2.6rem'></div>")
    ch.show(ch.hbar(geo, "city", "revenue", " MAD"), "Chiffre d'affaires par ville", "geo", 400)
h = query(f"""SELECT extract(isodow FROM business_date::date)::int AS j, business_hour AS h, sum(billed_drinks)::float / count(DISTINCT business_date) AS n
  FROM gold.gold_hourly_sales WHERE {ui.WHERE} GROUP BY 1,2""", f)
grid = h.pivot(index="j", columns="h", values="n").sort_index().fillna(0)
grid.index = [DAYS[i - 1] for i in grid.index]
ch.show(ch.heatmap(grid, "boissons"), "Boissons facturées en moyenne, par jour et par heure", "heat", 340)
st.subheader("Performance par établissement")
perf = query(f"""SELECT c.cafe_name, l.city, sum(d.revenue) AS revenue, sum(d.tickets) AS tickets, sum(d.billed_drinks) AS drinks, sum(d.revenue)/nullif(sum(d.tickets),0) AS basket,
  100.0*sum(d.cancelled_tickets)/nullif(sum(d.all_tickets),0) AS cancel FROM gold.gold_daily_sales d JOIN dw.dim_cafe c USING (cafe_id) JOIN dw.dim_location l USING (location_id)
  WHERE d.{ui.WHERE.replace('cafe_id', 'd.cafe_id')} GROUP BY 1,2 ORDER BY 3 DESC""", f)
N = st.column_config.NumberColumn
ui.table(perf, "performance_cafes", config={"cafe_name": "Café", "city": "Ville", "revenue": N("Chiffre d'affaires (MAD)", format="%.0f"), "tickets": "Tickets", "drinks": "Boissons",
         "basket": N("Panier moyen (MAD)", format="%.2f"), "cancel": N("Tickets annulés (%)", format="%.1f")})
