"""Entrainement Spark MLlib : Random Forest, GBT et deux references simples.

Protocole : selection des hyperparametres sur la validation, reentrainement sur train + validation, mesure unique sur le test.
"""
import json
import time
from datetime import datetime, timezone

from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.feature import OneHotEncoder, StringIndexer, VectorAssembler
from pyspark.ml.regression import GBTRegressor, RandomForestRegressor
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from configs import settings
from configs.logging_config import get_logger
from machine_learning.evaluate_model import MODELS, metrics, plots
from machine_learning.feature_engineering import NUMERIC, TARGET, chronological_split, training_rows
from machine_learning.mlflow_tracking import log_run

log = get_logger("train")
CFG = settings()["ml"]
BASELINES = {"moyenne_historique": "hist_avg_cafe_hour", "semaine_precedente": "served_lag_168"}


def pipeline(regressor) -> Pipeline:
    return Pipeline(stages=[
        StringIndexer(inputCol="cafe_id", outputCol="cafe_index", handleInvalid="keep", stringOrderType="alphabetAsc"),
        OneHotEncoder(inputCols=["cafe_index"], outputCols=["cafe_vector"], handleInvalid="keep"),
        VectorAssembler(inputCols=[*NUMERIC, "cafe_vector"], outputCol="features"), regressor])


def regressor(algorithm: str, params: dict):
    cls = {"RandomForestRegressor": RandomForestRegressor, "GBTRegressor": GBTRegressor}[algorithm]
    return cls(featuresCol="features", labelCol=TARGET, seed=CFG["seed"], **params)


def importance(model: PipelineModel, sample) -> list[tuple[str, float]]:
    """Importances ramenees au nom des variables ; les colonnes one-hot du cafe sont sommees."""
    values = model.stages[-1].featureImportances.toArray()
    named = dict(zip(NUMERIC, (float(v) for v in values)))
    named["cafe_id"] = float(values[len(NUMERIC):].sum())
    return sorted(named.items(), key=lambda x: -x[1])


def train(spark: SparkSession) -> dict:
    training_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}"
    df = training_rows(spark).persist()
    tr, va, te, _ = chronological_split(df, CFG["split"]["train"], CFG["split"]["validation"])
    fit_all = tr.unionByName(va).persist()
    n = {"train": tr.count(), "validation": va.count(), "test": te.count()}

    def period(d):
        return d.agg(F.min("business_date"), F.max("business_date")).first()

    (a0, _), (_, a1), (t0, t1) = period(tr), period(va), period(te)
    test_idx = te.agg(F.min("idx"), F.max("idx")).first()
    try:
        from processing.bronze.ingest import manifest
        version = manifest()["dataset_version"]
    except SystemExit:
        version = "inconnu"
    log.info("Lignes : %s ; test du %s au %s", n, t0, t1)
    common = {"dataset_version": version, "n_rows": sum(n.values()), "n_train": n["train"], "n_validation": n["validation"], "n_test": n["test"],
              "train_period": f"{a0}..{a1}", "test_period": f"{t0}..{t1}", "features": ",".join([*NUMERIC, "cafe_id"]), "seed": CFG["seed"],
              "spark_version": spark.version}

    results = []
    for name, column in BASELINES.items():
        results.append({"name": name, "algorithm": "reference", "params": {"colonne": column}, "duration": 0.0, "model": None,
                        "val": metrics(va, column), "test": metrics(te, column)})
    for name, algorithm, grid in (("random_forest", "RandomForestRegressor", CFG["random_forest"]), ("gbt", "GBTRegressor", [CFG["gbt"]])):
        start, best = time.time(), None
        for params in grid:
            val = metrics(pipeline(regressor(algorithm, params)).fit(tr).transform(va))
            log.info("%s %s : validation %s", name, params, val)
            if best is None or val["rmse"] < best[1]["rmse"]:
                best = (params, val)
        model = pipeline(regressor(algorithm, best[0])).fit(fit_all)
        results.append({"name": name, "algorithm": algorithm, "params": best[0], "duration": time.time() - start, "model": model,
                        "val": best[1], "test": metrics(model.transform(te))})

    # Le modele retenu est choisi sur la validation : le test ne sert qu'a mesurer
    learned = [r for r in results if r["model"] is not None]
    winner = min(learned, key=lambda r: r["val"]["rmse"])
    rows, imp_rows = [], []
    for r in results:
        files, folder = [], MODELS / training_id / r["name"]
        if r["model"] is not None:
            r["model"].write().overwrite().save(str(folder / "spark_model"))
            imp = importance(r["model"], te)
            imp_rows += [{"training_id": training_id, "model_name": r["name"], "feature": f, "importance": v} for f, v in imp]
            files = plots(r["model"].transform(te), imp, r["name"], folder / "plots")
        log_metrics = {"mae": r["test"]["mae"], "rmse": r["test"]["rmse"], "r2": r["test"]["r2"], "val_mae": r["val"]["mae"], "val_rmse": r["val"]["rmse"],
                       "train_duration_s": r["duration"]}
        run_id = log_run(training_id, r["name"], r["algorithm"], {**common, **r["params"]}, log_metrics, {"champion": str(r is winner).lower()}, r["model"], files)
        rows.append({"run_id": run_id or f"local-{training_id}-{r['name']}", "model_name": r["name"], "algorithm": r["algorithm"], "is_champion": r is winner,
                     "mae": r["test"]["mae"], "rmse": r["test"]["rmse"], "r2": r["test"]["r2"], "val_rmse": r["val"]["rmse"], "train_duration_s": round(r["duration"], 2),
                     "train_rows": n["train"] + n["validation"], "test_rows": n["test"], "train_start": a0, "train_end": a1, "test_start": t0, "test_end": t1,
                     "dataset_version": version, "hyperparameters": json.dumps(r["params"]), "features": common["features"], "training_id": training_id})
        log.info("%s : test %s", r["name"], r["test"])

    MODELS.mkdir(parents=True, exist_ok=True)
    info = {"training_id": training_id, "model_name": winner["name"], "path": str(MODELS / training_id / winner["name"] / "spark_model"), "metrics": winner["test"],
            "models": {r["name"]: str(MODELS / training_id / r["name"] / "spark_model") for r in learned}, "test_start_idx": test_idx[0], "test_end_idx": test_idx[1]}
    (MODELS / "champion.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    _store(rows, imp_rows)
    fit_all.unpersist()
    df.unpersist()
    return {"champion": winner["name"], **{r["name"]: {k: round(v, 3) if v is not None else None for k, v in r["test"].items()} for r in results}}


def _store(rows: list[dict], importances: list[dict]) -> None:
    from processing.metrics import upsert
    upsert("monitoring.ml_runs", rows, ["run_id"])
    upsert("monitoring.feature_importance", importances, ["training_id", "model_name", "feature"])


if __name__ == "__main__":
    from configs.spark_config import get_spark
    print(json.dumps(train(get_spark("train")), indent=2))
