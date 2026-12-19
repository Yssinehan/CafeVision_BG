"""Predictions avec les modeles sauvegardes -> gold_predictions.

prediction_type : `test` (retour sur la periode de test, reel connu) ou `prochaine_heure` (premiere heure d'ouverture a venir).
"""
from pyspark.ml import PipelineModel
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from configs.logging_config import get_logger
from machine_learning.evaluate_model import champion
from machine_learning.feature_engineering import TARGET, training_rows
from machine_learning.train_model import BASELINES
from processing import lake

log = get_logger("predict")
KEYS = ["cafe_id", "business_date", "target_hour", "model_name", "prediction_type"]


def next_open_hour(features: DataFrame) -> DataFrame:
    first = features.where((F.col("data_status") == "futur") & F.col("is_open")).groupBy("cafe_id").agg(F.min("idx").alias("idx"))
    return features.join(first, ["cafe_id", "idx"], "left_semi")


def _shape(df: DataFrame, name: str, column: str, kind: str, info: dict) -> DataFrame:
    return df.select("cafe_id", "business_date", F.col("target_hour").cast("int").alias("target_hour"), F.lit(name).alias("model_name"), F.lit(kind).alias("prediction_type"),
                     F.round(F.greatest(F.col(column), F.lit(0.0)), 2).alias("predicted_drinks"), F.col(TARGET).alias("actual_drinks"),
                     F.lit(name == info["model_name"]).alias("is_champion"), F.lit(info["training_id"]).alias("training_id"), F.current_timestamp().alias("predicted_at"))


def predict(spark: SparkSession) -> int:
    info = champion()
    features = lake.read(spark, "gold", "gold_demand_features")
    test = training_rows(spark).where((F.col("idx") >= info["test_start_idx"]) & (F.col("idx") <= info["test_end_idx"])).persist()
    future = next_open_hour(features).persist()
    parts = [_shape(test, n, c, "test", info) for n, c in BASELINES.items()]
    for name, path in info["models"].items():
        model = PipelineModel.load(path)
        parts += [_shape(model.transform(test), name, "prediction", "test", info), _shape(model.transform(future), name, "prediction", "prochaine_heure", info)]
    new = parts[0]
    for p in parts[1:]:
        new = new.unionByName(p)
    if lake.exists(spark, "gold", "gold_predictions"):
        # L'historique des previsions "prochaine heure" est conserve et complete par le reel observe depuis
        old = lake.read(spark, "gold", "gold_predictions").where("prediction_type = 'prochaine_heure'").join(new.select(KEYS), KEYS, "left_anti").drop("actual_drinks")
        actual = features.where("data_status = 'observe'").select("cafe_id", "business_date", F.col("target_hour").cast("int").alias("target_hour"), F.col(TARGET).alias("actual_drinks"))
        new = new.unionByName(old.join(actual, ["cafe_id", "business_date", "target_hour"], "left"))
    lake.overwrite(new.localCheckpoint(), "gold", "gold_predictions")
    for r in lake.read(spark, "gold", "gold_predictions").where(f"prediction_type='prochaine_heure' AND is_champion AND training_id='{info['training_id']}'").collect():
        log.info("%s, %s a %sh : %.1f boissons prevues", r.cafe_id, r.business_date, r.target_hour, r.predicted_drinks)
    return lake.read(spark, "gold", "gold_predictions").count()


if __name__ == "__main__":
    from configs.spark_config import get_spark
    from processing.lake import lake_lock
    with lake_lock():
        print(predict(get_spark("predict")), "predictions enregistrees")
