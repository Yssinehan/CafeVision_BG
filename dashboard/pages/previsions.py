"""Page 5 : prevision de la demande, comparaison des modeles et importance des variables."""
import pandas as pd
import streamlit as st

from dashboard.components import charts as ch
from dashboard.components import ui
from dashboard.utils.db import query
from dashboard.utils.format import label, number

ui.header("Prévisions IA", "Nombre de boissons attendues pendant la prochaine heure d'ouverture, par café. Modèles Spark MLlib.")
f = ui.filters()
runs = query("SELECT * FROM monitoring.ml_runs WHERE training_id=(SELECT max(training_id) FROM monitoring.ml_runs) ORDER BY rmse")
if not ui.ok(runs, "Aucun modèle entraîné", "Lancez l'entraînement pour obtenir des prévisions.", ".\\scripts\\train_model.ps1"):
    st.stop()
best = runs[runs.is_champion].iloc[0]
ref = runs[runs.algorithm == "reference"].rmse.min()
gain = 100 * (1 - best.rmse / ref)
ui.kpis([{"label": "Modèle retenu", "value": label(best.model_name), "note": "Choisi sur la validation"},
         {"label": "MAE (test)", "value": number(best.mae, 2), "unit": "boissons/h"}, {"label": "RMSE (test)", "value": number(best.rmse, 2), "unit": "boissons/h"},
         {"label": "R² (test)", "value": number(best.r2, 3)},
         {"label": "Face à la meilleure référence", "value": f"{'−' if gain >= 0 else '+'}{number(abs(gain), 1)} %", "note": "Écart de RMSE" + ("" if gain >= 0 else " : la référence fait mieux")},
         {"label": "Dernier entraînement", "value": f"{pd.to_datetime(best.trained_at, utc=True).tz_convert('Africa/Casablanca'):%d/%m/%Y}", "note": f"Test du {pd.to_datetime(best.test_start):%d/%m} au {pd.to_datetime(best.test_end):%d/%m}"}])
names = ui.cafes()
label_of, colors = dict(zip(names.cafe_id, names.cafe_name)), ch.color_map(list(names.cafe_id))
nxt = query("""SELECT cafe_id, business_date, target_hour, predicted_drinks FROM gold.gold_predictions WHERE prediction_type='prochaine_heure' AND model_name=:m AND training_id=:t AND cafe_id=ANY(:cafes)
  AND (cafe_id, business_date || lpad(target_hour::text,2,'0')) IN (SELECT cafe_id, max(business_date || lpad(target_hour::text,2,'0')) FROM gold.gold_predictions WHERE prediction_type='prochaine_heure' GROUP BY 1)
  ORDER BY cafe_id""", {**f, "m": best.model_name, "t": best.training_id})
a, b = st.columns([2, 3])
with a:
    if ui.ok(nxt, "Pas de prévision pour ces cafés", "Relancez l'étape de prédiction."):
        nxt["name"] = nxt.cafe_id.map(label_of) + nxt.apply(lambda r: f" ({pd.to_datetime(r.business_date):%d/%m}, {r.target_hour} h)", axis=1)
        fig = ch.hbar(nxt, "name", "predicted_drinks")
        fig.update_traces(texttemplate="%{text:.1f}")
        ch.show(fig, "Prévision de la prochaine heure d'ouverture", "next", 360)
with b:
    sel = st.session_state.get("pv_model", best.model_name)
    test = query("""SELECT business_date, target_hour, sum(actual_drinks) AS actual, sum(predicted_drinks) AS predicted FROM gold.gold_predictions
      WHERE prediction_type='test' AND model_name=:m AND cafe_id=ANY(:cafes) GROUP BY 1,2 ORDER BY 1,2""", {**f, "m": sel})
    if ui.ok(test):
        test["t"] = pd.to_datetime(test.business_date) + pd.to_timedelta(test.target_hour, unit="h")
        # Une heure vide entre deux journees coupe la courbe pendant la fermeture
        gaps = test.groupby("business_date", as_index=False).t.max().assign(t=lambda d: d.t + pd.Timedelta(minutes=30), actual=None, predicted=None)
        test = pd.concat([test, gaps[["t", "actual", "predicted"]]]).sort_values("t")
        test[["actual", "predicted"]] = test[["actual", "predicted"]].astype(float)
        ch.show(ch.lines(test, "t", {"actual": ("Réel", ch.ESPRESSO), "predicted": ("Prévu", ch.CARAMEL)}), f"Demande réelle et prévue sur la période de test : {label(sel)}", "test", 360, "Boissons par heure")
    st.selectbox("Modèle affiché", list(runs.model_name), index=list(runs.model_name).index(best.model_name), format_func=label, key="pv_model")
st.subheader("Comparaison des modèles")
N = st.column_config.NumberColumn
st.dataframe(runs.assign(model_name=runs.model_name.map(label), retenu=runs.is_champion.map({True: "Retenu", False: ""}))[["model_name", "retenu", "mae", "rmse", "r2", "val_rmse", "train_duration_s", "hyperparameters"]],
             hide_index=True, width="stretch", column_config={"model_name": "Modèle", "retenu": "Choix", "mae": N("MAE", format="%.3f"), "rmse": N("RMSE", format="%.3f"), "r2": N("R²", format="%.3f"),
             "val_rmse": N("RMSE validation", format="%.3f"), "train_duration_s": N("Durée (s)", format="%.0f"), "hyperparameters": "Hyperparamètres"})
a, b = st.columns(2)
with a:
    imp = query("SELECT feature, 100*importance AS importance FROM monitoring.feature_importance WHERE training_id=:t AND model_name=:m ORDER BY 2 DESC LIMIT 12", {"t": best.training_id, "m": best.model_name})
    if ui.ok(imp, "Importance non disponible", "Le modèle retenu ne fournit pas d'importance de variables."):
        fig = ch.hbar(imp, "feature", "importance")
        fig.update_traces(texttemplate="%{text:.1f} %")
        ch.show(fig, f"Importance des variables : {label(best.model_name)}", "imp", 420)
with b:
    err = query("""SELECT cafe_id, target_hour AS h, avg(abs(predicted_drinks-actual_drinks)) AS mae FROM gold.gold_predictions WHERE prediction_type='test' AND model_name=:m AND cafe_id=ANY(:cafes) GROUP BY 1,2 ORDER BY 2""",
                {**f, "m": best.model_name})
    if ui.ok(err):
        if err.cafe_id.nunique() > 5:
            err = err.groupby("h", as_index=False).mae.mean().assign(cafe_id="Moyenne")
        ch.show(ch.lines_by(err, "h", "mae", "cafe_id", colors | {"Moyenne": ch.CARAMEL}, label_of), "Erreur absolue moyenne selon l'heure", "err", 420, "Boissons par heure", "Heure locale")
