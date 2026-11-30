/* MossRadar dashboard — fetches /api/*, renders spikes, explainer, mood. */
async function getJSON(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(path + " -> HTTP " + res.status);
  return res.json();
}
function fmtUSD(x) {
  if (x == null) return "n/a";
  return "$" + Number(x).toLocaleString("en-US", { maximumFractionDigits: 2 });
}
function metric(label, value) {
  return `<div class="metric"><div class="label">${label}</div><div class="value">${value}</div></div>`;
}
async function load() {
  const badge = document.getElementById("badge");
  try {
    const status = await getJSON("/api/status");
    const live = status.mode === "live";
    badge.textContent = live
      ? "● LIVE — full CMC Pro API"
      : "● LIMITED MODE — no CMC_API_KEY: keyless data only, some fields may be unavailable";
    badge.className = "badge " + (live ? "live" : "limited");
  } catch (e) {
    badge.textContent = "● Status unavailable";
  }

  try {
    const price = await getJSON("/api/price");
    document.getElementById("price-line").textContent =
      `BTC ${fmtUSD(price.BTC)}  ·  ETH ${fmtUSD(price.ETH)}`;
  } catch (e) {
    document.getElementById("price-line").textContent = "Prices unavailable.";
  }

  try {
    const scan = await getJSON("/api/scan");
    const mood = scan.mood || {};
    const grid = document.getElementById("mood-grid");
    grid.innerHTML =
      metric("Fear & Greed", mood.fear_greed_value != null ? `${mood.fear_greed_value} (${mood.fear_greed_label})` : "unavailable") +
      metric("BTC dominance", mood.btc_dominance != null ? mood.btc_dominance.toFixed(1) + "%" : "unavailable") +
      metric("Altcoin Season", mood.altcoin_season_index != null ? mood.altcoin_season_index.toFixed(0) + "/100" : "unavailable") +
      metric("CMC100 24h", mood.cmc100_change_24h != null ? mood.cmc100_change_24h.toFixed(1) + "%" : "unavailable");
    document.getElementById("mood-note").textContent =
      (mood.trending && mood.trending.length ? "Trending: " + mood.trending.join(", ") + ". " : "") +
      (mood.note || "");
    if (scan.mode === "limited" && !mood.note) {
      document.getElementById("mood-note").textContent +=
        "Limited mode: mood fields above are best-effort keyless data.";
    }

    const list = document.getElementById("spike-list");
    const updated = new Date().toLocaleString("en-GB", { timeZone: "Asia/Jakarta" });
    const noteBits = [];
    if (scan.mode === "limited" && scan.note) noteBits.push(scan.note);
    if (scan.baseline) noteBits.push(scan.baseline);
    noteBits.push("Updated " + updated + " WIB.");
    document.getElementById("scan-note").textContent = noteBits.join(" ");
    if (scan.spikes && scan.spikes.length) {
      list.innerHTML = scan.spikes.map(c => `
        <div class="spike">
          <div class="head">
            <span class="sym">#${c.cmc_rank} ${c.name} (${c.symbol})</span>
            <span class="score">Score ${c.score.toFixed(0)}/100</span>
            ${c.is_alert ? '<span class="alert">🚨 ALERT</span>' : ""}
          </div>
          <div class="nums">${fmtUSD(c.price_usd)} · ${(c.percent_change_24h ?? 0).toFixed(1)}% 24h ·
            turnover ${(c.turnover_percentile * 100).toFixed(0)}th percentile</div>
          <p class="why">${c.explanation}</p>
        </div>`).join("");
    } else {
      list.innerHTML = "<p>Spike screener unavailable right now — the keyless " +
        "listings endpoint did not answer. Add a CMC API key (free Basic tier) " +
        "and refresh for the reliable top-10 table.</p>";
    }
  } catch (e) {
    document.getElementById("spike-list").textContent = "Scan failed: " + e.message;
  }
}
document.getElementById("refresh").addEventListener("click", load);
load();
