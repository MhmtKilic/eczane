const DATA_URL = "./data.json";

const listEl = document.getElementById("list");
const searchEl = document.getElementById("search");
let all = [];

document.getElementById("date").textContent =
  new Date().toLocaleDateString("tr-TR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

const esc = (s = "") => String(s).replace(/[&<>"']/g, c =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function render(items) {
  if (!items.length) {
    listEl.innerHTML = '<div class="status">Eşleşen eczane bulunamadı.</div>';
    return;
  }
  listEl.innerHTML = items.map(e => {
    const tel = e.phone.replace(/[^\d+]/g, "");
    const q = encodeURIComponent(`${e.name} ${e.address}`);
    return `
      <div class="card">
        <h2>${esc(e.name)}</h2>
        <p class="addr">${esc(e.address)}</p>
        <div class="actions">
          <a class="call" href="tel:${tel}">Ara</a>
          <a class="map" href="https://www.google.com/maps/search/?api=1&query=${q}" target="_blank" rel="noopener">Yol tarifi</a>
        </div>
      </div>`;
  }).join("");
}

function applyFilter() {
  const q = searchEl.value.trim().toLocaleLowerCase("tr-TR");
  render(q ? all.filter(e =>
    (e.name + " " + e.address).toLocaleLowerCase("tr-TR").includes(q)) : all);
}

async function load() {
  listEl.innerHTML = '<div class="status">Yükleniyor…</div>';
  try {
    const res = await fetch(DATA_URL + "?t=" + Date.now(), { cache: "no-store" });
    if (!res.ok) throw new Error("HTTP " + res.status);
    const json = await res.json();
    all = json.items || [];
    if (json.updated) {
      document.getElementById("updated").textContent =
        "Son güncelleme: " + new Date(json.updated).toLocaleString("tr-TR");
    }
    applyFilter();
  } catch (e) {
    listEl.innerHTML = '<div class="status">Liste alınamadı. Bağlantıyı kontrol edip tekrar deneyin.</div>';
  }
}

searchEl.addEventListener("input", applyFilter);
document.getElementById("refresh").addEventListener("click", load);
load();
