import json
import re
import sys
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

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
PHONE = re.compile(r"0\s*\(?\d{3}\)?\s*\d{3}[\s-]?\d{2}[\s-]?\d{2}")
NAME = re.compile(r"^([A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ ]*ECZANESİ)(?:\s*-\s*\d{2}\.\d{2}\.\d{4})?$")
STOP = ("Eczaneyi haritada", "Bu tanımlama", "TEKİRDAĞ ECZACI", "Haritada")
NOTE = re.compile(r"^Bugün .*? nöbetçidir\.?\s*")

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
    for b in blocks:
        rest = []
        for x in b["rest"]:
            if x.startswith(STOP):
                break
            rest.append(x)
        if district.upper() not in rest:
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
            if x.upper() == district.upper() or PHONE.search(x) or x.startswith("TEL") or NOTE.match(x):
                continue
            addr.append(NOTE.sub("", x))
        items.append({
            "name": tr_title(b["name"]),
            "address": " ".join(a for a in addr if a) + f" {district} / Tekirdağ",
            "phone": fmt_phone(digits),
        })
    return items

def ask_date():
    today = datetime.now(TZ).date()
    s = input(f"Tarih (YYYY-AA-GG, boş = bugün {today}, 'y' = yarın): ").strip()
    if not s:
        return today.isoformat()
    if s.lower() == "y":
        return (today + timedelta(days=1)).isoformat()
    datetime.strptime(s, "%Y-%m-%d")
    return s

def ask_district():
    names = list(DISTRICTS)
    for i, n in enumerate(names, 1):
        print(f"{i:2}. {n}")
    s = input("İlçe numarası (boş = Çerkezköy): ").strip()
    if not s:
        return "Çerkezköy"
    return names[int(s) - 1]

if len(sys.argv) == 3:
    date, district = sys.argv[1], sys.argv[2]
else:
    date = ask_date()
    district = ask_district()

if district not in DISTRICTS:
    raise SystemExit(f"Bilinmeyen ilçe: {district}. Seçenekler: {', '.join(DISTRICTS)}")
datetime.strptime(date, "%Y-%m-%d")

r = requests.post(URL, data={"tarih1": date, "ilce": DISTRICTS[district], "gnr": "NÖBET GÖSTER"},
                  headers=HEADERS, timeout=20)
print("TEO durum kodu:", r.status_code)
r.raise_for_status()
r.encoding = "utf-8"

items = parse(r.text, district)
if not items:
    raise SystemExit(f"{district} için {date} tarihinde liste bulunamadı. data.json değiştirilmedi.")

with open("data.json", "w", encoding="utf-8") as f:
    json.dump({
        "updated": datetime.now(timezone.utc).isoformat(),
        "date": date,
        "district": district,
        "source": "teo.org.tr (NÖBET GÖSTER)",
        "items": items,
    }, f, ensure_ascii=False, indent=2)

print(f"{district} - {date}: {len(items)} eczane yazıldı.")
for e in items:
    print(f"- {e['name']} | {e['phone']} | {e['address']}")
