import { writeFileSync } from "node:fs";

const SOURCES = [
  { name: "eczaneler.gen.tr", url: "https://www.eczaneler.gen.tr/nobetci-tekirdag-cerkezkoy" },
  { name: "gazetevatan", url: "https://www.gazetevatan.com/nobetci-eczaneler/tekirdag/cerkezkoy/" },
];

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

let result = null;
let usedSource = null;

for (const src of SOURCES) {
  try {
    const res = await fetch(src.url, {
      headers: {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
        "Referer": "https://www.google.com/",
      },
    });
    if (!res.ok) { console.error(`${src.name}: HTTP ${res.status}`); continue; }
    const items = parse(await res.text());
    if (items.length === 0) { console.error(`${src.name}: liste boş`); continue; }
    result = items;
    usedSource = src.name;
    break;
  } catch (e) {
    console.error(`${src.name}: ${e.message}`);
  }
}

if (!result) {
  console.error("Hiçbir kaynaktan liste alınamadı. data.json değiştirilmedi.");
  process.exit(1);
}

writeFileSync("data.json", JSON.stringify({
  updated: new Date().toISOString(),
  source: usedSource,
  items: result,
}, null, 2));
console.log(`${result.length} eczane yazıldı (kaynak: ${usedSource}).`);
