"""Composants d'interface : en-tete, cartes KPI, etats vides, filtres, tableaux avec recherche et export."""
from datetime import timedelta
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard.utils.db import connected, query

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def css() -> None:
    st.html(f"<style>{(ASSETS / 'style.css').read_text(encoding='utf-8')}</style>")


def header(title: str, sub: str) -> None:
    st.title(title)
    st.markdown(f"<p class='cv-sub'>{escape(sub)}</p><span class='cv-sim'>Données simulées : chaîne de cafés fictive</span>", unsafe_allow_html=True)


def kpis(items: list[dict]) -> None:
    """items : {label, value, unit?, delta? (en %), good? ('up' ou 'down'), note?}"""
    cards = []
    for i in items:
        d, cls, txt = i.get("delta"), "", escape(i.get("note") or "")
        if d is not None and pd.notna(d):
            good = i.get("good", "up")
            cls = "" if abs(d) < 0.05 else ("up" if (d > 0) == (good == "up") else "down")
            txt = f"{'▲' if d > 0 else '▼'} {abs(d):.1f} {i.get('delta_unit', '%')} vs période précédente".replace(".", ",")
        unit = f" <small>{escape(i['unit'])}</small>" if i.get("unit") else ""
        cards.append(f"<div class='cv-kpi'><div class='l'>{escape(i['label'])}</div><div class='v'>{escape(str(i['value']))}{unit}</div><div class='d {cls}'>{txt}</div></div>")
    st.html(f"<div class='cv-kpis n{len(cards)}' style='--n:{len(cards)}'>{''.join(cards)}</div>")


def empty(title: str, how: str, command: str | None = None) -> None:
    cmd = f"<br><code>{escape(command)}</code>" if command else ""
    st.html(f"<div class='cv-empty'><b>{escape(title)}</b>{escape(how)}{cmd}</div>")


def ok(df: pd.DataFrame | None, what: str = "Aucune donnée pour cette sélection", how: str = "Élargissez la période ou la liste des cafés.", command: str | None = None) -> bool:
    """Vrai si le tableau est exploitable ; sinon affiche un etat explicatif."""
    if df is None:
        empty("Résultat pas encore calculé", "La table n'existe pas encore dans PostgreSQL. Lancez le pipeline batch.", command or ".\\scripts\\run_batch.ps1")
        return False
    if df.empty:
        empty(what, how, command)
        return False
    return True


def require_database() -> None:
    if not connected():
        empty("Base analytique injoignable", "PostgreSQL ne répond pas. Démarrez les services puis rechargez la page.", ".\\scripts\\start_demo.ps1")
        st.stop()


PLAIN = {"Année", "Mois", "Jour", "Semaine", "Heure", "hour", "year"}  # nombres sans separateur de milliers


def table(df: pd.DataFrame, name: str, height: int = 380, config: dict | None = None, search: bool = True) -> None:
    """Tableau avec recherche plein texte et export CSV de la selection affichee."""
    a, b = st.columns([4, 1], vertical_alignment="bottom")
    if search:
        q = a.text_input("Rechercher dans le tableau", key=f"q_{name}", placeholder="Café, date, type…")
        if q:
            df = df[df.astype(str).apply(lambda c: c.str.contains(q, case=False, regex=False)).any(axis=1)]
    b.download_button("Exporter en CSV", df.to_csv(index=False).encode("utf-8-sig"), f"{name}.csv", "text/csv", key=f"dl_{name}", width="stretch")
    auto = {c: st.column_config.NumberColumn(config.get(c) if config and isinstance(config.get(c), str) else None, format="localized")
            for c in df.select_dtypes("number").columns if c not in PLAIN and not isinstance((config or {}).get(c), dict)}
    config = {**(config or {}), **auto}
    st.dataframe(df, width="stretch", height=min(height, 38 + 35 * max(1, len(df))), hide_index=True, column_config=config or {})


# --- Filtres globaux -----------------------------------------------------------------
def cafes() -> pd.DataFrame | None:
    return query("SELECT c.cafe_id, c.cafe_name, l.city FROM dw.dim_cafe c JOIN dw.dim_location l USING (location_id) ORDER BY 1")


def sidebar_filters() -> None:
    bounds, names = query("SELECT min(business_date) AS a, max(business_date) AS b FROM gold.gold_transaction_reconciliation"), cafes()
    if bounds is None or names is None or bounds.empty or bounds.a[0] is None:
        return
    lo, hi = pd.to_datetime(bounds.a[0]).date(), pd.to_datetime(bounds.b[0]).date()
    with st.sidebar:
        st.subheader("Filtres")
        presets = {"7 derniers jours": 7, "14 derniers jours": 14, "28 derniers jours": 28, "Toute la période": (hi - lo).days + 1, "Dates au choix": None}
        choice = st.selectbox("Période", list(presets), index=1, key="f_preset")
        if presets[choice] is None:
            r = st.date_input("Du / au", (lo, hi), min_value=lo, max_value=hi, format="DD/MM/YYYY", key="f_dates")
            start, end = r if isinstance(r, tuple) and len(r) == 2 else (lo, hi)
        else:
            start, end = max(lo, hi - timedelta(days=presets[choice] - 1)), hi
        labels = dict(zip(names.cafe_id, names.cafe_name))
        picked = st.multiselect("Cafés", list(labels), format_func=labels.get, placeholder="Tous les cafés", key="f_cafes")
    st.session_state["filters"] = {"a": str(start), "b": str(end), "cafes": picked or list(labels)}


def filters() -> dict:
    f = st.session_state.get("filters")
    if not f:
        empty("Résultat pas encore calculé", "Aucune donnée analytique n'est publiée. Lancez le pipeline batch.", ".\\scripts\\run_batch.ps1")
        st.stop()
    return f


WHERE = "business_date BETWEEN :a AND :b AND cafe_id = ANY(:cafes)"


def previous(f: dict) -> dict:
    """Periode precedente de meme duree, pour les variations."""
    a, b = pd.Timestamp(f["a"]), pd.Timestamp(f["b"])
    n = (b - a).days + 1
    return {**f, "a": str((a - timedelta(days=n)).date()), "b": str((a - timedelta(days=1)).date())}
