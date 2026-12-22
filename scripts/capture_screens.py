"""Captures reelles des interfaces, pour le rapport et le README (services demarres, Chrome installe).

    .venv\\Scripts\\python scripts\\capture_screens.py [dashboard] [grafana] [mlflow] [airflow]
"""
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ENV = dict(re.findall(r"^([A-Z_]+)=(.*)$", (ROOT / ".env").read_text(encoding="utf-8"), flags=re.M))
OUT = ROOT / "docs" / "images" / "captures"
PAGES = {"vue_ensemble": "", "temps_reel": "temps_reel", "commercial": "analyse_commerciale", "reconciliation": "reconciliation", "previsions": "previsions", "olap": "olap", "qualite": "qualite", "administration": "administration"}


def port(name, default):
    return ENV.get(name) or default


def detail(page, name, x, y, w, h):
    """Extrait agrandi de la meme page, lisible sur une diapositive."""
    page.screenshot(path=OUT / f"{name}_detail.png", clip={"x": x, "y": y, "width": w, "height": h})


def dashboard(page):
    for name, path in PAGES.items():
        page.goto(f"http://localhost:{port('STREAMLIT_PORT', '8501')}/{path}", wait_until="domcontentloaded")
        page.wait_for_selector('[data-testid="stMain"] h1', timeout=90000)
        calm = 0
        for _ in range(80):  # page stable pendant 4 s : ni execution, ni bloc en attente
            time.sleep(1)
            calm = 0 if page.locator('[data-testid="stStatusWidget"], [data-testid="stSpinner"], [data-testid="stSkeleton"]').count() else calm + 1
            if calm == 4:
                break
        else:
            raise SystemExit(f"{name} : page toujours en chargement, aucune capture conservee")
        if page.get_by_text("Page not found").count():
            raise SystemExit(f"{name} : adresse inconnue du dashboard, aucune capture conservee")
        if page.locator('[data-testid="stException"]').count():
            raise SystemExit(f"{name} : la page affiche une erreur, aucune capture conservee")
        page.screenshot(path=OUT / f"{name}.png")
        print(name)


def grafana(page):
    page.goto(f"http://localhost:{port('GRAFANA_PORT', '3000')}/login")
    page.fill('input[name="user"]', port("GRAFANA_ADMIN_USER", "admin"))
    page.fill('input[name="password"]', ENV["GRAFANA_ADMIN_PASSWORD"])
    page.keyboard.press("Enter")
    page.wait_for_url(lambda u: "login" not in u, timeout=60000)
    page.goto(f"http://localhost:{port('GRAFANA_PORT', '3000')}/d/cafevision-monitoring?kiosk")
    time.sleep(15)
    page.screenshot(path=OUT / "grafana.png")
    detail(page, "grafana", 0, 60, 720, 565)
    print("grafana")


def mlflow(page):
    page.goto(f"http://localhost:{port('MLFLOW_PORT', '5000')}/")
    page.get_by_text("CafeVision_Demand_Forecasting").first.click(timeout=60000)
    time.sleep(8)
    page.screenshot(path=OUT / "mlflow.png")
    detail(page, "mlflow", 330, 80, 560, 440)
    print("mlflow")


def airflow(page):
    base = f"http://localhost:{port('AIRFLOW_PORT', '8080')}"
    page.goto(f"{base}/login/")
    page.fill('input[name="username"]', port("AIRFLOW_ADMIN_USER", "admin"))
    page.fill('input[name="password"]', ENV["AIRFLOW_ADMIN_PASSWORD"])
    page.keyboard.press("Enter")
    page.wait_for_url(lambda u: "login" not in u, timeout=60000)
    page.goto(f"{base}/dags/cafevision_end_to_end_pipeline/grid")
    time.sleep(10)
    page.screenshot(path=OUT / "airflow.png")
    detail(page, "airflow", 0, 310, 690, 542)
    print("airflow")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for name in sys.argv[1:] or ("dashboard", "grafana", "mlflow", "airflow"):
            page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5, locale="fr-FR")
            globals()[name](page)
            page.close()
        browser.close()
