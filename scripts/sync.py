import json
import os
import shutil
import time
from datetime import datetime, timedelta, timezone

from nobet import BASE, DISTRICTS, fetch

TZ = timezone(timedelta(hours=3))
DAYS = 7
DATA = os.path.join(BASE, "data")
TR_MAP = str.maketrans("ıİğĞüÜşŞöÖçÇ", "iIgGuUsSoOcC")

def slug(name):
    return name.translate(TR_MAP).lower().replace(" ", "-")

today = datetime.now(TZ).date()
dates = [(today + timedelta(days=i)).isoformat() for i in range(DAYS)]

os.makedirs(DATA, exist_ok=True)
for d in os.listdir(DATA):
    if len(d) == 10 and d < today.isoformat():
        shutil.rmtree(os.path.join(DATA, d), ignore_errors=True)

now = datetime.now(timezone.utc).isoformat()
for date in dates:
    folder = os.path.join(DATA, date)
    os.makedirs(folder, exist_ok=True)
    for name in DISTRICTS:
        try:
            items = fetch(date, name)
        except Exception as e:
            print("Hata:", date, name, e)
            continue
        if items:
            with open(os.path.join(folder, slug(name) + ".json"), "w", encoding="utf-8") as f:
                json.dump({"updated": now, "date": date, "district": name, "items": items},
                          f, ensure_ascii=False, indent=2)
            print(f"{date} {name}: {len(items)} eczane")
        else:
            print(f"{date} {name}: liste yok")
        time.sleep(1)

index = {
    "updated": now,
    "dates": dates,
    "districts": {name: slug(name) for name in DISTRICTS},
}
with open(os.path.join(DATA, "index.json"), "w", encoding="utf-8") as f:
    json.dump(index, f, ensure_ascii=False, indent=2)
print("Bitti.")
