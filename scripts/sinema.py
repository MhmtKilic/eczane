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
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    "Accept-Language": "tr-TR,tr;q=0.9",
}
CINEMAS = [
    {
        "name": "Çerkezköy Center Sinema",
        "address": "Gazi Mustafa Kemal Paşa Cad. Kadife Sk. Çerkezköy Center AVM No:1/47 Çerkezköy",
        "url": "https://boxofficeturkiye.com",
    },
]
TIMES = re.compile(r"^\d{2}:\d{2}( \d{2}:\d{2})*$")
FORMAT = re.compile(r"Dijital|IMAX|3D|Dublaj|Altyaz|Türkçe|Orijinal", re.I)
GENRE = re.compile(r"^(Aksiyon|Animasyon|Belgesel|Bilim Kurgu|Biyografi|Dram|Fantastik|Gerilim|Komedi|Korku|Macera|Müzikal|Romantik|Suç|Tarih|Aile|Savaş)(,|$)")


def target_dates(today):
    dates = [today]
    if today.weekday() < 5:
        sat = today + timedelta(days=5 - today.weekday())
        dates += [sat, sat + timedelta(days=1)]
    elif today.weekday() == 5:
        dates.append(today + timedelta(days=1))
    return dates


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    meta = {}
    for h in soup.select("h3"):
        a = h.find("a", href=re.compile(r"/film/"))
        t = (a or h).get_text(" ", strip=True)
        if not t or t in meta:
            continue
        poster = ""
        img = h.find_previous("img")
        if img:
            src = img.get("data-src") or img.get("src") or ""
            if "poster" in src:
                poster = src.replace("/110x157/", "/220x314/")
        meta[t] = {"poster": poster, "genre": "", "version": "", "times": set()}

    lines = [l.strip() for l in soup.get_text("\n", strip=True).split("\n") if l.strip()]
    cur = None
    for l in lines:
        if l in meta:
            cur = l
            continue
        if cur is None:
            continue
        if l.lower().startswith("vizyona girecekler"):
            break
        if TIMES.match(l):
            meta[cur]["times"].update(l.split())
        elif FORMAT.search(l) and not meta[cur]["version"]:
            meta[cur]["version"] = l
        elif GENRE.match(l) and not meta[cur]["genre"]:
            meta[cur]["genre"] = l

    return [
        {
            "film": f,
            "poster": v["poster"],
            "genre": v["genre"],
            "version": v["version"],
            "times": sorted(v["times"]),
        }
        for f, v in meta.items()
        if v["times"]
    ]


def main():
    today = datetime.now(TZ).date()
    dates = target_dates(today)
    print("Çekilecek günler:", [d.isoformat() for d in dates])
    cinemas = []
    for c in CINEMAS:
        sessions = []
        for day in dates:
            url = f"{c['url']}?d={day.strftime('%Y%m%d')}"
            try:
                r = requests.get(url, headers=HEADERS, timeout=20)
                r.raise_for_status()
                r.encoding = "utf-8"
                films = parse(r.text)
            except Exception as e:
                print(f"  Hata ({day}): {e}")
                films = []
            print(f"  {c['name']} {day.isoformat()}: {len(films)} film")
            sessions += [{**f, "date": day.isoformat()} for f in films]
            time.sleep(2)
        cinemas.append(
            {
                "name": c["name"],
                "address": c["address"],
                "source": "boxofficeturkiye.com",
                "sessions": sessions,
            }
        )
    if not any(c["sessions"] for c in cinemas):
        raise SystemExit("Seans alınamadı, eski veri korundu.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(
            {
                "updated": datetime.now(timezone.utc).isoformat(),
                "dates": [d.isoformat() for d in dates],
                "cinemas": cinemas,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
    print("Yazıldı:", OUT)


if __name__ == "__main__":
    main()
