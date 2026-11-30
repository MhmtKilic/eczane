(async function () {
  const $ = id => document.getElementById(id);
  try {
    const d = await (await fetch("data/cards/hava.json?t=" + Date.now(), { cache: "no-store" })).json();
    $("hv-temp").textContent = d.items[0].value;
    $("hv-sub").textContent = `${d.items[1].value} · ${d.location || ""}`;
    if (d.daily && d.daily[0]) {
      $("hv-range").textContent = `En düşük ${d.daily[0].min}° · En yüksek ${d.daily[0].max}°`;
    }
  } catch (e) {
    $("hv-temp").textContent = "Veri yok";
  }
})();
