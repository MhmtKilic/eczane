import json
from datetime import datetime

from nobet import CFG, DISTRICTS, load_cfg

cfg = load_cfg()
print("Mevcut ayarlar:", cfg)

t = input(f"Tarih (bugun / yarin / YYYY-AA-GG) [{cfg['tarih']}]: ").strip() or cfg["tarih"]
if t not in ("bugun", "yarin"):
    datetime.strptime(t, "%Y-%m-%d")

names = list(DISTRICTS)
for i, n in enumerate(names, 1):
    print(f"{i:2}. {n}")
cur_no = names.index(cfg["ilce"]) + 1
s = input(f"İlçe numarası [{cur_no}]: ").strip()
ilce = names[int(s) - 1] if s else cfg["ilce"]

b = input(f"Başlangıç saati SS:DD [{cfg['baslangic']}]: ").strip() or cfg["baslangic"]
datetime.strptime(b, "%H:%M")
e = input(f"Bitiş saati SS:DD [{cfg['bitis']}]: ").strip() or cfg["bitis"]
datetime.strptime(e, "%H:%M")

bl = input(f"Bildirim açık mı e/h [{'e' if cfg['bildirim'] else 'h'}]: ").strip().lower()
bildirim = cfg["bildirim"] if not bl else bl.startswith("e")

new = {"tarih": t, "ilce": ilce, "baslangic": b, "bitis": e, "bildirim": bildirim}
with open(CFG, "w", encoding="utf-8") as f:
    json.dump(new, f, ensure_ascii=False, indent=2)
print("Kaydedildi:", new)
