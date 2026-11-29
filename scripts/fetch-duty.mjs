import { writeFileSync } from "node:fs";

const SOURCE = "https://www.haberturk.com/nobetci-eczaneler/tekirdag";
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36";
const PHONE = /0\s*\(?\d{3}\)?\s*\d{3}[\s-]?\d{2}[\s-]?\d{2}/;

function clean(s) {
  return s.replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&#39;/g, "'").replace(/\s+/g, " ").trim();
}

const res = await fetch(SOURCE, {
  headers: { "User-Agent": UA, "Accept": "text/html", "Accept-Language": "tr-TR,tr;q=0.9" },
});
if (!res.ok) {
  console.error(`Habertürk: HTTP ${res.status}. data.json değiştirilmedi.`);
  process.exit(1);
}
const html = await res.text();

const lines = html
  .replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, "")
  .replace(/<[^>]+>/g, "\n")
  .split("\n").map(l => clean(l).replace(/^•\s*/, "")).filter(Boolean);

const OTHER = /^(Çorlu|Kapaklı|Şarköy|Süleymanpaşa|Hayrabolu|Muratlı|Saray|Malkara|Ergene|Marmaraereğlisi|Tekirdağ Merkez|Tekirdağ)$/;

const items = [];
let inCerkezkoy = false;
let cur = null;

for (const l of lines) {
  if (l === "Çerkezköy") { inCerkezkoy = true; cur = null; continue; }
  if (OTHER.test(l)) { inCerkezkoy = false; cur = null; continue; }
  if (!inCerkezkoy) continue;

  if (/Eczanesi$/i.test(l) && l.length < 60 && !/Tekirdağ/.test(l) && !/^(Adres|Telefon)/i.test(l)) {
    cur = { name: l, address: "", phone: "" };
    items.push(cur);
    continue;
  }
  if (!cur) continue;

  if (PHONE.test(l) && !cur.phone) {
    cur.phone = l.match(PHONE)[0];
  } else if (!cur.address && /Mah|Cad|Sok|Bulvar|Çerkezköy \/ Tekirdağ/i.test(l) && !PHONE.test(l)) {
    cur.address = l.replace(/^Adres:\s*/i, "");
  }
}

const seen = new Set();
const result = items.filter(e => {
  if (!e.name || !e.phone || seen.has(e.phone)) return false;
  seen.add(e.phone);
  return true;
});

if (result.length === 0) {
  console.error("Habertürk: Çerkezköy listesi bulunamadı. data.json değiştirilmedi.");
  process.exit(1);
}

writeFileSync("data.json", JSON.stringify({
  updated: new Date().toISOString(),
  source: "haberturk.com",
  items: result,
}, null, 2));
console.log(`${result.length} eczane yazıldı (kaynak: haberturk.com).`);
