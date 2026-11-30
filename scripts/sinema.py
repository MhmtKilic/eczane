import json
import os
import re
import time
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "cards", "sinema.json")
TZ = timezone(timedelta(hours=3))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; kisisel-panel/1.0; seans listesi, gunde bir kez)",
    "Accept-Language": "tr-TR,tr;q=0.9",
}
SALONS = [
    {"name": "Çerkezköy Lemar", "address": "İstasyon Mah. H.Uğraş Cad. No:6 Çerkezköy",
     "url": "https://www.beyazperde.com/sinemalar/sinema-T0350/"},
    {"name": "Cerkezkoy Center Sinema", "address": "Cerkezkoy Center AVM No:1/47 Çerkezköy",
     "url": "https://www.beyazperde.com/sinemalar/sinema-G05JX/"},
    {"name": "Çorlu Trend Arena Cinemarine", "address": "Çorlu",
     "url": "https://www.beyazperde.com/sinemalar/sinema-T0597/"},
]
VERSION = re.compile(r"^Türkçe( Dublajlı| Altyazılı)?$|^Orijinal( Dil)?( Altyazılı)?$", re.I)
TIME = re.compile(r"^\d{2}:\d{2}$")

def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    sessions = {}
    cur_film, cur_ver, last_anchor = None, "", None
    for node in soup.find_all(string=True):
        t = node.strip()
        if not t:
            continue
        a = node.find_parent("a", href=re.compile(r"^/filmler/"))
        if a is not None:
            if a is last_anchor:
                continue
            last_anchor = a
            title = a.get_text(" ", strip=True)
            if title and title != cur_film:
                cur_film, cur_ver = title, ""
            continue
        if VERSION.match(t):
            cur_ver = t
        elif TIME.match(t) and cur_film:
            key = (cur_film, cur_ver or "Türkçe")
            sessions.setdefault(key, set()).add(t)
    return [
        {"film": film, "version": ver, "times": sorted(times)}
        for (film, ver), times in sorted(sessions.items())
    ]

def main():
    today = datetime.now(TZ).date().isoformat()
    cinemas = []
    for s in SALONS:
        try:
            r = requests.get(s["url"], headers=HEADERS, timeout=20)
            r.raise_for_status()
            r.encoding = "utf-8"
            films = parse(r.text)
        except Exception as e:
            print(f"Hata ({s['name']}): {e}")
            films = []
        print(f"{s['name']}: {len(films)} film")
        for f in films:
            print(f"  - {f['film']} [{f['version']}] {', '.join(f['times'])}")
        cinemas.append({
            "name": s["name"],
            "address": s["address"],
            "source": "beyazperde.com",
            "sessions": [{**f, "date": today} for f in films],
        })
        time.sleep(3)

    if not any(c["sessions"] for c in cinemas):
        raise SystemExit("Hiç seans alınamadı, eski veri korundu.")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({
            "updated": datetime.now(timezone.utc).isoformat(),
            "date": today,
            "cinemas": cinemas,
        }, f, ensure_ascii=False, indent=2)
    print("Yazıldı:", OUT)

if __name__ == "__main__":
    main()
