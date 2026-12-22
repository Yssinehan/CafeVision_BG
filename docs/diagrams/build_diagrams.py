"""Dessine les schemas du projet (SVG) puis les exporte en PNG avec Chrome.

    .venv\\Scripts\\python docs\\diagrams\\build_diagrams.py
Le schema de l'entrepot est construit a partir des colonnes reelles de PostgreSQL Analytics (schema dw).
"""
import os
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "docs" / "images"
ESP, CAR, CRE, INK, MUT, LIN = "#3E2723", "#B97946", "#F6F2ED", "#242424", "#6B5E57", "#D9CEC5"
FONT = "font-family='Segoe UI, Arial, sans-serif'"


def box(x, y, w, h, title, lines=(), fill="#FFFFFF", ink=INK, stroke=LIN, size=17):
    out = [f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='8' fill='{fill}' stroke='{stroke}' stroke-width='1.5'/>",
           f"<text x='{x + w / 2}' y='{y + 28}' text-anchor='middle' {FONT} font-size='{size}' font-weight='600' fill='{ink}'>{escape(title)}</text>"]
    out += [f"<text x='{x + w / 2}' y='{y + 50 + i * 19}' text-anchor='middle' {FONT} font-size='13.5' fill='{ink if fill != '#FFFFFF' else MUT}'>{escape(t)}</text>" for i, t in enumerate(lines)]
    return "".join(out)


def text(x, y, t, size=14, fill=MUT, anchor="start", weight=400, serif=False):
    f = "font-family='Georgia, serif'" if serif else FONT
    return f"<text x='{x}' y='{y}' text-anchor='{anchor}' {f} font-size='{size}' font-weight='{weight}' fill='{fill}'>{escape(t)}</text>"


def arrow(*pts, both=False, dash=False, color=ESP):
    d = "M" + " L".join(f"{x},{y}" for x, y in pts)
    extra = (" marker-start='url(#b)'" if both else "") + (" stroke-dasharray='6 5'" if dash else "")
    return f"<path d='{d}' fill='none' stroke='{color}' stroke-width='2' marker-end='url(#a)'{extra}/>"


def svg(w, h, body):
    return (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' width='{w}' height='{h}'><defs>"
            f"<marker id='a' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' orient='auto'><path d='M0,0 L10,5 L0,10z' fill='{ESP}'/></marker>"
            f"<marker id='b' viewBox='0 0 10 10' refX='1' refY='5' markerWidth='7' markerHeight='7' orient='auto'><path d='M10,0 L0,5 L10,10z' fill='{ESP}'/></marker></defs>"
            f"<rect width='{w}' height='{h}' fill='#FFFFFF'/>{''.join(body)}</svg>")


def architecture():
    b = [text(40, 48, "CaféVision Big Data Analytics : architecture Lambda et Médaillon", 26, ESP, weight=600, serif=True)]
    for x, t in ((40, "Sources"), (290, "Capture"), (540, "Transport"), (760, "Traitement Spark"), (1010, "Lakehouse Delta Lake"), (1390, "Restitution et IA")):
        b.append(text(x, 92, t, 15, CAR, weight=600))
    # Chemins Lambda
    b.append(f"<rect x='24' y='108' width='950' height='130' rx='10' fill='{CRE}'/>" + text(40, 130, "Chemin batch : historique complet, recalculable", 13.5, ESP, weight=600))
    b.append(f"<rect x='24' y='262' width='950' height='330' rx='10' fill='{CRE}'/>" + text(40, 284, "Chemin streaming : faible latence, corrections au fil de l'eau", 13.5, ESP, weight=600))
    b += [box(40, 144, 210, 78, "Historique simulé", ["Parquet : caméra et caisse"]),
          box(40, 306, 210, 96, "Caisse PostgreSQL", ["tickets et lignes", "corrections, suppressions"]),
          box(40, 456, 210, 116, "Caméra CaféVision", ["export CSV, direct", "ou simulation", "YOLO + ByteTrack"]),
          box(290, 306, 210, 96, "Debezium", ["Kafka Connect", "lecture du journal WAL"]),
          box(290, 466, 210, 96, "Producteur Python", ["adaptateur et contrôle", "du schéma d'événement"]),
          box(540, 306, 180, 256, "Kafka (KRaft)", ["camera.events", "pos.transactions", "pos.transaction_items", "services", "anomalies", "dead-letter"], fill=ESP, ink="#FFFFFF", stroke=ESP),
          box(760, 144, 200, 78, "Spark batch", ["PySpark, Spark SQL"], fill=CAR, ink="#FFFFFF", stroke=CAR),
          box(760, 376, 200, 116, "Structured Streaming", ["micro-lots de 20 s", "checkpoint", "foreachBatch"], fill=CAR, ink="#FFFFFF", stroke=CAR, size=16)]
    b.append(f"<rect x='1000' y='108' width='336' height='484' rx='10' fill='none' stroke='{CAR}' stroke-width='2'/>")
    b += [box(1020, 134, 296, 82, "Bronze", ["données brutes, ajout seul, métadonnées"]),
          box(1020, 300, 296, 100, "Silver", ["valide, typé, dédupliqué, UTC et heure locale", "une version par chemin Lambda"]),
          box(1020, 484, 296, 92, "Gold", ["KPI, schéma en étoile, cube OLAP", "prévisions, anomalies"], fill="#F3E3D2", stroke=CAR)]
    b += [arrow((1168, 216), (1168, 300)), text(1010, 250, "Great Expectations", 13, ESP, weight=600), text(1180, 250, "rejets : quarantaine", 13), text(1180, 268, "avec motif", 13),
          arrow((1168, 400), (1168, 484)), text(1010, 436, "Réconciliation", 13, ESP, weight=600), text(1010, 454, "batch / streaming", 13, ESP, weight=600), text(1180, 436, "MERGE idempotent,", 13), text(1180, 454, "dernière version", 13)]
    b += [box(1390, 134, 220, 96, "Streamlit + Plotly", ["8 pages, filtres", "exports CSV"]),
          box(1390, 300, 220, 100, "PostgreSQL Analytics", ["gold, dw, cube", "monitoring, catalog"], fill=ESP, ink="#FFFFFF", stroke=ESP),
          box(1390, 484, 220, 92, "Spark MLlib", ["Random Forest, GBT", "boissons, prochaine heure"], fill=CAR, ink="#FFFFFF", stroke=CAR)]
    b += [arrow((250, 183), (760, 183)), arrow((960, 183), (1020, 183)), arrow((250, 354), (290, 354)), arrow((500, 354), (540, 354)), arrow((250, 514), (290, 514)), arrow((500, 514), (540, 514)),
          arrow((720, 434), (760, 434)), arrow((960, 434), (985, 434), (985, 200), (1020, 200)), arrow((1316, 530), (1390, 530), both=True),
          arrow((1316, 504), (1352, 504), (1352, 350), (1390, 350)), arrow((1500, 300), (1500, 230))]
    b.append(text(40, 634, "Fonctions transverses", 15, CAR, weight=600))
    for i, (t, l) in enumerate((("Airflow", ["DAG de 18 étapes", "délais, reprises, logs"]), ("MLflow", ["expériences, métriques", "modèles versionnés"]), ("Grafana", ["débit, latence, erreurs", "alertes"]),
                               ("Great Expectations", ["règles par table", "rapports HTML"]), ("Gouvernance", ["catalogue, lignage", "rôles à droits limités"]), ("Docker Compose", ["profils, healthchecks", "volumes persistants"]))):
        b.append(box(40 + i * 264, 650, 250, 92, t, l))
    return svg(1640, 770, b)


def warehouse():
    import psycopg2
    env = dict(re.findall(r"^([A-Z_]+)=(.*)$", (ROOT / ".env").read_text(encoding="utf-8"), flags=re.M))
    conn = psycopg2.connect(host="localhost", port=env["POSTGRES_PORT"], dbname="cafevision_analytics", user="dashboard_ro", password=env["DASHBOARD_RO_PASSWORD"])
    with conn.cursor() as cur:
        cur.execute("SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema='dw' ORDER BY table_name, ordinal_position")
        cols: dict[str, list] = {}
        for t, c, ty in cur.fetchall():
            cols.setdefault(t, []).append((c, {"character varying": "text", "double precision": "double", "timestamp with time zone": "timestamptz", "timestamp without time zone": "timestamp", "integer": "int", "bigint": "bigint"}.get(ty, ty)))
    pk = {"dim_date": "date_key", "dim_time": "time_key", "dim_cafe": "cafe_id", "dim_product": "product_id", "dim_location": "location_id", "dim_camera": "camera_id",
          "fact_services": "event_id", "fact_sales": "item_id", "fact_anomalies": "anomaly_id"}
    keys = {"date_key", "time_key", "cafe_id", "product_id", "camera_id", "location_id"}
    W, ROW = 268, 19

    def table(x, y, name):
        fact = name.startswith("fact")
        h = 38 + ROW * len(cols[name]) + 8
        out = [f"<rect x='{x}' y='{y}' width='{W}' height='{h}' rx='8' fill='#FFFFFF' stroke='{CAR if fact else LIN}' stroke-width='{2 if fact else 1.5}'/>",
               f"<path d='M{x},{y + 30} V{y + 8} q0,-8 8,-8 H{x + W - 8} q8,0 8,8 V{y + 30} z' fill='{CAR if fact else ESP}'/>", text(x + 12, y + 21, name, 15, "#FFFFFF", weight=600)]
        for i, (c, ty) in enumerate(cols[name]):
            tag = "PK" if pk.get(name) == c else "FK" if c in keys and not (name.startswith("dim") and c != "location_id") else ""
            yy = y + 48 + i * ROW
            out += [text(x + 12, yy, tag, 11, CAR, weight=700), text(x + 38, yy, c, 13, INK, weight=600 if tag else 400), text(x + W - 12, yy, ty, 11.5, MUT, "end")]
        return "".join(out), h

    b = [text(40, 46, "Entrepôt de données : constellation de faits autour de dimensions partagées", 25, ESP, weight=600, serif=True),
         text(40, 74, "Colonnes lues dans PostgreSQL Analytics, schéma dw. PK : clé, FK : référence à une dimension.", 14)]
    x, bottom = 40, 0
    for name in ("fact_services", "fact_sales", "fact_reconciliation", "fact_anomalies", "fact_predictions"):
        s, h = table(x, 100, name)
        b.append(s)
        bottom, x = max(bottom, 100 + h), x + W + 30
    bus, x, tops = bottom + 34, 40, bottom + 92
    width = 40 + 6 * (W + 30) + 10
    b.append(f"<path d='M40,{bus} H{width - 40}' stroke='{CAR}' stroke-width='4'/>" + text(width - 40, bus - 12, "Clés partagées : date_key, time_key, cafe_id, product_id, camera_id", 13.5, ESP, "end", 600))
    x = 40
    for name in ("fact_services", "fact_sales", "fact_reconciliation", "fact_anomalies", "fact_predictions"):
        hh = 38 + ROW * len(cols[name]) + 8
        b.append(f"<path d='M{x + W / 2},{100 + hh} V{bus}' stroke='{CAR}' stroke-width='2'/>")
        x += W + 30
    x, end = 40, 0
    for name in ("dim_date", "dim_time", "dim_cafe", "dim_location", "dim_product", "dim_camera"):
        s, h = table(x, tops, name)
        if name != "dim_location":
            b.append(f"<path d='M{x + W / 2},{bus} V{tops}' stroke='{CAR}' stroke-width='2'/>")
        else:
            b.append(f"<path d='M{x},{tops + 50} H{x - 30}' stroke='{CAR}' stroke-width='2'/>")
        b.append(s)
        end, x = max(end, tops + h), x + W + 30
    return svg(width, end + 30, b)


def main():
    from playwright.sync_api import sync_playwright
    IMG.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("BROWSER_CHANNEL", "chrome"))
        for name, build in (("architecture", architecture), ("schema_entrepot", warehouse)):
            if len(sys.argv) > 1 and name not in sys.argv[1:]:
                continue
            s = build()
            (IMG / f"{name}.svg").write_text(s, encoding="utf-8")
            w, h = map(int, re.search(r"width='(\d+)' height='(\d+)'", s).groups())
            pg = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1.5)
            pg.set_content(f"<body style='margin:0'>{s}</body>")
            pg.screenshot(path=str(IMG / f"{name}.png"))
            print(name, w, h)
        browser.close()


if __name__ == "__main__":
    main()
