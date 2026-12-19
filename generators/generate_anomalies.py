"""Anomalies injectees dans les donnees simulees (verite terrain conservee dans `anomalies`).

En ligne de commande, injecte un ecart en direct : des boissons servies dont une partie n'est pas facturee.
    python -m generators.generate_anomalies --cafe CAFE_001 --served 10 --billed 4
"""
import argparse

import numpy as np

KINDS = ("unbilled_spike", "camera_outage")


def plan_anomalies(cafe_id: str, day: str, rng: np.random.Generator) -> list[dict]:
    """Au plus une anomalie par cafe et par jour (environ un jour sur six)."""
    draw = rng.random()
    if draw > 0.16:
        return []
    kind = KINDS[0] if draw < 0.12 else KINDS[1]
    start = int(rng.integers(8, 20))
    length = int(rng.integers(1, 4)) if kind == "unbilled_spike" else int(rng.integers(2, 5))
    return [{"anomaly_id": f"INJ_{cafe_id}_{day}", "cafe_id": cafe_id, "business_date": day, "kind": kind,
             "start_hour": start, "end_hour": min(start + length, 23),
             "intensity": round(float(rng.uniform(0.35, 0.6)), 2) if kind == "unbilled_spike" else 1.0}]


def main() -> None:
    from generators.live import LiveSimulator

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cafe", default="CAFE_001")
    p.add_argument("--served", type=int, default=10)
    p.add_argument("--billed", type=int, default=4)
    a = p.parse_args()
    if not 0 <= a.billed <= a.served:
        p.error("--billed doit etre compris entre 0 et --served")
    print(LiveSimulator().inject_gap(a.cafe, a.served, a.billed))


if __name__ == "__main__":
    main()
