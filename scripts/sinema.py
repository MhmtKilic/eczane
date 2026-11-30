import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "cards", "sinema.json")
POSTER_DIR = os.path.join(BASE, "data", "cards", "posters")
TZ = timezone(timedelta(hours=3))

CINEMAS = [
    {
        "name": "Çerkezköy Center Sinema",
        "address": "Gazi Mustafa Kemal Paşa Cad. Kadife Sk. Çerkezköy Center AVM No:1/47 Çerkezköy",
        "url": "https://boxofficeturkiye.com",
    },
    {
        "name": "Çerkezköy Lemar",
        "address": "İstasyon Mah. H.Uğraş Cad. No:6 Çerkezköy",
        "url": "https://boxofficeturkiye.com",
    },
]

DISTRICT_URL = "https://boxofficeturkiye.com"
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
    s.get("https://boxofficeturkiye.com", timeout=15)
    s.headers.update({"Referer": "https://boxofficeturkiye.com"})
    return s


def download_poster(sess, remote_url):
    if not remote_url:
        return ""
    os.makedirs(POSTER_DIR, exist_ok=True)
    fname = os.path.basename(urlparse(remote_url).path)
    if not fname:
        return ""
    local_path = os.path.join(POSTER_DIR, fname)
    rel_path = f"data/cards/posters/{fname}"
    if os.path.exists(local_path) and os.path.getsize(local_path) > 500:
        return rel_path
    try:
        r = sess.get(remote_url, timeout=15)
        if r.status_code == 200 and len(r.content) > 500:
            with open(local_path, "wb") as f:
                f.write(r.content)
            return rel_path
    except Exception as e:
        print(f"  Afiş indirilemedi ({fname}): {e}")
    return ""


def cleanup_posters(cinemas_out):
    if not os.path.isdir(POSTER_DIR):
        return
    active_files = set()
    for c in cinemas_out:
        for s in c.get("sessions", []):
            p = s.get("poster", "")
            if p:
                active_files.add(os.path.basename(p))
    removed = 0
    for fname in os.listdir(POSTER_DIR):
        if fname not in active_files:
            try:
                os.remove(os.path.join(POSTER_DIR, fname))
                removed += 1
            except OSError as e:
                print(f"  Eski afiş silinemedi ({fname}): {e}")
    if removed:
        print(f"Temizlenen eski afiş sayısı: {removed}")


def target_dates(today):
    dates = [today]
    if today.weekday() < 5:
        sat = today + timedelta(days=5 - today.weekday())
        dates += [sat, sat + timedelta(days=1)]
    elif today.weekday() == 5:
        dates.append(today + timedelta(days=1))
    return dates


def parse_district(html, sess):
    soup = BeautifulSoup(html, "html.parser")
    by_cinema = {"Çerkezköy Center Sinema": [], "Çerkezköy Lemar": []}
    cur_cinema = None
    cur_film = None

    for el in soup.find_all(["h3", "p", "div", "span"]):
        if el.name == "h3":
            txt = el.get_text(" ", strip=True)
            if not txt:
                continue
            if txt in by_cinema:
                if cur_cinema and cur_film and cur_film["times"]:
                    by_cinema[cur_cinema].append(cur_film)
                cur_cinema = txt
                cur_film = None
                continue
            if cur_cinema:
                if cur_film and cur_film["times"]:
                    by_cinema[cur_cinema].append(cur_film)
                poster = ""
                img = el.find_previous("img")
                if img:
                    src = img.get("data-src") or img.get("src") or ""
                    if "poster" in src:
                        poster = download_poster(sess, src)
                cur_film = {
                    "film": txt,
                    "poster": poster,
                    "genre": "",
                    "version": "",
                    "times": [],
                }
        elif cur_cinema and cur_film and el.name in ("p", "div", "span"):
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
            parsed = parse_district(r.text, sess)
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

    cleanup_posters(cinemas_out)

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
