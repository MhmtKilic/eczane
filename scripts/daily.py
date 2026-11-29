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

today = datetime.now(TZ).date().isoformat()
now = datetime.now(timezone.utc).isoformat()
data_dir = os.path.join(BASE, "data")
folder = os.path.join(data_dir, today)
os.makedirs(folder, exist_ok=True)

ok = 0
for name in DISTRICTS:
    try:
        items = fetch(today, name)
    except Exception as e:
        print("Hata:", name, e)
        time.sleep(2)
        continue
    if items:
        ok += 1
        with open(os.path.join(folder, slug(name) + ".json"), "w", encoding="utf-8") as f:
            json.dump({"updated": now, "date": today, "district": name, "items": items},
                      f, ensure_ascii=False, indent=2)
    print(f"{today} {name}: {len(items)} eczane")
    time.sleep(1)

if ok == 0:
    raise SystemExit("Hiç liste alınamadı, eski veri korundu.")

for d in os.listdir(data_dir):
    p = os.path.join(data_dir, d)
    if os.path.isdir(p) and len(d) == 10 and d != today:
        shutil.rmtree(p)

with open(os.path.join(data_dir, "index.json"), "w", encoding="utf-8") as f:
    json.dump({"updated": now, "date": today,
               "districts": {n: slug(n) for n in DISTRICTS}},
              f, ensure_ascii=False, indent=2)
print("Bitti:", today)
