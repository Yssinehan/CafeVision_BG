"""Cube Spark SQL, requetes metier, variables de prevision et modeles, sur un petit historique genere."""
from datetime import date, datetime, timezone

import pytest
from pyspark.sql import functions as F

AS_OF = datetime(2026, 12, 20, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def mini(spark, tmp_path_factory):
    """Chaine complete sur 2 cafes et 21 jours, dans un lakehouse temporaire."""
    import processing.bronze.ingest as bronze
    from configs import settings
    from generators.generate_historical_data import generate
    from processing import lake
    from processing.gold.build import build_gold
    from processing.reconciliation.unify import build_unified
    from processing.silver.transform import load_references, process_pending_history
    from warehouse.cubes.build import build as cubes
    from warehouse.dimensions.build import build as dims
    from warehouse.facts.build import build as facts
    mp = pytest.MonkeyPatch()
    raw, root = tmp_path_factory.mktemp("raw"), tmp_path_factory.mktemp("lake")
    mp.setenv("LAKE_ROOT", str(root))
    settings()["generator"]["profiles"]["mini"] = {"cafes": 2, "days": 21, "drinks_per_day": 150}
    m = generate("mini", date(2026, 12, 18), out=raw)
    mp.setattr(bronze, "manifest", lambda: m)
    import machine_learning.evaluate_model as ev
    import machine_learning.train_model as tm
    mp.setattr(ev, "MODELS", root / "models")
    mp.setattr(tm, "MODELS", root / "models")
    mp.setattr(tm, "log_run", lambda *a, **k: None)
    mp.setattr(tm, "_store", lambda rows, imp: setattr(tm, "_last", (rows, imp)))
    load_references(spark, raw)
    bronze.ingest_history(spark, raw, m["dataset_version"])
    stats = process_pending_history(spark)
    assert process_pending_history(spark) == []  # registre : rien a retraiter
    build_unified(spark)
    build_gold(spark, as_of=AS_OF)
    dims(spark)
    facts(spark)
    cubes(spark)
    yield spark, lake, stats, raw
    mp.undo()


def test_pipeline_accounts_for_every_row(mini):
    spark, lake, stats, raw = mini
    for s in stats:
        assert s.received == s.accepted + s.rejected
        assert s.rejected > 0 or s.duplicates > 0
        assert lake.read(spark, "silver", s.entity).count() == s.accepted - s.duplicates


def test_facts_have_unique_keys(mini):
    spark, lake, *_ = mini
    for t, k in (("fact_sales", ["item_id"]), ("fact_services", ["event_id"]), ("fact_reconciliation", ["cafe_id", "date_key", "time_key"]), ("fact_anomalies", ["anomaly_id"])):
        df = lake.read(spark, "gold", t)
        assert df.count() == df.select(*k).distinct().count() > 0, t


def test_star_joins_do_not_multiply(mini):
    spark, lake, *_ = mini
    assert spark.table("sales_enriched").count() == lake.read(spark, "gold", "fact_sales").count()


def test_cube_totals_match_facts(mini):
    spark, lake, *_ = mini
    f = lake.read(spark, "gold", "fact_sales").agg(F.sum("billed_quantity"), F.sum("net_amount"), F.countDistinct(F.when(F.col("is_valid") & (F.col("net_amount") > 0), F.col("transaction_id")))).first()
    cube = lake.read(spark, "gold", "cube_sales")
    assert cube.select("time_level", "geo_level", "product_level").distinct().count() == 54
    total = cube.where("time_level='total' AND geo_level='total' AND product_level='total'").collect()
    assert len(total) == 1 and tuple(total[0][c] for c in ("billed_drinks", "revenue", "tickets")) == tuple(f)
    for t in ("annee", "mois", "semaine", "jour", "heure"):  # chaque niveau se re-agrege au total
        assert cube.where(f"time_level='{t}' AND geo_level='cafe' AND product_level='produit'").agg(F.sum("revenue")).first()[0] == f[1], t
    assert lake.read(spark, "gold", "cube_city_category_month").where("grouping_level=7").first().revenue == f[1]
    assert lake.read(spark, "gold", "rollup_time").where("grouping_level=15").first().revenue == f[1]


def test_features_have_no_leakage(mini):
    """Modifier le futur ne doit changer aucune variable des heures passees ou de l'heure cible."""
    from machine_learning.feature_engineering import NUMERIC, make_features
    spark, lake, *_ = mini
    rec, cafes = lake.read(spark, "gold", "gold_transaction_reconciliation"), lake.read(spark, "silver", "ref_cafes")
    cut = "business_date = '2026-12-15' AND business_hour >= 12 OR business_date > '2026-12-15'"
    altered = rec.withColumn("served_drinks", F.when(F.expr(cut), F.col("served_drinks") + 1000).otherwise(F.col("served_drinks"))) \
        .withColumn("billed_drinks", F.when(F.expr(cut), F.col("billed_drinks") + 1000).otherwise(F.col("billed_drinks")))
    keep = "business_date < '2026-12-15' OR (business_date = '2026-12-15' AND target_hour <= 12)"
    a, b = (make_features(x, cafes, AS_OF).where(keep).select("cafe_id", "idx", *[F.round(c, 9).alias(c) for c in NUMERIC]) for x in (rec, altered))
    assert a.count() > 0 and a.exceptAll(b).count() == 0


def test_lags_and_status(mini):
    from machine_learning.feature_engineering import make_features
    spark, lake, *_ = mini
    df = make_features(lake.read(spark, "gold", "gold_transaction_reconciliation"), lake.read(spark, "silver", "ref_cafes"), AS_OF).persist()
    assert df.groupBy("cafe_id").count().select("count").distinct().first()[0] == 22 * 24  # grille complete + lendemain
    assert df.where("data_status='ferme' AND served_drinks <> 0").count() == 0
    j = df.alias("a").join(df.alias("b"), F.expr("a.cafe_id=b.cafe_id AND a.idx=b.idx+24")).where("a.data_status='observe' AND b.data_status='observe'")
    assert j.count() > 100 and j.where("a.served_lag_24 <> b.served_drinks").count() == 0


def test_silent_period_is_not_a_zero(world, make):
    """Trois heures d'ouverture sans donnees = absence de collecte ; une heure isolee = vrai zero."""
    from machine_learning.feature_engineering import make_features
    hours = [h for h in range(7, 23) if h not in (10, 14, 15, 16)]  # decembre 2026 : heure locale = UTC
    world.feed("camera_events", [make.service(h, ts=f"2026-12-18T{h:02d}:10:00Z") for h in hours])
    world.gold()
    df = make_features(world.table("gold_transaction_reconciliation"), world.table("ref_cafes", "silver"), AS_OF).where("cafe_id='CAFE_001' AND business_date='2026-12-18'")
    st = {r.target_hour: (r.data_status, r.served_drinks) for r in df.collect()}
    assert st[10] == ("observe", 0.0) and st[15] == ("sans_donnees", None) and st[3] == ("ferme", 0.0) and st[12] == ("observe", 1.0)


@pytest.fixture(scope="module")
def trained(mini):
    from configs import settings
    from machine_learning import train_model as tm
    from machine_learning.feature_engineering import build
    from machine_learning.predict import predict
    spark, *_ = mini
    with pytest.MonkeyPatch.context() as mp:
        mp.setitem(settings()["ml"], "random_forest", [{"numTrees": 10, "maxDepth": 4}])
        mp.setitem(settings()["ml"], "gbt", {"maxIter": 5, "maxDepth": 3})
        build(spark)
        tm.train(spark)
        predict(spark)
    return tm._last


def test_training_reload_and_prediction(mini, trained):
    from machine_learning.evaluate_model import champion, evaluate_champion
    from machine_learning.feature_engineering import chronological_split, training_rows
    from machine_learning.predict import predict
    spark, lake, *_ = mini
    tr, va, te, _ = chronological_split(training_rows(spark), .7, .15)
    bounds = [d.agg(F.min("idx"), F.max("idx")).first() for d in (tr, va, te)]
    assert bounds[0][1] < bounds[1][0] and bounds[1][1] < bounds[2][0]
    rows, imp = trained
    assert {r["model_name"] for r in rows} == {"random_forest", "gbt", "moyenne_historique", "semaine_precedente"} and sum(r["is_champion"] for r in rows) == 1
    assert abs(sum(i["importance"] for i in imp if i["model_name"] == "random_forest") - 1) < 1e-6
    assert evaluate_champion(spark)["model"] == champion()["model_name"]
    n = lake.read(spark, "gold", "gold_predictions").count()
    assert predict(spark) == n  # relance sans doublon
    p = lake.read(spark, "gold", "gold_predictions")
    assert p.where("predicted_drinks < 0").count() == 0
    nxt = p.where("prediction_type='prochaine_heure' AND model_name='random_forest'").collect()
    assert {(r.business_date, r.target_hour) for r in nxt} == {("2026-12-19", 7)} and len(nxt) == 2


def test_r2_undefined_on_constant_target(spark):
    from machine_learning.evaluate_model import metrics
    assert metrics(spark.createDataFrame([(5.0, 4.0), (5.0, 6.0)], "served_drinks double, prediction double"))["r2"] is None


def test_every_business_query_runs(mini, trained):
    from warehouse.cubes.build import register_views
    from warehouse.run_queries import queries
    spark, *_ = mini
    register_views(spark)
    q = queries()
    assert len(q) >= 15
    empty = [n for n, (_, sql) in q.items() if n != "q08_anomalies_prioritaires" and spark.sql(sql).count() == 0]
    assert empty == []
