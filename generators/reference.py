"""Referentiels simules : cafes, produits, calendrier. Toutes les valeurs sont fictives."""
from datetime import date, timedelta

import numpy as np
import pandas as pd

CITIES = [("Casablanca", "Casablanca-Settat", 33.5731, -7.5898), ("Rabat", "Rabat-Salé-Kénitra", 34.0209, -6.8416),
          ("Marrakech", "Marrakech-Safi", 31.6295, -7.9811), ("Tanger", "Tanger-Tétouan-Al Hoceïma", 35.7595, -5.8340),
          ("Mohammedia", "Casablanca-Settat", 33.6861, -7.3830), ("Benslimane", "Casablanca-Settat", 33.6122, -7.1211),
          ("Fès", "Fès-Meknès", 34.0181, -5.0078), ("Agadir", "Souss-Massa", 30.4278, -9.5981)]

# id, nom, categorie, prix MAD simule, contenant visible par la camera, poids matin, poids apres-midi
PRODUCTS = [("P001", "Espresso", "Café", 12.0, "cup", 20, 10), ("P002", "Café crème", "Café", 14.0, "cup", 20, 11),
            ("P003", "Cappuccino", "Café", 20.0, "cup", 10, 10), ("P004", "Café au lait", "Café", 15.0, "cup", 14, 8),
            ("P005", "Thé marocain", "Thé", 13.0, "cup", 12, 20), ("P006", "Jus d'orange", "Boisson froide", 18.0, "cup", 10, 12),
            ("P007", "Eau minérale", "Boisson froide", 8.0, "bottle", 5, 10), ("P008", "Soda", "Boisson froide", 15.0, "bottle", 2, 9),
            ("P009", "Chocolat chaud", "Boisson chaude", 19.0, "cup", 4, 5), ("P010", "Latte", "Café", 22.0, "cup", 5, 6)]

OPENING, CLOSING = 7, 23


def products() -> pd.DataFrame:
    return pd.DataFrame([p[:4] for p in PRODUCTS], columns=["product_id", "product_name", "category", "unit_price"])


def cafes(n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng([seed, 1])
    rows = []
    for i in range(n):
        city, region, lat, lon = CITIES[i % len(CITIES)]
        rows.append({"cafe_id": f"CAFE_{i + 1:03d}", "cafe_name": f"Café {city} {i // len(CITIES) + 1}", "city": city,
                     "region": region, "latitude": lat, "longitude": lon,
                     "opening_hour": OPENING, "closing_hour": CLOSING, "camera_id": f"CAM_{i + 1:03d}",
                     "scale": float(rng.uniform(0.75, 1.25))})
    df = pd.DataFrame(rows)
    df["scale"] /= df["scale"].mean()  # la moyenne de la chaine respecte le volume cible
    return df


def calendar(start: date, days: int) -> pd.DataFrame:
    rows = []
    for d in (start + timedelta(n) for n in range(days)):
        iso = d.isocalendar()
        rows.append({"date": d.isoformat(), "year": d.year, "month": d.month, "day": d.day, "iso_week": iso.week,
                     "day_of_week": iso.weekday, "is_weekend": iso.weekday >= 6})
    return pd.DataFrame(rows)
