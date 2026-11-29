import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(BASE, "config.json")
OUT = os.path.join(BASE, "data.json")
LAST = os.path.join(BASE, ".last")
URL = "https://www.teo.org.tr/nobetci-eczaneler"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36",
    "Referer": URL,
}
TZ = timezone(timedelta(hours=3))
DISTRICTS = {
    "Süleymanpaşa": "808", "Çerkezköy": "812", "Çorlu": "809", "Hayrabolu": "817",
    "Malkara": "820", "Muratlı": "816", "Marmara Ereğlisi": "818", "Saray": "814",
    "Şarköy": "815", "Yeniçiftlik": "821", "Kapaklı": "813", "Ergene": "819",
}
DEFAULT = {"tarih": "bugun", "ilce": "Çerkezköy", "baslangic": "08:00", "bitis": "23:59", "bildirim": True}
PHONE = re.compile(r"0\s*\(?\d{3}\)?\s*\d{3}[\s-]?\d{2}[\s-]?\d{2}")
NAME = re.compile(r"^([A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ ]*ECZANESİ)(?:\s*-\s*\d{2}\.\d{2}\.\d{4})?$")
STOP = ("Eczaneyi haritada", "Bu tanımlama", "TEKİRDAĞ ECZACI", "Haritada")
NOTE = re.compile(r"^Bugün .*?nöbetçidir\.?\s*")

def tr_upper(s):
    return s.replace("i", "İ").replace("ı", "I").upper()

def tr_title(s):
    s = s.replace("İ", "i").replace("I", "ı").lower()
    out = []
    for w in s.split():
        first = {"i": "İ", "ı": "I"}.get(w[0], w[0].upper())
        out.append(first + w[1:])
    return " ".join(out)

def fmt_phone(p):
    d = "".join(c for c in p if c.isdigit())
    return f"{d[:4]} {d[4:7]} {d[7:9]} {d[9:]}" if len(d) == 11 else p

def load_cfg():
    if os.path.exists(CFG):
        with open(CFG, encoding="utf-8") as f:
            return {**DEFAULT, **json.load(f)}
    return dict(DEFAULT)

def in_window(now, start, end):
    s = datetime.strptime(start, "%H:%M").time()
    e = datetime.strptime(end, "%H:%M").time()
    t = now.time()
    return s <= t <= e if s <= e else (t >= s or t <= e)

def resolve_date(v):
    today = datetime.now(TZ).date()
    if v == "bugun":
        return today.isoformat()
    if v == "yarin":
        return (today + timedelta(days=1)).isoformat()
    datetime.strptime(v, "%Y-%m-%d")
    return v

def parse(html, district):
    text = BeautifulSoup(html, "html.parser").get_text("\n", strip=True)
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.split("\n")]
    lines = [l for l in lines if l]

    blocks, cur = [], None
    for l in lines:
        m = NAME.match(l)
        if m:
            cur = {"name": m.group(1), "rest": []}
            blocks.append(cur)
        elif cur is not None:
            cur["rest"].append(l)

    items, seen = [], set()
    want = tr_upper(district)
    for b in blocks:
        rest = []
        for x in b["rest"]:
            if x.startswith(STOP):
                break
            rest.append(x)
        if not any(tr_upper(x) == want for x in rest):
            continue
        phone_line = next((x for x in rest if PHONE.search(x)), "")
        if not phone_line:
            continue
        digits = "".join(c for c in PHONE.search(phone_line).group(0) if c.isdigit())
        if digits in seen:
            continue
        seen.add(digits)
        addr = []
        for x in rest:
            if tr_upper(x) == want or PHONE.search(x) or x.startswith("TEL"):
                continue
            addr.append(NOTE.sub("", x))
        items.append({
            "name": tr_title(b["name"]),
            "address": " ".join(a for a in addr if a) + f" {district} / Tekirdağ",
            "phone": fmt_phone(digits),
        })
    return items

def fetch(date, district):
    r = requests.post(URL, data={"tarih1": date, "ilce": DISTRICTS[district], "gnr": "NÖBET GÖSTER"},
                      headers=HEADERS, timeout=20)
    print("TEO durum kodu:", r.status_code)
    r.raise_for_status()
    r.encoding = "utf-8"
    return parse(r.text, district)

def notify(title, body):
    try:
        subprocess.run(["termux-notification", "--id", "nobet", "--title", title, "--content", body], timeout=15)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        print("Bildirim gönderilemedi. Termux:API kurulu mu?")

def main():
    force = "--zorla" in sys.argv
    cfg = load_cfg()
    now = datetime.now(TZ)
    if not force and not in_window(now, cfg["baslangic"], cfg["bitis"]):
        print(f"Şu an {now:%H:%M}, çalışma aralığı {cfg['baslangic']}-{cfg['bitis']} dışında. Atlandı.")
        return

    date = resolve_date(cfg["tarih"])
    district = cfg["ilce"]
    items = fetch(date, district)
    if not items:
        print(f"{district} için {date} listesi bulunamadı. data.json değiştirilmedi.")
        return

    digest = hashlib.sha1(
        json.dumps([date, district, items], sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    old = open(LAST).read().strip() if os.path.exists(LAST) else ""
    if digest == old and os.path.exists(OUT):
        print("Liste değişmedi.")
        return

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({
            "updated": datetime.now(timezone.utc).isoformat(),
            "date": date,
            "district": district,
            "source": "teo.org.tr",
            "items": items,
        }, f, ensure_ascii=False, indent=2)
    with open(LAST, "w") as f:
        f.write(digest)

    print(f"{district} - {date}: {len(items)} eczane yazıldı.")
    for e in items:
        print(f"- {e['name']} | {e['phone']} | {e['address']}")

    if cfg.get("bildirim", True):
        body = "; ".join(f"{e['name']} {e['phone']}" for e in items)
        notify(f"Nöbetçi eczaneler - {district} {date}", body)

if __name__ == "__main__":
    main()
