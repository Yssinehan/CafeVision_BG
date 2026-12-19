"""Metriques, graphiques et controle du modele sauvegarde."""
import json
from pathlib import Path

from pyspark.ml import PipelineModel
from pyspark.ml.evaluation import RegressionEvaluator
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from configs import lake_root
from machine_learning.feature_engineering import TARGET, training_rows

MODELS = Path(lake_root()) / "models"


def metrics(pred: DataFrame, column: str = "prediction") -> dict:
    """MAE, RMSE et R2 ; R2 est None s'il n'est pas defini (moins de deux valeurs distinctes)."""
    pred = pred.select(F.col(TARGET).cast("double").alias("y"), F.col(column).cast("double").alias("p"))
    ev = RegressionEvaluator(labelCol="y", predictionCol="p")
    out = {m: float(ev.evaluate(pred, {ev.metricName: m})) for m in ("mae", "rmse")}
    out["r2"] = float(ev.evaluate(pred, {ev.metricName: "r2"})) if pred.select("y").distinct().limit(2).count() > 1 else None
    return out


def champion() -> dict:
    f = MODELS / "champion.json"
    if not f.exists():
        raise SystemExit("Aucun modele entraine : lancer python -m processing.pipeline train")
    return json.loads(f.read_text(encoding="utf-8"))


def evaluate_champion(spark: SparkSession) -> dict:
    """Recharge le modele depuis le disque et verifie qu'il reproduit les metriques de test enregistrees."""
    info = champion()
    test = training_rows(spark).where((F.col("idx") >= info["test_start_idx"]) & (F.col("idx") <= info["test_end_idx"]))
    got = metrics(PipelineModel.load(info["path"]).transform(test))
    if abs(got["rmse"] - info["metrics"]["rmse"]) > 1e-6:
        raise RuntimeError(f"Le modele recharge ne reproduit pas la RMSE enregistree : {got['rmse']} / {info['metrics']['rmse']}")
    return {"model": info["model_name"], **{k: round(v, 4) if v is not None else None for k, v in got.items()}}


def plots(pred: DataFrame, importance: list[tuple[str, float]], title: str, out: Path) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)
    pdf = pred.groupBy("idx").agg(F.sum(TARGET).alias("y"), F.sum("prediction").alias("p")).orderBy("idx").toPandas()
    pts = pred.select(TARGET, "prediction").toPandas()
    files = []
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(range(len(pdf)), pdf.y, color="#3E2723", lw=1.4, label="Reel")
    ax.plot(range(len(pdf)), pdf.p, color="#B97946", lw=1.4, label="Prevu")
    ax.set(title=f"{title} : demande horaire de la chaine, periode de test", xlabel="Heures d'ouverture successives", ylabel="Boissons servies")
    ax.legend(frameon=False)
    files.append(out / "reel_vs_prevu.png")
    fig.savefig(files[-1], dpi=130, bbox_inches="tight")
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.scatter(pts[TARGET], pts.prediction, s=10, alpha=.4, color="#B97946")
    m = float(max(pts.max()))
    ax.plot([0, m], [0, m], color="#3E2723", lw=1)
    ax.set(title="Prevu selon le reel (cafe x heure)", xlabel="Reel", ylabel="Prevu")
    files.append(out / "dispersion.png")
    fig.savefig(files[-1], dpi=130, bbox_inches="tight")
    if importance:
        top = importance[:12][::-1]
        fig, ax = plt.subplots(figsize=(7, 4.5))
        ax.barh([n for n, _ in top], [v for _, v in top], color="#B97946")
        ax.set(title="Importance des variables", xlabel="Importance (somme = 1)")
        files.append(out / "importance.png")
        fig.savefig(files[-1], dpi=130, bbox_inches="tight")
    plt.close("all")
    return files
