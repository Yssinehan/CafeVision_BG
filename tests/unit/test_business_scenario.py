"""Scenario metier deterministe du cahier des charges : 10 servies, 8 facturees a 15 MAD."""
from datetime import datetime, timezone
from decimal import Decimal

import pytest


@pytest.fixture
def base(world, make):
    """Toutes les donnees tombent dans la fenetre de 10 h, heure de Casablanca."""
    world.feed("camera_events", [make.service(i) for i in range(10)])
    world.feed("transactions", [make.ticket(i, 30.0) for i in range(4)])
    world.feed("transaction_items", [make.line(i, i, qty=2) for i in range(4)])
    world.gold()
    return world


def check(world, served=10, billed=8, revenue="120.00", gap=2, rate=20.0):
    r, k = world.rec(), world.kpi()
    assert (r.served_drinks, r.billed_drinks, r.revenue, r.gap, r.gap_rate_pct) == (served, billed, Decimal(revenue), gap, rate)
    assert (k.served_drinks, k.billed_drinks, k.revenue, k.gap_drinks, k.gap_rate_pct) == (served, billed, Decimal(revenue), gap, rate)


def test_reference_scenario(base):
    check(base)
    k = base.kpi()
    assert (k.tickets, k.avg_basket, k.peak_hour, k.top_product_id) == (4, Decimal("30.00"), 10, "P001")
    assert base.rec().estimated_loss == 30.0  # 2 boissons au prix moyen de 15 MAD


def test_technical_duplicate_changes_nothing(base, make):
    stats = base.feed("camera_events", [make.service(3), make.service(3)])
    base.feed("transaction_items", [make.line(0, 0, qty=2)])
    base.gold()
    assert stats.duplicates == 1
    check(base)


def test_same_data_in_both_lambda_paths_counted_once(base, make):
    base.feed("camera_events", [make.service(i) for i in range(10)], path="stream")
    base.feed("transactions", [make.ticket(i, 30.0) for i in range(4)], path="stream", op="r")
    base.feed("transaction_items", [make.line(i, i, qty=2) for i in range(4)], path="stream", op="r")
    base.gold()
    check(base)
    assert {r[0] for r in base.table("fact_services").select("lambda_origin").distinct().collect()} == {"both"}


def test_rerun_is_idempotent(base):
    before = base.table("gold_kpi_summary").drop("computed_at").orderBy("cafe_id").collect()
    base.gold()
    base.gold(dates=["2026-12-18"])
    assert base.table("gold_kpi_summary").drop("computed_at").orderBy("cafe_id").collect() == before
    assert base.table("fact_services").count() == 10


def test_late_transaction_updates_reconciliation(base, make):
    late = "2026-12-18T15:00:00.000Z"
    base.feed("transactions", [make.ticket(9, 30.0, updated=late)], path="stream")
    base.feed("transaction_items", [make.line(9, 9, qty=2, updated=late)], path="stream")
    base.gold(dates=["2026-12-18"])
    check(base, billed=10, revenue="150.00", gap=0, rate=0.0)


def test_cancellation_through_cdc(base, make):
    base.feed("transactions", [make.ticket(0, 30.0, status="cancelled", updated="2026-12-18T12:00:00.000Z")], path="stream", op="u", lsn=50)
    base.gold(dates=["2026-12-18"])
    check(base, billed=6, revenue="90.00", gap=4, rate=40.0)
    assert base.rec().cancelled_drinks == 2


def test_older_version_never_overwrites_newer(base, make):
    base.feed("transactions", [make.ticket(0, 30.0, status="cancelled", updated="2026-12-18T12:00:00.000Z")], path="stream", op="u", lsn=50)
    base.feed("transactions", [make.ticket(0, 30.0, status="paid")], path="stream", op="c", lsn=10)
    base.gold()
    check(base, billed=6, revenue="90.00", gap=4, rate=40.0)


def test_hard_delete_through_cdc(base, make):
    at = datetime(2026, 12, 18, 13, tzinfo=timezone.utc)
    base.feed("transactions", [make.ticket(1, 30.0)], path="stream", op="d", lsn=60, source_ts=at)
    base.gold()
    check(base, billed=6, revenue="90.00", gap=4, rate=40.0)


def test_refunds_discounts_and_offers(world, make):
    world.feed("camera_events", [make.service(i) for i in range(5)])
    world.feed("transactions", [make.ticket(0, 27.0), make.ticket(1, 30.0, status="refunded", refund=15.0), make.ticket(2, 15.0, status="refunded", refund=15.0), make.ticket(3, 0.0)])
    world.feed("transaction_items", [make.line(0, 0, qty=2, discount=3.0), make.line(1, 1, qty=2), make.line(2, 2), make.line(3, 3, discount=15.0, offered=True)])
    world.gold()
    r = world.rec()
    # 27 (remise) + 15 (moitie remboursee) + 0 (remboursee) + 0 (offerte)
    assert (r.revenue, r.billed_drinks, r.offered_drinks, r.cancelled_drinks, r.tickets) == (Decimal("42.00"), 4, 1, 1, 2)
    assert (r.gap, r.unexplained_gap) == (1, 0)


def test_zero_served_has_null_rate_and_is_not_comparable(world, make):
    world.feed("transactions", [make.ticket(0, 60.0)])
    world.feed("transaction_items", [make.line(0, 0, qty=4)])
    world.gold()
    r = world.rec()
    assert (r.served_drinks, r.gap_rate_pct, r.is_comparable, r.estimated_loss) == (0, None, False, None)
    assert world.kpi().gap_rate_pct is None
    assert [a.anomaly_type for a in world.table("gold_anomalies").collect()] == ["panne_camera_suspectee"]


def test_gap_is_provisional_until_tolerance_expires(base):
    end = datetime(2026, 12, 18, 11, 0, tzinfo=timezone.utc)  # fin de la fenetre de 10 h locale
    base.gold(as_of=end.replace(minute=59))
    assert base.rec().gap_status == "provisoire"
    base.gold(as_of=end.replace(hour=13))
    assert base.rec().gap_status == "confirme"


def test_anomaly_is_raised_once(world, make):
    world.feed("camera_events", [make.service(i) for i in range(12)])
    world.feed("transactions", [make.ticket(0, 30.0)])
    world.feed("transaction_items", [make.line(0, 0, qty=2)])
    world.gold()
    world.gold()
    a = world.table("gold_anomalies").collect()
    assert len(a) == 1 and (a[0].anomaly_type, a[0].priority, a[0].magnitude) == ("ecart_positif", "haute", 10.0)
    assert "ne constitue pas une fraude" in a[0].possible_causes
