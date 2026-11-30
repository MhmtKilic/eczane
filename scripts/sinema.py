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

CINEMAS = [
    {
        "name": "Çerkezköy Center Sinema",
        "address": "Gazi Mustafa Kemal Paşa Cad. Kadife Sk. Çerkezköy Center AVM No:1/47 Çerkezköy",
        "url": "https://boxofficeturkiye.com/sinema/cerkezkoy-center-sinema--349",
    },
    {
        "name": "Çerkezköy Lemar",
        "address": "İstasyon Mah. H.Uğraş Cad. No:6 Çerkezköy",
        "url": "https://boxofficeturkiye.com",
    },
]

DISTRICT_URL = "https://boxofficeturkiye.com/seanslar/sehir/tekirdag/cerkezkoy"
TIME_RE = re.compile(r"\b\d{2}:\d{2}\b")
FORMAT_RE = re.compile(r"Dijital|IMAX|3D|Dublaj|Altyaz|Türkçe|Orijinal", re.I)
GENRE_RE = re.compile(r"^(Aksiyon|Animasyon|Belgesel|Bilim Kurgu|Biyografi|Dram|Fantastik|Gerilim|Komedi|Korku|Macera|Müzikal|Romantik|Suç|Tarih|Aile|Savaş)(,|$)")


def make_session():
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8",
        }
    )
    s.get("https://boxofficeturkiye.com/", timeout=15)
    s.headers.update({"Referer": "https://boxofficeturkiye.com/"})
    return s


def target_dates(today):
    dates = [today]
    if today.weekday() < 5:
        sat = today + timedelta(days=5 - today.weekday())
        dates += [sat, sat + timedelta(days=1)]
    elif today.weekday() == 5:
        dates.append(today + timedelta(days=1))
    return dates


def parse_district(html):
    soup = BeautifulSoup(html, "html.parser")
    by_cinema = {"Çerkezköy Center Sinema": [], "Çerkezköy Lemar": []}
    cur_cinema = None
    cur_film = None

    for el in soup.find_all(["h3", "h5", "p", "div", "span", "a", "img"]):
        if el.name == "h3":
            txt = el.get_text(" ", strip=True)
            if not txt:
                continue
            if txt in by_cinema:
                cur_cinema = txt
                cur_film = None
                continue
            if cur_cinema:
                # Önceki filmi kaydet
                if cur_film and cur_film["times"]:
                    by_cinema[cur_cinema].append(cur_film)
                poster = ""
                img = el.find_previous("img")
                if img:
                    src = img.get("data-src") or img.get("src") or ""
                    if "poster" in src:
                        poster = src.replace("/110x157/", "/220x314/")
                cur_film = {
                    "film": txt,
                    "poster": poster,
                    "genre": "",
                    "version": "",
                    "times": [],
                }
        elif cur_cinema and cur_film and el.name in ("p", "div", "span"):
            # Sadece yaprak (doğrudan metin içeren) düğümleri oku
            if el.find(["div", "p", "h3"]):
                continue
            txt = el.get_text(" ", strip=True)
            if not txt or txt == cur_film["film"]:
                continue
            if "vizyona girecekler" in txt.lower():
                if cur_film and cur_film["times"]:
                    by_cinema[cur_cinema].append(cur_film)
                cur_cinema = None
                cur_film = None
                break
            if re.fullmatch(r"[\d:\s]+", txt) and TIME_RE.search(txt):
                for t in TIME_RE.findall(txt):
                    if t not in cur_film["times"]:
                        cur_film["times"].append(t)
            elif FORMAT_RE.search(txt) and not cur_film["version"] and len(txt) < 60:
                cur_film["version"] = txt
            elif GENRE_RE.match(txt) and not cur_film["genre"] and len(txt) < 60:
                cur_film["genre"] = txt

    if cur_cinema and cur_film and cur_film["times"]:
        by_cinema[cur_cinema].append(cur_film)

    return by_cinema


def main():
    today = datetime.now(TZ).date()
    dates = target_dates(today)
    print("Çekilecek günler:", [d.isoformat() for d in dates])
    sess = make_session()

    all_sessions = {c["name"]: [] for c in CINEMAS}

    for day in dates:
        url = f"{DISTRICT_URL}?d={day.strftime('%Y%m%d')}"
        try:
            r = sess.get(url, timeout=20)
            r.raise_for_status()
            r.encoding = "utf-8"
            parsed = parse_district(r.text)
            for cname, films in parsed.items():
                print(f"  {cname} {day.isoformat()}: {len(films)} film")
                all_sessions[cname] += [{**f, "date": day.isoformat()} for f in films]
        except Exception as e:
            print(f"  Hata ({day}): {e}")
        time.sleep(2)

    cinemas_out = []
    for c in CINEMAS:
        cinemas_out.append(
            {
                "name": c["name"],
                "address": c["address"],
                "source": "boxofficeturkiye.com",
                "sessions": all_sessions[c["name"]],
            }
        )

    if not any(c["sessions"] for c in cinemas_out):
        raise SystemExit("Seans alınamadı, eski veri korundu.")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(
            {
                "updated": datetime.now(timezone.utc).isoformat(),
                "dates": [d.isoformat() for d in dates],
                "cinemas": cinemas_out,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
    print("Yazıldı:", OUT)


if __name__ == "__main__":
    main()
