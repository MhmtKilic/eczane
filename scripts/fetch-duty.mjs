import { writeFileSync } from "node:fs";

const SOURCE = "https://www.gazetevatan.com/nobetci-eczaneler/tekirdag/cerkezkoy/";

function clean(s) {
  return s.replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();
}

function parse(html) {
  const lines = html
    .replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, "")
    .replace(/<[^>]+>/g, "\n")
    .split("\n").map(clean).filter(Boolean);

  const out = [];
  let cur = null;
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (/^Tekirdağ\s*\/\s*Çerkezköy/i.test(l)) {
      cur = { name: lines[i - 1] || "", address: "", phone: "" };
      out.push(cur);
    } else if (/^Tekirdağ\s*\//i.test(l)) {
      cur = null;
    } else if (cur && /^Adres:/i.test(l) && !cur.address) {
      cur.address = l.replace(/^Adres:\s*/i, "");
    } else if (cur && /^Telefon:/i.test(l) && !cur.phone) {
      cur.phone = l.replace(/^Telefon:\s*/i, "");
    }
  }
  return out.filter(e => e.name && e.phone);
}

const res = await fetch(SOURCE, { headers: { "User-Agent": "Mozilla/5.0" } });
if (!res.ok) throw new Error("Kaynak HTTP " + res.status);
const data = parse(await res.text());

if (data.length === 0) {
  console.error("Liste boş çıktı, data.json değiştirilmedi.");
  process.exit(1);
}

writeFileSync("data.json", JSON.stringify({ updated: new Date().toISOString(), items: data }, null, 2));
console.log(`${data.length} eczane yazıldı.`);
