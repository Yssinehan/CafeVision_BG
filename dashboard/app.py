"""CafeVision Analytics : point d'entree et navigation.

    streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from dashboard.components import ui  # noqa: E402

st.set_page_config(page_title="CaféVision Analytics", page_icon=":material/local_cafe:", layout="wide")
ui.css()


def page(file: str, title: str, icon: str, default: bool = False):
    return st.Page(f"pages/{file}.py", title=title, icon=f":material/{icon}:", default=default)


nav = st.navigation({
    "Pilotage": [page("vue_ensemble", "Vue d'ensemble", "dashboard", True), page("temps_reel", "Suivi en temps réel", "bolt")],
    "Analyse": [page("analyse_commerciale", "Analyse commerciale", "storefront"), page("reconciliation", "Réconciliation", "balance"),
                page("previsions", "Prévisions IA", "trending_up"), page("olap", "Exploration OLAP", "deployed_code")],
    "Plateforme": [page("qualite", "Qualité des données", "fact_check"), page("administration", "Administration", "settings")]})
st.logo(str(ui.ASSETS / "logo.svg"), size="large")
ui.require_database()
ui.sidebar_filters()
nav.run()
