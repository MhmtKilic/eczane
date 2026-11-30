import html as html_lib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from curl_cffi import requests

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "cards", "sinema.json")
POSTER_DIR = os.path.join(BASE, "data", "cards", "posters")
TZ = timezone(timedelta(hours=3))
SITE = "https://boxofficeturkiye.com"

CINEMAS = [
    {"name": "Çerkezköy Center Sinema", "address": "Gazi Mustafa Kemal Paşa Cad. Kadife Sk. Çerkezköy Center AVM No:1/47 Çerkezköy"},
    {"name": "Çerkezköy Lemar", "address": "İstasyon Mah. H.Uğraş Cad. No:6 Çerkezköy"},
]

DISTRICT_URL = SITE + "/seanslar/sehir/tekirdag/cerkezkoy"
TIME_RE = re.compile(r"\b\d{2}:\d{2}\b")
FORMAT_RE = re.compile(r"Dijital|IMAX|3D|Dublaj|Altyaz|Türkçe|Orijinal", re.I)
GENRE_RE = re.compile(r"^(Aksiyon|Animasyon|Belgesel|Bilim Kurgu|Biyografi|Dram|Fantastik|Gerilim|Komedi|Korku|Macera|Müzikal|Romantik|Suç|Tarih|Aile|Savaş)(,|$)")
DUR_RE = re.compile(r"^\d+s(\s*\d+dk)?$|^\d+dk$")
YEAR_RE = re.compile(r"^(19|20)\d{2}$")
RATE_RE = re.compile(r"^\d{1,2}\.\d$")


def download_poster(sess, remote_url):
    if not remote_url:
        return ""
    os.makedirs(POSTER_DIR, exist_ok=True)
    fname = os.path.basename(urlparse(remote_url).path)
    if not fname:
        return ""
    local_path = os.path.join(POSTER_DIR, fname)
    rel_path = f"data/cards/posters/{fname}"
    if os.path.exists(local_path) and os.path.getsize(local_path) > 10000:
        return rel_path
    for size in ("300x429", "250x357", "220x314", "110x157"):
        cand = re.sub(r"/poster/\d+x\d+/", f"/poster/{size}/", remote_url)
        try:
            r = sess.get(cand, impersonate="chrome", headers={"Referer": SITE + "/"}, timeout=15)
            if r.status_code == 200 and len(r.content) > 500:
                with open(local_path, "wb") as f:
                    f.write(r.content)
                return rel_path
        except Exception:
            continue
    return ""


def cleanup_posters(cinemas_out):
    if not os.path.isdir(POSTER_DIR):
        return
    active = {os.path.basename(s["poster"]) for c in cinemas_out for s in c.get("sessions", []) if s.get("poster")}
    for fname in os.listdir(POSTER_DIR):
        if fname not in active:
            try:
                os.remove(os.path.join(POSTER_DIR, fname))
            except OSError:
                pass


def target_dates(today):
    dates = [today]
    if today.weekday() < 5:
        sat = today + timedelta(days=5 - today.weekday())
        dates += [sat, sat + timedelta(days=1)]
    elif today.weekday() == 5:
        dates.append(today + timedelta(days=1))
    return dates


def fetch_film_details(sess, film_url, title):
    info = {
        "url": film_url, "original_title": "", "year": "", "duration": "",
        "director": "", "cast": [], "release_date": "", "country": "",
        "distributor": "", "importer": "", "rating": "", "summary": "",
        "trailer_id": "", "gallery": []
    }
    if not film_url:
        return info
    try:
        r = sess.get(film_url, impersonate="chrome", headers={"Referer": DISTRICT_URL}, timeout=20)
        r.raise_for_status()
        r.encoding = "utf-8"
        raw = html_lib.unescape(r.text)
        soup = BeautifulSoup(raw, "html.parser")

        # 1. Fragman ID (/fragmanlar alt sayfasindan)
        try:
            fr = sess.get(film_url.rstrip("/") + "/fragmanlar", impersonate="chrome", headers={"Referer": film_url}, timeout=15)
            if fr.status_code == 200:
                yt_m = re.search(r"youtube\.com/embed/([A-Za-z0-9_-]{11})", fr.text)
                if yt_m:
                    info["trailer_id"] = yt_m.group(1)
        except Exception:
            pass

        # 2. Galeri (/foto-galeri alt sayfasindan yuksek cozunurluklu backdrop gorselleri)
        gallery = []
        try:
            gr = sess.get(film_url.rstrip("/") + "/foto-galeri", impersonate="chrome", headers={"Referer": film_url}, timeout=15)
            if gr.status_code == 200:
                gsoup = BeautifulSoup(html_lib.unescape(gr.text), "html.parser")
                for img in gsoup.select("img"):
                    src = img.get("data-src") or img.get("src") or ""
                    if "static.boxofficeturkiye.com/movie/" in src and "/poster/" not in src:
                        hq = re.sub(r"/backdrop/\d+/", "/backdrop/1000/", src)
                        hq = re.sub(r"/\d+x\d+/", "/800x450/", hq)
                        if hq not in gallery:
                            gallery.append(hq)
        except Exception:
            pass
        info["gallery"] = gallery[:10]

        lines = [x.strip() for x in soup.get_text("\n", strip=True).split("\n") if x.strip()]
        for i, l in enumerate(lines):
            if l == title and i + 1 < len(lines) and not info["original_title"]:
                nxt = lines[i + 1]
                if (
                    not YEAR_RE.match(nxt)
                    and not DUR_RE.match(nxt)
                    and not nxt.lower().startswith("filmin ")
                    and nxt.lower() not in ("genel bakış", "box office", "fragmanlar", "foto galeri", "afişler", "haberler")
                    and len(nxt) < 75
                ):
                    info["original_title"] = nxt
            elif YEAR_RE.match(l) and not info["year"] and i > 20:
                info["year"] = l
            elif DUR_RE.match(l) and not info["duration"]:
                info["duration"] = l
            elif l == "Yönetmen" and i + 1 < len(lines) and not info["director"]:
                info["director"] = lines[i + 1]
            elif l == "Vizyon Tarihi" and i + 1 < len(lines) and not info["release_date"]:
                info["release_date"] = lines[i + 1]
            elif l == "Ülke" and i + 1 < len(lines) and not info["country"]:
                info["country"] = lines[i + 1]
            elif l == "Sinema Dağıtım" and i + 1 < len(lines) and not info["distributor"]:
                info["distributor"] = lines[i + 1]
            elif l == "İthalatçı" and i + 1 < len(lines) and not info["importer"]:
                info["importer"] = lines[i + 1]
            elif RATE_RE.match(l) and not info["rating"] and 35 < i < 95:
                info["rating"] = l
            elif l == "Filmin Konusu":
                for j in range(i + 1, min(i + 6, len(lines))):
                    cand = lines[j]
                    if cand.startswith("&") or GENRE_RE.match(cand) or cand.startswith("Filmin Oyuncu"):
                        continue
                    if len(cand) > 25:
                        info["summary"] = cand
                        break
        cast_list = []
        for idx, l in enumerate(lines):
            if l == "Oyuncular":
                for k in range(idx + 1, min(idx + 25, len(lines))):
                    item = lines[k]
                    if item == ",":
                        continue
                    if item in ("Vizyon Tarihi", "Yönetmen", "Yapımcı", "Senarist", "Müzik", "Görüntü Yönetmeni", "Kurgu", "en son haberler"):
                        break
                    if item not in cast_list and len(item) < 45:
                        cast_list.append(item)
                if len(cast_list) >= 3:
                    break
        info["cast"] = cast_list[:10]
        print(f"  Detay: {title} | Orijinal: {info['original_title']} | Fragman: {info['trailer_id']} | Galeri: {len(info['gallery'])}")
    except Exception as e:
        print(f"  Detay hatası ({title}): {e}")
    return info


def parse_district(raw_html, sess):
    soup = BeautifulSoup(html_lib.unescape(raw_html), "html.parser")
    by_cinema = {"Çerkezköy Center Sinema": [], "Çerkezköy Lemar": []}
    poster_map, url_map, h3_titles = {}, {}, set()
    for h in soup.select("h3"):
        t = h.get_text(" ", strip=True)
        if not t or t in by_cinema:
            continue
        h3_titles.add(t)
        a = h.find("a", href=True) or h.find_parent("a", href=True) or h.find_previous("a", href=re.compile(r"/film/"))
        if a and "/film/" in a.get("href", "") and t not in url_map:
            url_map[t] = urljoin(SITE, a["href"])
        if t not in poster_map:
            img = h.find_previous("img")
            if img:
                src = img.get("data-src") or img.get("src") or ""
                if "poster" in src:
                    poster_map[t] = download_poster(sess, src)
    lines = [l.strip() for l in soup.get_text("\n", strip=True).split("\n") if l.strip()]
    cur_cinema, cur_film = None, None
    for l in lines:
        if "vizyona girecekler" in l.lower():
            break
        if l in by_cinema:
            if cur_cinema and cur_film and cur_film["times"]:
                by_cinema[cur_cinema].append(cur_film)
            cur_cinema, cur_film = l, None
            continue
        if cur_cinema is None:
            continue
        if l in h3_titles:
            if cur_film and cur_film["times"]:
                by_cinema[cur_cinema].append(cur_film)
            cur_film = {"film": l, "url": url_map.get(l, ""), "poster": poster_map.get(l, ""), "genre": "", "version": "", "times": []}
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


def main():
    today = datetime.now(TZ).date()
    dates = target_dates(today)
    sess = requests.Session()
    all_sessions = {c["name"]: [] for c in CINEMAS}
    for day in dates:
        url = f"{DISTRICT_URL}?d={day.strftime('%Y%m%d')}"
        try:
            r = sess.get(url, impersonate="chrome", timeout=20)
            r.raise_for_status()
            r.encoding = "utf-8"
            parsed = parse_district(r.text, sess)
            for cname in all_sessions:
                films = parsed.get(cname, [])
                print(f"  {cname} {day.isoformat()}: {len(films)} film")
                all_sessions[cname] += [{**f, "date": day.isoformat()} for f in films]
        except Exception as e:
            print(f"  Hata ({day}): {e}")
        time.sleep(2)
    if not any(all_sessions.values()):
        raise SystemExit("Seans alınamadı, eski veri korundu.")
    details_cache = {}
    for sess_list in all_sessions.values():
        for s in sess_list:
            if s["film"] not in details_cache:
                details_cache[s["film"]] = fetch_film_details(sess, s.get("url", ""), s["film"])
                time.sleep(1.5)
            s.update(details_cache[s["film"]])
    cinemas_out = [{"name": c["name"], "address": c["address"], "source": "boxofficeturkiye.com", "sessions": all_sessions[c["name"]]} for c in CINEMAS]
    cleanup_posters(cinemas_out)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now(timezone.utc).isoformat(), "dates": [d.isoformat() for d in dates], "cinemas": cinemas_out}, f, ensure_ascii=False, indent=2)
    print("Yazıldı:", OUT)


if __name__ == "__main__":
    main()
