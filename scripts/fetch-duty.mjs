import { writeFileSync } from "node:fs";

const SOURCE = "https://www.eczaneler.gen.tr/nobetci-tekirdag-cerkezkoy";
const PHONE = /0\s*\(?\s*\d{3}\s*\)?[\s-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}/;
const UA = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36";

function clean(s) {
  return s.replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&#39;/g, "'").replace(/\s+/g, " ").trim();
}

function parse(html) {
  const lines = html
    .replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, "")
    .replace(/<[^>]+>/g, "\n")
    .split("\n").map(clean).filter(Boolean);

  const items = [];
  let cur = null;
  for (const raw of lines) {
    const l = raw.replace(/yol tarifi$/i, "").trim();
    if (/Eczanesi$/i.test(l) && l.length < 60 && !/Adres|Telefon/i.test(l)) {
      cur = { name: l, address: "", phone: "" };
      items.push(cur);
      continue;
    }
    if (!cur) continue;
    if (!cur.address && /Mah|Cad|Sok|Bulvar|No:/i.test(l) && !PHONE.test(l)) {
      cur.address = l.replace(/^Adres:\s*/i, "");
    } else if (!cur.phone && PHONE.test(l)) {
      cur.phone = l.match(PHONE)[0];
    }
  }
  return items.filter(e => e.name && e.phone);
}

const res = await fetch(SOURCE, {
  headers: {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Referer": "https://www.google.com/",
  },
});

if (!res.ok) {
  console.error(`eczaneler.gen.tr: HTTP ${res.status}. data.json değiştirilmedi.`);
  process.exit(1);
}

const items = parse(await res.text());
if (items.length === 0) {
  console.error("eczaneler.gen.tr: liste boş. data.json değiştirilmedi.");
  process.exit(1);
}

writeFileSync("data.json", JSON.stringify({
  updated: new Date().toISOString(),
  source: "eczaneler.gen.tr",
  items,
}, null, 2));
console.log(`${items.length} eczane yazıldı (kaynak: eczaneler.gen.tr).`);
