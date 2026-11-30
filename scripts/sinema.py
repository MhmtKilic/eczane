import html as html_lib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from curl_cffi import requests

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "cards", "sinema.json")
POSTER_DIR = os.path.join(BASE, "data", "cards", "posters")
TZ = timezone(timedelta(hours=3))

CINEMAS = [
    {
        "name": "Çerkezköy Center Sinema",
        "address": "Gazi Mustafa Kemal Paşa Cad. Kadife Sk. Çerkezköy Center AVM No:1/47 Çerkezköy",
    },
    {
        "name": "Çerkezköy Lemar",
        "address": "İstasyon Mah. H.Uğraş Cad. No:6 Çerkezköy",
    },
]

DISTRICT_URL = "https://boxofficeturkiye.com"
TIME_RE = re.compile(r"\b\d{2}:\d{2}\b")
FORMAT_RE = re.compile(r"Dijital|IMAX|3D|Dublaj|Altyaz|Türkçe|Orijinal", re.I)
GENRE_RE = re.compile(r"^(Aksiyon|Animasyon|Belgesel|Bilim Kurgu|Biyografi|Dram|Fantastik|Gerilim|Komedi|Korku|Macera|Müzikal|Romantik|Suç|Tarih|Aile|Savaş)(,|$)")


def download_poster(sess, remote_url):
    if not remote_url:
        return ""
    if remote_url.startswith("data/cards/posters/"):
        fname = os.path.basename(remote_url)
        m = re.match(r"(\d+)-", fname)
        if not m:
            return remote_url
        mid = m.group(1)
        remote_url = f"https://boxofficeturkiye.com{mid[-2:]}/{fname}"

    os.makedirs(POSTER_DIR, exist_ok=True)
    fname = os.path.basename(urlparse(remote_url).path)
    if not fname:
        return ""
    local_path = os.path.join(POSTER_DIR, fname)
    rel_path = f"data/cards/posters/{fname}"
    if os.path.exists(local_path) and os.path.getsize(local_path) > 10000:
        return rel_path

    candidates = [
        re.sub(r"/poster/\d+x\d+/", "/poster/300x429/", remote_url),
        re.sub(r"/poster/\d+x\d+/", "/poster/250x357/", remote_url),
        re.sub(r"/poster/\d+x\d+/", "/poster/220x314/", remote_url),
        remote_url,
    ]
    for cand in dict.fromkeys(candidates):
        try:
            r = sess.get(cand, impersonate="chrome", headers={"Referer": "https://boxofficeturkiye.com"}, timeout=15)
            if r.status_code == 200 and len(r.content) > 500:
                with open(local_path, "wb") as f:
                    f.write(r.content)
                print(f"  Afiş indirildi ({len(r.content)//1024} KB): {fname}")
                return rel_path
        except Exception:
            continue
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
            except OSError:
                pass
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


def parse_district(raw_html, sess):
    decoded = html_lib.unescape(raw_html)
    soup = BeautifulSoup(decoded, "html.parser")
    by_cinema = {"Çerkezköy Center Sinema": [], "Çerkezköy Lemar": []}

    poster_map = {}
    h3_titles = set()
    for h in soup.select("h3"):
        t = h.get_text(" ", strip=True)
        if not t or t in by_cinema:
            continue
        h3_titles.add(t)
        if t not in poster_map:
            img = h.find_previous("img")
            if img:
                src = img.get("data-src") or img.get("src") or ""
                if "poster" in src:
                    poster_map[t] = download_poster(sess, src)

    lines = [l.strip() for l in soup.get_text("\n", strip=True).split("\n") if l.strip()]
    cur_cinema = None
    cur_film = None

    for l in lines:
        if "vizyona girecekler" in l.lower():
            break
        if l in by_cinema:
            if cur_cinema and cur_film and cur_film["times"]:
                by_cinema[cur_cinema].append(cur_film)
            cur_cinema = l
            cur_film = None
            continue
        if cur_cinema is None:
            continue
        if l in h3_titles:
            if cur_film and cur_film["times"]:
                by_cinema[cur_cinema].append(cur_film)
            cur_film = {
                "film": l,
                "poster": poster_map.get(l, ""),
                "genre": "",
                "version": "",
                "times": [],
            }
            continue
        if cur_film is None:
            continue
        if re.fullmatch(r"[\d:\s]+", l) and TIME_RE.search(l):
            for t in TIME_RE.findall(l):
                if t not in cur_film["times"]:
                    cur_film["times"].append(t)
        elif FORMAT_RE.search(l) and not cur_film["version"] and len(l) < 60:
            cur_film["version"] = l
        elif GENRE_RE.match(l) and not cur_film["genre"] and len(l) < 60:
            cur_film["genre"] = l

    if cur_cinema and cur_film and cur_film["times"]:
        by_cinema[cur_cinema].append(cur_film)

    return by_cinema


def fetch_html(sess, url):
    # Önce parametresiz ilçe sayfasını çağırıp çerez oturt, sonra hedef URL'ye git
    sess.get(DISTRICT_URL, impersonate="chrome", headers={"Referer": "https://boxofficeturkiye.comseanslar"}, timeout=20)
    r = sess.get(url, impersonate="chrome", headers={"Referer": DISTRICT_URL}, timeout=20)
    r.raise_for_status()
    r.encoding = "utf-8"
    return r.text


def main():
    today = datetime.now(TZ).date()
    dates = target_dates(today)
    print("Çekilecek günler:", [d.isoformat() for d in dates])
    sess = requests.Session()

    all_sessions = {c["name"]: [] for c in CINEMAS}

    for day in dates:
        url = DISTRICT_URL if day == today else f"{DISTRICT_URL}?d={day.strftime('%Y%m%d')}"
        try:
            raw = fetch_html(sess, url)
            parsed = parse_district(raw, sess)
            for cname in all_sessions:
                films = parsed.get(cname, [])
                print(f"  {cname} {day.isoformat()}: {len(films)} film")
                all_sessions[cname] += [{**f, "date": day.isoformat()} for f in films]
        except Exception as e:
            print(f"  Hata ({day}): {e}")
        time.sleep(2)

    if any(all_sessions.values()):
        cinemas_out = [
            {
                "name": c["name"],
                "address": c["address"],
                "source": "boxofficeturkiye.com",
                "sessions": all_sessions[c["name"]],
            }
            for c in CINEMAS
        ]
    elif os.path.exists(OUT):
        print("Canlı sayfa yönlendirdi, mevcut sinema.json içindeki afişler 300x429'a yükseltiliyor...")
        old = json.load(open(OUT, encoding="utf-8"))
        cinemas_out = old.get("cinemas", [])
        for c in cinemas_out:
            for s in c.get("sessions", []):
                if s.get("poster"):
                    s["poster"] = download_poster(sess, s["poster"])
    else:
        raise SystemExit("Seans alınamadı.")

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
