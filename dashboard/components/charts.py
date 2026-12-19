"""Graphiques Plotly homogenes. Palette validee pour le daltonisme (ordre fixe, une couleur par cafe)."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ESPRESSO, CARAMEL, OK, KO, MUTED, GRID = "#3E2723", "#B97946", "#198754", "#DC3545", "#6B5E57", "#EFE8E1"
SERIES = ["#B97946", "#1F5FBF", "#E0699A", "#12805C", "#8B6FD6"]
OTHER = "#9B8F88"
# Dates au format francais (Plotly affiche l'anglais par defaut)
DATE_TICKS = [{"dtickrange": [None, 86399999], "value": "%H:%M\n%d/%m"}, {"dtickrange": [86400000, None], "value": "%d/%m"}]
SEQ = [[0, "#FBF6F1"], [0.25, "#EBD3BC"], [0.5, "#D3A075"], [0.75, "#B97946"], [1, "#5B3A22"]]


def color_map(entities: list[str]) -> dict:
    """La couleur suit l'entite, pas son rang dans la selection ; au-dela de cinq, gris neutre."""
    return {e: SERIES[i] if i < len(SERIES) else OTHER for i, e in enumerate(sorted(entities))}


def show(fig: go.Figure, title: str, key: str, height: int = 330, ytitle: str = "", xtitle: str = "") -> None:
    many = sum(1 for t in fig.data if t.showlegend is not False and t.name) > 1
    fig.update_layout(title={"text": title, "font": {"size": 15, "color": ESPRESSO, "family": "Georgia, serif"}, "x": 0.01, "y": 0.97}, height=height, showlegend=many,
                      legend={"orientation": "h", "y": 1.0, "yanchor": "bottom", "x": 0, "title": None}, margin={"l": 10, "r": 14, "t": 74 if many else 48, "b": 10},
                      paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF", font={"color": "#242424", "size": 12}, hoverlabel={"bgcolor": "#FFFFFF", "font_color": "#242424"},
                      separators=", ", bargap=0.28, barcornerradius=4)
    fig.update_xaxes(showgrid=False, linecolor="#D9CEC5", title=xtitle, automargin=True, tickformatstops=DATE_TICKS, hoverformat=None)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor="#D9CEC5", title=ytitle, automargin=True, exponentformat="none", separatethousands=True)
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def lines(df: pd.DataFrame, x: str, series: dict[str, tuple[str, str]], dash: dict | None = None, mode: str = "lines") -> go.Figure:
    """series : colonne -> (nom, couleur)"""
    fig = go.Figure()
    for col, (name, color) in series.items():
        fig.add_scatter(x=df[x], y=df[col], name=name, mode=mode, line={"color": color, "width": 2, "dash": (dash or {}).get(col, "solid")}, marker={"size": 8},
                        hovertemplate="%{y:,.1f}<extra>" + name + "</extra>")
    fig.update_layout(hovermode="x unified", xaxis_unifiedhovertitle_text="%{x|%d/%m/%Y %H:%M}" if _intraday(df[x]) else "%{x|%d/%m/%Y}" if _dates(df[x]) else "%{x}")
    return fig


def _dates(s: pd.Series) -> bool:
    return pd.api.types.is_datetime64_any_dtype(s) or (len(s) > 0 and hasattr(s.iloc[0], "year"))


def _intraday(s: pd.Series) -> bool:
    return pd.api.types.is_datetime64_any_dtype(s) and bool((s.dt.hour > 0).any())


def lines_by(df: pd.DataFrame, x: str, y: str, by: str, colors: dict, names: dict | None = None) -> go.Figure:
    fig = go.Figure()
    for e, g in df.groupby(by):
        n = (names or {}).get(e, e)
        fig.add_scatter(x=g[x], y=g[y], name=n, mode="lines", line={"color": colors.get(e, OTHER), "width": 2}, hovertemplate="%{y:,.0f}<extra>" + str(n) + "</extra>")
    fig.update_layout(hovermode="x unified", xaxis_unifiedhovertitle_text="%{x|%d/%m/%Y}" if _dates(df[x]) else "%{x} h")
    return fig


def hbar(df: pd.DataFrame, label: str, value: str, unit: str = "", colors=CARAMEL) -> go.Figure:
    d = df.sort_values(value)
    c = [colors.get(i, OTHER) for i in d.index] if isinstance(colors, dict) else colors
    fig = go.Figure(go.Bar(x=d[value], y=d[label], orientation="h", marker_color=c, text=d[value], texttemplate="%{text:,.0f}" + unit, textposition="outside", cliponaxis=False,
                           hovertemplate="%{y} : %{x:,.1f}" + unit + "<extra></extra>", showlegend=False))
    fig.update_xaxes(showticklabels=False, range=[0, float(d[value].max() or 1) * (1.2 + 0.05 * len(unit))])
    return fig


def heatmap(df: pd.DataFrame, unit: str) -> go.Figure:
    """df : index = jours, colonnes = heures"""
    return go.Figure(go.Heatmap(z=df.values, x=[f"{h} h" for h in df.columns], y=list(df.index), colorscale=SEQ, xgap=2, ygap=2, colorbar={"title": unit, "thickness": 12, "outlinewidth": 0},
                                hovertemplate="%{y}, %{x} : %{z:,.1f} " + unit + "<extra></extra>")).update_yaxes(autorange="reversed", showgrid=False)
