"""Lecture seule de PostgreSQL Analytics (role dashboard_ro). Aucune valeur n'est inventee : une table absente renvoie None."""
import os

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError, ProgrammingError

from configs import pg_params


@st.cache_resource
def engine():
    p = pg_params("dashboard")
    url = URL.create("postgresql+psycopg2", p["user"], p["password"], p["host"], p["port"], p["dbname"])
    return create_engine(url, pool_size=3, max_overflow=2, pool_pre_ping=True, connect_args={"connect_timeout": 5, "options": "-c statement_timeout=20000"})


@st.cache_data(ttl=int(os.environ.get("DASHBOARD_CACHE_SECONDS", "15")), show_spinner=False)
def query(sql: str, params: dict | None = None) -> pd.DataFrame | None:
    """DataFrame, ou None si la table n'existe pas encore."""
    try:
        with engine().connect() as c:
            return pd.read_sql(text(sql), c, params=params)
    except ProgrammingError as e:
        if "does not exist" in str(e) or "permission denied" in str(e):
            return None
        raise


def connected() -> bool:
    try:
        with engine().connect() as c:
            c.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False
