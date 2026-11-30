import json
import os
import re
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from curl_cffi import requests

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "cards", "piyasa.json")

ALTIN_MAP = [
    ("gram-altin", "GRA", "Gram Altın"),
    ("ceyrek-altin", "CEYREKALTIN", "Çeyrek Altın"),
    ("yarim-altin", "YARIMALTIN", "Yarım Altın"),
    ("tam-altin", "TAMALTIN", "Tam Altın"),
    ("cumhuriyet-altini", "CUMHURIYETALTINI", "Cumhuriyet Altını"),
    ("ata-altin", "ATAALTIN", "Ata Altın"),
    ("ons", "ONS", "Ons Altın ($)"),
    ("gumus", "GUMUS", "Gümüş (Gram)"),
]

DOVIZ_MAP = [
    ("amerikan-dolari", "USD", "ABD Doları"),
    ("euro", "EUR", "Euro"),
    ("ingiliz-sterlini", "GBP", "İngiliz Sterlini"),
    ("isvicre-frangi", "CHF", "İsviçre Frangı"),
    ("suudi-arabistan-riyali", "SAR", "Suudi Riyali"),
]


def parse_tr(s):
    if not s:
        return None
    s = re.sub(r"[^\d,.-]", "", s)
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def scrape_table(sess, url, mapping, group):
    r = sess.get(url, impersonate="chrome", timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    by_slug = {}
    for tr in soup.select("table tr"):
        a = tr.find("a", href=True)
        if not a:
            continue
        slug = a["href"].rstrip("/").split("/")[-1]
        tds = [td.get_text(" ", strip=True) for td in tr.select("td")]
        nums = [parse_tr(x) for x in tds if parse_tr(x) is not None]
        if len(nums) >= 2:
            buy, sell = nums[0], nums[1]
            chg = nums[-1] if len(nums) >= 3 and abs(nums[-1]) < 50 else 0.0
            if "%" in " ".join(tds[-2:]):
                for cell in reversed(tds):
                    if "%" in cell:
                        c = parse_tr(cell)
                        if c is not None:
                            chg = c
                        break
            by_slug[slug] = (buy, sell, chg)

    out = []
    for slug, code, name in mapping:
        if slug in by_slug:
            buy, sell, chg = by_slug[slug]
            out.append({"code": code, "name": name, "group": group, "buy": buy, "sell": sell, "change": chg})
    return out


def main():
    sess = requests.Session()
    items = []
    items += scrape_table(sess, "https://doviz.com", ALTIN_MAP, "altin")
    items += scrape_table(sess, "https://doviz.com", DOVIZ_MAP, "doviz")

    if not items:
        raise SystemExit("Piyasa verisi alınamadı, eski veri korundu.")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(
            {
                "updated": datetime.now(timezone.utc).isoformat(),
                "source_date": datetime.now().strftime("%d.%m.%Y %H:%M"),
                "items": items,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
    print(f"Yazıldı ({len(items)} kalem):", OUT)
    for it in items[:4]:
        print(f"  {it['name']}: Alış={it['buy']} | Satış={it['sell']} | Değişim=%{it['change']}")


if __name__ == "__main__":
    main()
