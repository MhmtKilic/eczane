import json
import os
from datetime import datetime, timezone

import requests

LAT, LON = 41.2847, 28.0053  # Çerkezköy
URL = "https://api.open-meteo.com/v1/forecast"
WMO = {
    0: "Açık", 1: "Çoğunlukla açık", 2: "Parçalı bulutlu", 3: "Kapalı",
    45: "Sisli", 48: "Sisli",
    51: "Hafif çiseleme", 53: "Çiseleme", 55: "Yoğun çiseleme", 56: "Donan çiseleme", 57: "Donan çiseleme",
    61: "Hafif yağmur", 63: "Yağmurlu", 65: "Şiddetli yağmur", 66: "Donan yağmur", 67: "Donan yağmur",
    71: "Hafif kar", 73: "Karlı", 75: "Yoğun kar", 77: "Kar taneleri",
    80: "Hafif sağanak", 81: "Sağanak", 82: "Şiddetli sağanak",
    85: "Kar sağanağı", 86: "Yoğun kar sağanağı",
    95: "Gök gürültülü fırtına", 96: "Dolu ile fırtına", 99: "Dolu ile fırtına",
}

def txt(code):
    return WMO.get(int(code), "—")

params = {
    "latitude": LAT, "longitude": LON, "timezone": "Europe/Istanbul", "forecast_days": 7,
    "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
}
r = requests.get(URL, params=params, timeout=20)
r.raise_for_status()
j = r.json()
cur, daily = j["current"], j["daily"]

days = [
    {"date": d, "max": round(mx), "min": round(mn), "pop": pop, "text": txt(code)}
    for d, code, mx, mn, pop in zip(
        daily["time"], daily["weather_code"],
        daily["temperature_2m_max"], daily["temperature_2m_min"],
        daily["precipitation_probability_max"],
    )
]

out = {
    "updated": datetime.now(timezone.utc).isoformat(),
    "location": "Çerkezköy",
    "items": [
        {"label": "Sıcaklık", "value": f"{round(cur['temperature_2m'])}°C"},
        {"label": "Durum", "value": txt(cur["weather_code"])},
        {"label": "Rüzgar", "value": f"{round(cur['wind_speed_10m'])} km/s"},
        {"label": "Nem", "value": f"%{cur['relative_humidity_2m']}"},
    ],
    "series": [d["max"] for d in days],
    "daily": days,
}

os.makedirs("data/cards", exist_ok=True)
with open("data/cards/hava.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("Hava yazıldı:", out["items"][0]["value"], out["items"][1]["value"])
