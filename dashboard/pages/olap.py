"""Page 7 : exploration du cube Spark SQL (slice, dice, drill-down, roll-up, pivot)."""
import streamlit as st

from dashboard.components import charts as ch
from dashboard.components import ui
from dashboard.utils.db import query

ui.header("Exploration OLAP", "Navigation dans le cube calculé par Spark SQL (GROUPING SETS, 54 regroupements) sur toute la période. Les filtres latéraux ne s'appliquent pas ici.")
TIME = {"total": ("Toute la période", []), "annee": ("Année", ["year"]), "mois": ("Mois", ["year", "month"]), "semaine": ("Semaine ISO", ["iso_year", "iso_week"]), "jour": ("Jour", ["full_date"]), "heure": ("Heure de la journée", ["hour"])}
GEO = {"total": ("Toute la chaîne", []), "ville": ("Ville", ["city"]), "cafe": ("Café", ["cafe_name"])}
PROD = {"total": ("Tous les produits", []), "categorie": ("Catégorie", ["category"]), "produit": ("Produit", ["product_name"])}
MEASURES = {"revenue": "Chiffre d'affaires (MAD)", "billed_drinks": "Boissons facturées", "tickets": "Tickets"}
NAMES = {"year": "Année", "month": "Mois", "iso_year": "Année ISO", "iso_week": "Semaine", "full_date": "Jour", "hour": "Heure", "city": "Ville", "cafe_name": "Café", "category": "Catégorie", "product_name": "Produit"}
if not ui.ok(query("SELECT 1 AS x FROM cube.cube_sales LIMIT 1")):
    st.stop()
for k, v in {"o_t": "mois", "o_g": "ville", "o_p": "total"}.items():
    st.session_state.setdefault(k, v)


def step(key: str, levels: list[str], delta: int) -> None:
    i = levels.index(st.session_state[key]) + delta
    st.session_state[key] = levels[min(max(i, 0), len(levels) - 1)]


cols = st.columns(4)
for c, key, dim, name in ((cols[0], "o_t", TIME, "Temps"), (cols[1], "o_g", GEO, "Géographie"), (cols[2], "o_p", PROD, "Produit")):
    lv = list(dim)
    c.selectbox(name, lv, format_func=lambda x, d=dim: d[x][0], key=key)
    u, d = c.columns(2)
    u.button("Roll-up", key=key + "u", on_click=step, args=(key, lv, -1), disabled=st.session_state[key] == lv[0], width="stretch", help="Niveau moins détaillé")
    d.button("Drill-down", key=key + "d", on_click=step, args=(key, lv, 1), disabled=st.session_state[key] == lv[-1], width="stretch", help="Niveau plus détaillé")
m = cols[3].selectbox("Mesure", list(MEASURES), format_func=MEASURES.get)
t, g, p = (st.session_state[k] for k in ("o_t", "o_g", "o_p"))
dims = TIME[t][1] + GEO[g][1] + PROD[p][1]
df = query(f"SELECT {', '.join([*dims, *MEASURES])} FROM cube.cube_sales WHERE time_level=:t AND geo_level=:g AND product_level=:p{' ORDER BY ' + ', '.join(dims) if dims else ''}", {"t": t, "g": g, "p": p})
with st.expander("Slice et dice : restreindre les membres", expanded=False):
    for c in dims:
        chosen = st.multiselect(NAMES[c], sorted(df[c].dropna().unique()), key=f"s_{c}", placeholder="Tous")
        if chosen:
            df = df[df[c].isin(chosen)]
if not ui.ok(df, "Aucune cellule pour ce croisement", "Retirez une restriction."):
    st.stop()
view = df.rename(columns={**NAMES, **MEASURES})
tab1, tab2, tab3 = st.tabs(["Tableau", "Tableau croisé (pivot)", "Graphique"])
with tab1:
    ui.table(view, "cube", 460)
    if m == "tickets" and PROD[p][1]:
        st.caption("Un ticket peut contenir plusieurs produits : les tickets par produit ne s'additionnent pas.")
with tab2:
    if len(dims) < 2:
        ui.empty("Il faut au moins deux axes", "Choisissez un niveau détaillé sur deux dimensions.")
    else:
        a, b = st.columns(2)
        col = b.selectbox("En colonnes", dims, index=len(dims) - 1, format_func=NAMES.get)
        rows = [d for d in dims if d != col]
        a.text_input("En lignes", " × ".join(NAMES[r] for r in rows), disabled=True)
        agg = df.pivot_table(index=rows, columns=col, values=m, aggfunc="sum")
        agg.columns = [str(c) for c in agg.columns]
        st.dataframe(agg.rename_axis([NAMES[r] for r in rows]), width="stretch", height=430)
with tab3:
    if not dims:
        ui.kpis([{"label": MEASURES[m], "value": f"{df[m].iloc[0]:,.0f}".replace(",", " ")}])
    else:
        v = df.assign(axe=df[dims].astype(str).agg(" · ".join, axis=1))
        if len(dims) == 1 and t != "total" or (g == p == "total"):
            ch.show(ch.lines(v, "axe", {m: (MEASURES[m], ch.CARAMEL)}, mode="lines+markers" if len(v) < 15 else "lines"), MEASURES[m], "o1", 420)
        else:
            top = v.nlargest(20, m)
            ch.show(ch.hbar(top, "axe", m), f"{MEASURES[m]} : {len(top)} premières cellules sur {len(v)}", "o2", max(300, 30 * len(top) + 80))
