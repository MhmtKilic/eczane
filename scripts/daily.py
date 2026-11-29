import json
import os
import shutil
import time
from datetime import datetime, timedelta, timezone

from nobet import BASE, DISTRICTS, fetch

TZ = timezone(timedelta(hours=3))
TR = str.maketrans("ığüşöçİĞÜŞÖÇ", "igusocigusoc")

def slug(name):
    return name.translate(TR).lower().replace(" ", "-")

now_tr = datetime.now(TZ)
today = now_tr.date()
yesterday = today - timedelta(days=1)
dates = [yesterday.isoformat(), today.isoformat()]
now = datetime.now(timezone.utc).isoformat()
data_dir = os.path.join(BASE, "data")
os.makedirs(data_dir, exist_ok=True)

total = 0
for date in dates:
    folder = os.path.join(data_dir, date)
    os.makedirs(folder, exist_ok=True)
    for name in DISTRICTS:
        try:
            items = fetch(date, name)
        except Exception as e:
            print("Hata:", date, name, e)
            time.sleep(2)
            continue
        if items:
            total += 1
            with open(os.path.join(folder, slug(name) + ".json"), "w", encoding="utf-8") as f:
                json.dump({"updated": now, "date": date, "district": name, "items": items},
                          f, ensure_ascii=False, indent=2)
        print(f"{date} {name}: {len(items)} eczane")
        time.sleep(1)

if total == 0:
    raise SystemExit("Hiç liste alınamadı, eski veri korundu.")

for d in os.listdir(data_dir):
    p = os.path.join(data_dir, d)
    if os.path.isdir(p) and len(d) == 10 and d not in dates:
        shutil.rmtree(p)

with open(os.path.join(data_dir, "index.json"), "w", encoding="utf-8") as f:
    json.dump({"updated": now, "dates": dates,
               "districts": {n: slug(n) for n in DISTRICTS}},
              f, ensure_ascii=False, indent=2)
print("Bitti:", dates)
