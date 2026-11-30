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
CINEMAS = [
    {"name": "Çerkezköy Center Sinema",
     "address": "Gazi Mustafa Kemal Paşa Cad. Kadife Sk. Çerkezköy Center AVM No:1/47 Çerkezköy",
     "url": "https://boxofficeturkiye.com/sinema/cerkezkoy-center-sinema--349"},
]
TIMES = re.compile(r"^\d{2}:\d{2}( \d{2}:\d{2})*$")
FORMAT = re.compile(r"Dijital|IMAX|3D|Dublaj|Altyaz|Türkçe|Orijinal", re.I)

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
    titles = []
    for h in soup.select("h3"):
        a = h.find("a", href=re.compile(r"/film/"))
        if a:
            t = a.get_text(" ", strip=True)
            if t and t not in titles:
                titles.append(t)
    lines = [l.strip() for l in soup.get_text("\n", strip=True).split("\n") if l.strip()]
    sessions = {}
    cur = None
    for l in lines:
        if l in titles:
            cur = l
            sessions.setdefault(cur, {"version": "", "times": set()})
            continue
        if cur is None:
            continue
        if TIMES.match(l):
            sessions[cur]["times"].update(l.split())
        elif FORMAT.search(l) and not sessions[cur]["version"]:
            sessions[cur]["version"] = l
    return [
        {"film": f, "version": v["version"], "times": sorted(v["times"])}
        for f, v in sessions.items() if v["times"]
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
            for f in films:
                print(f"    - {f['film']} [{f['version']}] {', '.join(f['times'])}")
            sessions += [{**f, "date": day.isoformat()} for f in films]
            time.sleep(3)
        cinemas.append({"name": c["name"], "address": c["address"],
                        "source": "boxofficeturkiye.com", "sessions": sessions})

    if not any(c["sessions"] for c in cinemas):
        raise SystemExit("Seans alınamadı, eski veri korundu.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now(timezone.utc).isoformat(),
                   "dates": [d.isoformat() for d in dates], "cinemas": cinemas},
                  f, ensure_ascii=False, indent=2)
    print("Yazıldı:", OUT)

if __name__ == "__main__":
    main()
