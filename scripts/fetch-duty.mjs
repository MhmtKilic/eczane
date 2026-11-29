import { writeFileSync } from "node:fs";

const SOURCE = "https://www.eczaneler.gen.tr/nobetci-tekirdag-cerkezkoy";
const PHONE = /0\s*\(?\s*\d{3}\s*\)?[\s-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}/;

function clean(s) {
  return s.replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&#39;/g, "'").replace(/\s+/g, " ").trim();
}

const res = await fetch(SOURCE, {
  headers: {
    "User-Agent": "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "tr-TR,tr;q=0.9",
  },
});
if (!res.ok) throw new Error("Kaynak HTTP " + res.status);
const html = await res.text();

const lines = html
  .replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, "")
  .replace(/<[^>]+>/g, "\n")
  .split("\n").map(clean).filter(Boolean);

const items = [];
let cur = null;

for (const raw of lines) {
  const l = raw.replace(/yol tarifi$/i, "").trim();

  if (/Eczanesi$/i.test(l) && l.length < 60) {
    cur = { name: l, address: "", phone: "" };
    items.push(cur);
    continue;
  }
  if (!cur) continue;

  if (!cur.address && l.includes("Tekirdağ") && !/Eczanesi/i.test(l)) {
    cur.address = l;
  } else if (!cur.phone && PHONE.test(l)) {
    cur.phone = l.match(PHONE)[0];
  }
}

const result = items.filter(e => e.name && e.phone);

if (result.length === 0) {
  console.error("Liste boş çıktı. Sayfada bulunan ilgili satırlar:");
  lines.filter(l => /Eczane|Tekirdağ|0\s*\(?\d{3}/i.test(l)).slice(0, 40).forEach(l => console.error(l));
  process.exit(1);
}

writeFileSync("data.json", JSON.stringify({ updated: new Date().toISOString(), items: result }, null, 2));
console.log(`${result.length} eczane yazıldı.`);
