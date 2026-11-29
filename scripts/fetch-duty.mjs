import { writeFileSync } from "node:fs";

const SOURCE = "https://www.gazetevatan.com/nobetci-eczaneler/tekirdag/cerkezkoy/";
const PHONE = /0\s*\(?\s*\d{3}\s*\)?[\s-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}/;

function clean(s) {
  return s.replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&#39;/g, "'").replace(/\s+/g, " ").trim();
}

const res = await fetch(SOURCE, { headers: { "User-Agent": "Mozilla/5.0" } });
if (!res.ok) throw new Error("Kaynak HTTP " + res.status);
const html = await res.text();

const lines = html
  .replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, "")
  .replace(/<[^>]+>/g, "\n")
  .split("\n").map(clean).filter(Boolean);

const items = [];
const seen = new Set();

lines.forEach((line, i) => {
  const m = line.match(PHONE);
  if (!m) return;
  const phone = m[0];
  if (seen.has(phone)) return;
  seen.add(phone);

  let name = "", address = "";
  for (let j = i - 1; j >= Math.max(0, i - 8); j--) {
    const l = lines[j];
    if (!name && /Eczane/i.test(l) && !/Nöbetçi|Haritada|Adres|Telefon/i.test(l) && l.length < 60) name = l;
    if (!address && /^Adres:/i.test(l)) address = l.replace(/^Adres:\s*/i, "");
    if (!address && /Mah|Cad|Sok|Bulvar|No:/i.test(l) && !/Eczane/i.test(l)) address = l.replace(/^Adres:\s*/i, "");
  }
  if (name) items.push({ name, address, phone });
});

if (items.length === 0) {
  console.error("Liste boş çıktı. Sayfada bulunan ilgili satırlar:");
  lines.filter(l => /Eczane|Adres|Telefon|Mah|0\s*\(?\d{3}/i.test(l)).slice(0, 40).forEach(l => console.error(l));
  process.exit(1);
}

writeFileSync("data.json", JSON.stringify({ updated: new Date().toISOString(), items }, null, 2));
console.log(`${items.length} eczane yazıldı.`);
