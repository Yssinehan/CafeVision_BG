"""Great Expectations, quarantaine et regles Silver."""
from quality.demo_invalid_data import BAD, CAFES, PRODUCTS, bronze_frame


def test_expectations_match_row_level_rules(spark, lake_dir):
    """Great Expectations et les motifs de quarantaine doivent compter les memes lignes."""
    from pyspark.sql import functions as F

    from processing.silver.transform import type_entity
    from quality.expectations.suites import rules
    from quality.validations.validator import validate
    df = type_entity(bronze_frame(spark, BAD), "camera_events").persist()
    suite = rules("camera_events", CAFES, PRODUCTS)
    rep = validate(df, "camera_events", suite)
    for r in suite:
        if r.bad:
            assert rep.unexpected(r.name) == df.where(F.coalesce(F.expr(r.bad), F.lit(False))).count(), r.name
    assert not rep.critical_ok and rep.unexpected("event_id_unique") == 2


def test_invalid_rows_are_quarantined_with_reasons(world, make):
    s = world.feed("camera_events", [make.service(1), make.service(2, confidence=1.7), make.service(3, cafe="CAFE_999"), make.service(4, ts="pas-une-date"),
                                     make.service(5, object_type="chair"), make.service(6, ts="2099-01-01T00:00:00Z")])
    assert (s.received, s.accepted, s.rejected) == (6, 1, 5)
    q = {r.record_key: list(r.reject_reasons) for r in world.table("rejected_records", "quarantine").collect()}
    assert q == {"EVT_2": ["confidence_bornes"], "EVT_3": ["cafe_connu"], "EVT_4": ["event_ts_present"], "EVT_5": ["object_type_autorise"], "EVT_6": ["horodatage_plausible"]}


def test_invalid_pos_rows(world, make):
    s = world.feed("transactions", [make.ticket(0, 15.0), make.ticket(1, 15.0, status="unknown"), make.ticket(2, 10.0, status="refunded", refund=20.0)])
    i = world.feed("transaction_items", [make.line(0, 0), make.line(1, 0, price=-5.0), make.line(2, 0, product="P999"), {**make.line(3, 0), "line_amount": 99.0}, make.line(4, 0, qty=0)])
    assert (s.accepted, s.rejected, i.accepted, i.rejected) == (1, 2, 1, 4)


def test_low_confidence_and_non_countable_are_not_services(world, make):
    world.feed("camera_events", [make.service(1), make.service(2, confidence=0.3), make.service(3, direction="return", countable=False, event_type="object_crossing")])
    world.feed("transactions", [make.ticket(0, 15.0)])
    world.feed("transaction_items", [make.line(0, 0)])
    world.gold()
    assert world.kpi().served_drinks == 1 and world.table("camera_events", "silver").count() == 3


def test_local_time_and_standardisation(world, make):
    """Le Maroc est passe de UTC+1 a UTC+0 le 20 septembre 2026 : la conversion doit suivre la base des fuseaux, pas un decalage fixe."""
    world.feed("camera_events", [make.service(1, ts="2026-09-01T23:30:00Z", object_type=" CUP "), make.service(2, ts="2026-12-18T23:30:00Z", object_type=" CUP ")])
    world.feed("transactions", [make.ticket(0, 15.0, status="PAID", currency="dh")])
    a, b = world.table("camera_events", "silver").orderBy("event_id").collect()
    t = world.table("transactions", "silver").first()
    assert (a.business_date, a.business_hour, a.object_type) == ("2026-09-02", 0, "cup")
    assert (b.business_date, b.business_hour) == ("2026-12-18", 23)
    assert (t.status, t.currency) == ("paid", "MAD")


def test_html_report(world, make, tmp_path, monkeypatch):
    from quality.validations import report
    monkeypatch.setattr(report, "OUT", tmp_path)
    s = world.feed("camera_events", [make.service(1), make.service(2, confidence=1.7)])
    report.write_html([s], "r")
    assert report.summary(s)["conformity_pct"] == 50.0
    assert "confidence_bornes" in (tmp_path / "r.html").read_text(encoding="utf-8")
