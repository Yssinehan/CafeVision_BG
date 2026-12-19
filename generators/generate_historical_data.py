"""Generation deterministe et partitionnee de l'historique simule.

    python -m generators.generate_historical_data --profile demo [--force] [--samples]

Ecrit data/raw/<entite>/business_date=AAAA-MM-JJ/part.parquet : un seul jour est garde en memoire,
ce qui permet aussi le profil `bigdata` (~21,9 M de services). La meme graine produit les memes donnees.
"""
import argparse
import hashlib
import json
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from configs import ROOT, env, settings
from configs.logging_config import get_logger
from generators import reference as ref
from generators.generate_anomalies import plan_anomalies

log = get_logger("generator")
GENERATOR_VERSION = "1"
TZ = ZoneInfo(settings()["project"]["timezone"])
RAW = ROOT / "data" / "raw"
ENTITIES = ("camera_events", "transactions", "transaction_items")

HOURS = np.arange(ref.OPENING, ref.CLOSING)
WEEKDAY = np.array([5, 11, 13, 9, 7, 8, 9, 7, 6, 8, 11, 12, 10, 7, 5, 3], float)
WEEKEND = np.array([2, 5, 9, 12, 12, 10, 9, 7, 8, 11, 13, 14, 13, 10, 7, 4], float)
DOW = {1: 0.92, 2: 0.94, 3: 0.96, 4: 1.0, 5: 1.02, 6: 1.12, 7: 1.04}
MONTH = {1: 1.04, 2: 0.97, 3: 0.92, 4: 1.0, 5: 1.0, 6: 1.02, 7: 1.05, 8: 1.06, 9: 1.0, 10: 1.0, 11: 1.01, 12: 1.05}
_M, _A = (np.array([p[i] for p in ref.PRODUCTS], float) for i in (5, 6))
P_MORNING, P_AFTERNOON = _M / _M.sum(), _A / _A.sum()
PID = np.array([p[0] for p in ref.PRODUCTS])
PRICE = np.array([p[3] for p in ref.PRODUCTS])
OBJ = np.array([p[4] for p in ref.PRODUCTS])


def iso(ts) -> list:
    """Secondes epoch -> chaines ISO 8601 UTC."""
    s = pd.to_datetime(pd.Series(np.asarray(ts, float)), unit="s", utc=True)
    return s.dt.strftime("%Y-%m-%dT%H:%M:%S.%f").str[:-3].add("Z").tolist()


def demand_shocks(n_days: int, rng: np.random.Generator) -> np.ndarray:
    """Choc journalier autocorrele (meteo, evenements locaux) : AR(1) en log."""
    x, out = 0.0, []
    for _ in range(n_days):
        x = 0.6 * x + rng.normal(0, 0.10)
        out.append(x)
    return np.exp(np.array(out))


def generate_cafe_day(cafe: pd.Series, day: date, base: float, shock: float, seed: int, rates: dict) -> dict:
    """Simule une journee d'un cafe. L'alea ne depend que de (graine, cafe, jour)."""
    num = int(cafe.cafe_id.split("_")[1])
    rng = np.random.default_rng([seed, num, day.toordinal()])
    tag = f"{num:03d}_{day:%Y%m%d}"
    midnight = datetime(day.year, day.month, day.day, tzinfo=TZ).timestamp()
    profile = WEEKEND if day.isoweekday() >= 6 else WEEKDAY
    lam = base * cafe.scale * DOW[day.isoweekday()] * MONTH[day.month] * shock * profile / profile.sum()
    noise, h = np.empty(len(HOURS)), 0.0
    for i in range(len(HOURS)):  # persistance horaire de l'affluence
        h = 0.5 * h + rng.normal(0, 0.12)
        noise[i] = np.exp(h)
    counts = rng.poisson(lam * noise)
    n = int(counts.sum())
    hours = np.repeat(HOURS, counts)
    ts = np.sort(midnight + hours * 3600 + rng.uniform(0, 3600, n))
    local_hour = ((ts - midnight) // 3600).astype(int)
    prod = np.where(local_hour < 12, rng.choice(len(PID), n, p=P_MORNING), rng.choice(len(PID), n, p=P_AFTERNOON))

    anomalies = plan_anomalies(cafe.cafe_id, day.isoformat(), rng)

    def in_window(kind: str) -> np.ndarray:
        mask = np.zeros(n, bool)
        for a in anomalies:
            if a["kind"] == kind:
                mask |= (local_hour >= a["start_hour"]) & (local_hour < a["end_hour"])
        return mask

    spike, outage = in_window("unbilled_spike"), in_window("camera_outage")
    intensity = next((a["intensity"] for a in anomalies if a["kind"] == "unbilled_spike"), 0.0)

    # Regroupement des boissons consecutives en tickets de 1 a 4 boissons
    sizes = rng.choice([1, 2, 3, 4], n, p=[0.48, 0.33, 0.12, 0.07])
    ticket = np.repeat(np.arange(n), sizes)[:n]
    unbilled = rng.random(n) < np.where(spike, intensity, rates["unbilled"])
    offered = ~unbilled & (rng.random(n) < rates["offered"])
    d = pd.DataFrame({"ts": ts, "prod": prod, "ticket": ticket, "unbilled": unbilled, "offered": offered, "outage": outage})

    # --- Caisse ---------------------------------------------------------------
    billed = d[~d.unbilled]
    tx = billed.groupby("ticket", as_index=False).agg(ts=("ts", "min"))
    m = len(tx)
    # La commande precede le service, jamais l'ouverture du cafe
    tx["ts"] = np.maximum(tx.ts - rng.uniform(20, 150, m), midnight + ref.OPENING * 3600)
    u = rng.random(m)
    tx["status"] = np.where(u < rates["cancelled"], "cancelled",
                            np.where(u < rates["cancelled"] + rates["refunded"], "refunded", "paid"))
    tx["transaction_id"] = [f"TX_{tag}_{i:05d}" for i in range(m)]
    late = rng.random(m) < rates["late_billing"]
    tx["updated"] = tx.ts + np.where(late, rng.uniform(3600, 6 * 3600, m), rng.uniform(5, 60, m))
    tx["payment_method"] = rng.choice(["cash", "card", "mobile"], m, p=[0.72, 0.22, 0.06])

    it = billed.groupby(["ticket", "prod", "offered"], as_index=False).size().rename(columns={"size": "quantity"})
    it = it.merge(tx[["ticket", "transaction_id", "updated"]], on="ticket")
    k = len(it)
    it["unit_price"] = PRICE[it["prod"].to_numpy(int)]
    gross = it.quantity * it.unit_price
    it["discount_amount"] = np.where(it.offered, gross, np.where(rng.random(k) < rates["discount"], (gross * 0.10).round(2), 0.0))
    it["line_amount"] = (gross - it.discount_amount).round(2)
    it["item_id"] = [f"IT_{tag}_{i:05d}" for i in range(k)]
    tx = tx.merge(it.groupby("transaction_id", as_index=False).line_amount.sum(), on="transaction_id")
    total = tx.line_amount.round(2)
    partial = rng.random(m) < 0.5
    tx["refund_amount"] = np.where(tx.status == "refunded", np.where(partial, (total * 0.5).round(2), total), 0.0)

    transactions = pd.DataFrame({
        "transaction_id": tx.transaction_id, "cafe_id": cafe.cafe_id, "transaction_ts": iso(tx.ts), "status": tx.status,
        "total_amount": total, "refund_amount": tx.refund_amount, "currency": "MAD",
        "payment_method": tx.payment_method, "updated_at": iso(tx.updated)})
    items = pd.DataFrame({
        "item_id": it.item_id, "transaction_id": it.transaction_id, "product_id": PID[it["prod"].to_numpy(int)],
        "quantity": it.quantity, "unit_price": it.unit_price, "discount_amount": it.discount_amount,
        "line_amount": it.line_amount, "is_offered": it.offered, "updated_at": iso(it.updated)})

    # --- Services reels (verite terrain) et evenements camera --------------------
    d = d.merge(tx[["ticket", "transaction_id", "status"]], on="ticket", how="left")
    d.loc[d.unbilled, "transaction_id"] = None
    # Deux annulations sur trois ont lieu avant la preparation : la boisson n'est pas servie
    not_served = (d.status == "cancelled") & ~d.unbilled & (d.ticket % 3 != 0)
    s = d[~not_served].reset_index(drop=True)
    q = len(s)
    s["event_id"] = [f"EVT_{tag}_{i:05d}" for i in range(q)]
    seen = ~s.outage.to_numpy(bool) & (rng.random(q) >= rates["missed_detection"])
    services = pd.DataFrame({
        "service_id": [f"SRV_{tag}_{i:05d}" for i in range(q)], "cafe_id": cafe.cafe_id, "service_ts": iso(s.ts),
        "product_id": PID[s["prod"].to_numpy(int)], "transaction_id": s.transaction_id,
        "event_id": s.event_id.where(pd.Series(seen)),
        "billing": np.where(s.unbilled, "unbilled", np.where(s.offered, "offered", "billed"))})

    good = s[seen]
    g = len(good)
    n_false, n_nc = int(rng.binomial(g, rates["false_detection"])), int(rng.binomial(g, rates["non_countable"]))
    e = n_false + n_nc
    extra_ts = rng.choice(good.ts.to_numpy(), e) + rng.uniform(-300, 300, e) if g else np.array([])
    extra_ts = np.clip(extra_ts, midnight + ref.OPENING * 3600, midnight + ref.CLOSING * 3600 - 1)
    cam = pd.DataFrame({
        "event_id": list(good.event_id) + [f"EVT_{tag}_X{i:04d}" for i in range(e)],
        "ts": np.concatenate([good.ts, extra_ts]),
        "object_type": np.concatenate([OBJ[good["prod"].to_numpy(int)], np.full(e, "cup")]),
        "confidence": np.concatenate([np.clip(rng.normal(0.87, 0.06, g), 0.52, 0.99), rng.uniform(0.35, 0.70, e)]).round(3),
        "countable": [True] * (g + n_false) + [False] * n_nc,
        "direction": ["service"] * (g + n_false) + ["return"] * n_nc}).sort_values("ts", ignore_index=True)
    c = len(cam)
    # Deux sessions par jour : track_id repart de 1 apres le redemarrage du tracking
    afternoon = (cam.ts >= midnight + 15 * 3600).to_numpy()
    first = int((~afternoon).sum())
    delay = np.where(rng.random(c) < rates["late_event"], rng.uniform(3600, 26 * 3600, c), rng.uniform(0.2, 4, c))
    camera = pd.DataFrame({
        "event_id": cam.event_id, "cafe_id": cafe.cafe_id, "camera_id": cafe.camera_id,
        "session_id": [f"SESSION_{tag}_{'B' if x else 'A'}" for x in afternoon], "timestamp": iso(cam.ts),
        "object_type": cam.object_type, "track_id": np.where(afternoon, np.arange(c) - first + 1, np.arange(c) + 1),
        "confidence": cam.confidence, "direction": cam.direction, "countable": cam.countable.astype(bool),
        "event_type": np.where(cam.countable.astype(bool), "drink_served", "object_crossing"),
        "source": "simulation", "received_at": iso(cam.ts + delay)})

    camera = _dirty(camera, rng, rates, {
        "confidence": (np.nan, 1.70), "object_type": (None, "chair"), "cafe_id": (None, "CAFE_999"), "timestamp": (None, "not-a-date")})
    items = _dirty(items, rng, rates, {"product_id": (None, "P999"), "unit_price": (np.nan, -5.0)})
    transactions = _dirty(transactions, rng, rates, {"status": (None, "unknown"), "cafe_id": (None, "CAFE_999")})
    return {"camera_events": camera, "transactions": transactions, "transaction_items": items,
            "services": services, "anomalies": pd.DataFrame(anomalies)}


def _dirty(df: pd.DataFrame, rng, rates: dict, faults: dict) -> pd.DataFrame:
    """Introduit valeurs manquantes, valeurs invalides et doublons techniques a des taux controles."""
    df = df.copy()
    cols = list(faults)
    for slot, rate in ((0, rates["missing"]), (1, rates["invalid"])):
        for i in np.flatnonzero(rng.random(len(df)) < rate):
            col = cols[int(rng.integers(len(cols)))]
            df.loc[df.index[i], col] = faults[col][slot]
    dup = df[rng.random(len(df)) < rates["duplicate"]]
    return pd.concat([df, dup], ignore_index=True)


def resolve_end(value: str) -> date:
    return datetime.now(TZ).date() - timedelta(days=1) if value == "auto" else date.fromisoformat(value)


def dataset_version(profile: str, end: date, seed: int) -> str:
    g = settings()["generator"]
    key = json.dumps([GENERATOR_VERSION, profile, g["profiles"][profile], g["rates"], end.isoformat(), seed], sort_keys=True)
    return f"{profile}-{hashlib.sha256(key.encode()).hexdigest()[:10]}"


def generate(profile: str, end: date | None = None, seed: int | None = None, out: Path = RAW, force: bool = False) -> dict:
    g = settings()["generator"]
    seed = g["seed"] if seed is None else seed
    end = end or resolve_end(g["end_date"])
    p, version = g["profiles"][profile], dataset_version(profile, end, seed)
    manifest_path = out / "_manifest.json"
    if manifest_path.exists() and not force:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["dataset_version"] == version:
            log.info("Dataset %s deja present : generation ignoree", version)
            return manifest
        raise SystemExit(f"data/raw contient {manifest['dataset_version']}, demande : {version}. Utiliser --force pour remplacer "
                         "(puis `python -m processing.pipeline reset-lake --yes`).")
    out.mkdir(parents=True, exist_ok=True)
    for e in (*ENTITIES, "services", "anomalies"):
        shutil.rmtree(out / e, ignore_errors=True)
    manifest_path.unlink(missing_ok=True)

    cafes, start = ref.cafes(p["cafes"], seed), end - timedelta(days=p["days"] - 1)
    cafes.drop(columns="scale").to_csv(out / "cafes.csv", index=False)
    ref.products().to_csv(out / "products.csv", index=False)
    ref.calendar(start, p["days"]).to_csv(out / "calendar.csv", index=False)
    shocks = {c.cafe_id: demand_shocks(p["days"], np.random.default_rng([seed, 2, i])) for i, c in enumerate(cafes.itertuples())}
    totals: dict[str, int] = {}
    for n in range(p["days"]):
        day = start + timedelta(days=n)
        parts = [generate_cafe_day(c, day, p["drinks_per_day"], shocks[c.cafe_id][n], seed, g["rates"]) for _, c in cafes.iterrows()]
        for name in parts[0]:
            frames = [x[name] for x in parts if len(x[name])]
            if not frames:
                continue
            df = pd.concat(frames, ignore_index=True)
            target = out / name / f"business_date={day}"
            target.mkdir(parents=True, exist_ok=True)
            df.to_parquet(target / "part.parquet", index=False)
            totals[name] = totals.get(name, 0) + len(df)
        if n % 30 == 0:
            log.info("Jour %s/%s genere", n + 1, p["days"])
    manifest = {"dataset_version": version, "profile": profile, "seed": seed, "start": start.isoformat(), "end": end.isoformat(),
                "synthetic": True, "rows": {"cafes": len(cafes), "products": len(ref.PRODUCTS), "calendar": p["days"], **totals},
                "generated_at": datetime.now(timezone.utc).isoformat()}
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log.info("Dataset %s : %s", version, totals)
    return manifest


def write_samples(src: Path = RAW, dst: Path = ROOT / "data" / "samples") -> None:
    """Petit echantillon synthetique versionne dans Git."""
    dst.mkdir(parents=True, exist_ok=True)
    for name in ("cafes", "products", "calendar"):
        shutil.copyfile(src / f"{name}.csv", dst / f"{name}.csv")
    for name in (*ENTITIES, "services", "anomalies"):
        files = sorted((src / name).glob("*/part.parquet"))
        df = pd.concat([pd.read_parquet(f) for f in (files if name == "anomalies" else files[:1])])
        df.head(200).to_csv(dst / f"{name}.csv", index=False)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--profile", choices=list(settings()["generator"]["profiles"]), default=env("DATA_PROFILE", "demo"))
    p.add_argument("--end-date", help="AAAA-MM-JJ ou auto (hier)")
    p.add_argument("--seed", type=int)
    p.add_argument("--force", action="store_true", help="remplace le dataset present")
    p.add_argument("--samples", action="store_true", help="actualise aussi data/samples")
    a = p.parse_args()
    manifest = generate(a.profile, resolve_end(a.end_date) if a.end_date else None, a.seed, force=a.force)
    if a.samples:
        write_samples()
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
