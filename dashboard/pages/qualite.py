"""Page 6 : resultats Great Expectations, rejets, doublons et evolution."""
import pandas as pd
import streamlit as st

from dashboard.components import charts as ch
from dashboard.components import ui
from dashboard.utils.db import query
from dashboard.utils.format import label, number, pct

ui.header("Qualité des données", "Contrôles Great Expectations exécutés avant l'entrée dans la couche Silver. Les lignes non conformes partent en quarantaine avec leur motif.")
q = query("SELECT * FROM monitoring.quality_summary ORDER BY measured_at")
if not ui.ok(q, "Aucun contrôle enregistré", "Lancez le pipeline batch."):
    st.stop()
src = st.segmented_control("Chemin", ["Tous", "Batch", "Streaming"], default="Tous") or "Tous"
if src != "Tous":
    q = q[q.source_type == {"Batch": "batch", "Streaming": "stream"}[src]]
if not ui.ok(q, "Aucun contrôle pour ce chemin", "Choisissez l'autre chemin ou lancez le traitement correspondant."):
    st.stop()
tot = q[["total_rows", "accepted", "rejected", "duplicates", "checks_passed", "checks_failed"]].sum()
miss = (q.missing_pct * q.total_rows).sum() / max(tot.total_rows, 1)
ui.kpis([{"label": "Taux de conformité", "value": pct(100 * tot.accepted / max(tot.total_rows, 1), 2)}, {"label": "Lignes contrôlées", "value": number(tot.total_rows)},
         {"label": "Lignes acceptées", "value": number(tot.accepted)}, {"label": "Lignes rejetées", "value": number(tot.rejected), "note": "Conservées en quarantaine"},
         {"label": "Doublons écartés", "value": number(tot.duplicates)}, {"label": "Valeurs manquantes", "value": pct(miss, 3), "note": "Sur les champs obligatoires"}])
st.caption("Un contrôle « en échec » signale que la règle a trouvé au moins une ligne incorrecte dans la donnée brute : c'est son rôle. Ces lignes n'entrent pas dans Silver.")
a, b = st.columns(2)
with a:
    e = q.groupby("entity", as_index=False)[["total_rows", "accepted", "rejected", "duplicates"]].sum()
    e["taux"] = 100 * e.accepted / e.total_rows
    e["entity"] = e.entity.map(label)
    st.subheader("Par source")
    st.dataframe(e, hide_index=True, width="stretch", column_config={"entity": "Source", "total_rows": "Reçues", "accepted": "Acceptées", "rejected": "Rejetées", "duplicates": "Doublons",
                 "taux": st.column_config.NumberColumn("Conformité (%)", format="%.2f")})
    rej = query("""SELECT r.rule, sum(r.unexpected) AS n FROM monitoring.quality_results r WHERE r.phase='entree_silver' AND r.severity='critical' AND r.unexpected>0 GROUP BY 1""")
    if ui.ok(rej, "Aucun rejet", "Toutes les lignes sont conformes."):
        ch.show(ch.hbar(rej, "rule", "n"), "Lignes en échec par règle critique", "rules", 360)
with b:
    ev = q.assign(t=pd.to_datetime(q.measured_at, utc=True).dt.tz_convert("Africa/Casablanca").dt.tz_localize(None).dt.floor("min")).groupby("t", as_index=False)[["accepted", "total_rows", "rejected"]].sum()
    ev["taux"] = 100 * ev.accepted / ev.total_rows
    if len(ev) < 2:
        st.subheader("Évolution")
        ui.empty("Une seule exécution enregistrée", "La courbe d'évolution apparaît à partir de deux traitements.")
    else:
        ch.show(ch.lines(ev, "t", {"taux": ("Conformité", ch.CARAMEL)}, mode="lines+markers"), "Évolution du taux de conformité", "ev", 300, "% de lignes acceptées")
        ch.show(ch.lines(ev, "t", {"rejected": ("Rejetées", ch.KO)}, mode="lines+markers"), "Lignes rejetées par exécution", "evr", 260, "Lignes")
st.subheader("Détail des contrôles du dernier lot")
ent = st.selectbox("Source", sorted(q.entity.unique()), format_func=label)
last = q[q.entity == ent].iloc[-1].batch_id
d = query("SELECT phase, rule, expectation, severity, success, evaluated, unexpected, unexpected_pct FROM monitoring.quality_results WHERE batch_id=:b AND entity=:e ORDER BY phase, success, rule", {"b": last, "e": ent})
d["success"] = d.success.map({True: "Réussi", False: "En échec"})
d["phase"] = d.phase.map({"entree_silver": "Entrée Silver", "sortie_silver": "Sortie Silver"}).fillna(d.phase)
ui.table(d, "controles_qualite", 460, {"phase": "Phase", "rule": "Règle", "expectation": "Expectation", "severity": "Sévérité", "success": "Résultat", "evaluated": "Lignes", "unexpected": "En échec",
         "unexpected_pct": st.column_config.NumberColumn("Taux (%)", format="%.3f")})
