// Story Radar — hand-made SVG charts (no library): polar radar, map, line, bars, timeline, ring.
import { STATUS, PALETTE, radarSectors, radarAngle } from "./config.js";
import { awareness, k } from "./scoring.js";
import { esc, nf, fmtMonths } from "./ui.js";

export const hash = (s) => { let h = 2166136261; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; };
const niceStep = (max, n = 4) => {
  const raw = max / n; const p = 10 ** Math.floor(Math.log10(raw || 1));
  return [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw) || p * 10;
};

/** The radar: closer to the centre = higher score. Books on the left, comics on the right, works
 *  already on screen (anime, series, films) in a sector of their own when there are some. */
export function polarRadar(rows, { sweep = true } = {}) {
  const S = 600, cx = 300, cy = 300, R = 250;
  const rad = (score) => R * (0.08 + 0.92 * (1 - score / 100));
  const sectors = radarSectors(rows);
  const pos = (r) => {
    const t = (hash(r.id) % 997) / 997;
    const a = (radarAngle(sectors, r, t) * Math.PI) / 180, d = rad(r.score);
    return [cx + d * Math.sin(a), cy - d * Math.cos(a)];
  };
  // a label per sector, near the rim in its middle (two halves: top left and top right, as before)
  const labels = sectors.map((s) => {
    let x, y;
    if (sectors.length === 2) {
      [x, y] = [cx + (s.id === "books" ? -1 : 1) * R * 0.72, cy - R * 0.92];
    } else {
      const a = ((s.from + s.span / 2) * Math.PI) / 180;
      [x, y] = [cx + R * 1.06 * Math.sin(a), cy - R * 1.06 * Math.cos(a) + 4];
    }
    return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" class="half-label" text-anchor="middle">${esc(s.label)}</text>`;
  }).join("");
  // the lines between sectors (as before: one vertical line between the two halves)
  const splits = sectors.length === 2 ? `<line x1="${cx}" y1="${cy - R - 8}" x2="${cx}" y2="${cy + R + 8}" class="axis-split"/>`
    : sectors.map((s) => {
      const a = ((s.from - 7) * Math.PI) / 180;
      return `<line x1="${cx}" y1="${cy}" x2="${(cx + (R + 8) * Math.sin(a)).toFixed(1)}" y2="${(cy - (R + 8) * Math.cos(a)).toFixed(1)}" class="axis-split"/>`;
    }).join("");
  const rings = [80, 60, 40, 20].map((s) => `
    <circle cx="${cx}" cy="${cy}" r="${rad(s)}" class="ring"/>
    <text x="${cx + 6}" y="${cy - rad(s) + 14}" class="ring-label">${s}</text>`).join("");
  const a2 = (52 * Math.PI) / 180;
  const wedge = `M${cx},${cy} L${cx},${cy - R} A${R},${R} 0 0 1 ${cx + R * Math.sin(a2)},${cy - R * Math.cos(a2)} Z`;
  const dots = [...rows].sort((a, b) => a.score - b.score).map((r) => {
    const [x, y] = pos(r); const st = STATUS[r.status];
    const big = r.status === "Act now";
    return `<g class="dot${big ? " dot-hot" : ""}" data-id="${esc(r.id)}" transform="translate(${x.toFixed(1)},${y.toFixed(1)})">
      ${big ? `<circle r="15" class="pulse" fill="${st.color}"/>` : ""}
      <circle r="${big ? 8 : 6}" fill="${st.color}" style="stroke:var(--card)" stroke-width="2"/></g>`;
  }).join("");
  return `<svg class="polar" viewBox="0 0 ${S} ${S}" role="img" aria-label="Radar des histoires">
    <defs>
      <radialGradient id="polar-bg" cx="50%" cy="50%" r="50%">
        <stop offset="0" style="stop-color:var(--card)"/><stop offset="1" style="stop-color:var(--surface-2)"/></radialGradient>
      <linearGradient id="polar-sweep" x1="0" y1="0" x2="1" y2="0.4">
        <stop offset="0" stop-color="${PALETTE.coral}" stop-opacity=".30"/>
        <stop offset="1" stop-color="${PALETTE.coral}" stop-opacity="0"/></linearGradient>
    </defs>
    <circle cx="${cx}" cy="${cy}" r="${R}" fill="url(#polar-bg)" class="ring ring-outer"/>
    ${rings}
    ${splits}
    ${sweep ? `<g class="sweep"><path d="${wedge}" fill="url(#polar-sweep)"/>
      <line x1="${cx}" y1="${cy}" x2="${cx}" y2="${cy - R}" class="sweep-line"/></g>` : ""}
    ${labels}
    ${dots}
    <circle cx="${cx}" cy="${cy}" r="5" style="fill:var(--text)"/>
  </svg>`;
}

/** Map: acceleration (up) against mainstream awareness (right). */
export function scatterMap(rows, settings) {
  const W = 1080, H = 440, L = 60, B = 50, T = 16, Rm = 16;
  const pw = W - L - Rm, ph = H - T - B;
  const xv = (r) => {
    const v = r.s.wikiViews;
    if (v === null || v === undefined) return 2 + 21 * ((hash(r.id) % 1000) / 1000);
    return 32 + 68 * awareness(v);
  };
  const X = (v) => L + (v / 100) * pw, Y = (v) => T + ph - (v / 100) * ph;
  const thr = 32 + 68 * awareness(settings.unawareMaxViews);
  const yAct = settings.actNowPct;
  const ticks = [[12, "pas de page"], [32, "100"], [49, "1 k"], [66, "10 k"], [83, "100 k"], [100, "1 M"]];
  const grid = [0, 25, 50, 75, 100].map((v) => `<line x1="${L}" x2="${W - Rm}" y1="${Y(v)}" y2="${Y(v)}" class="gridline"/>
      <text x="${L - 10}" y="${Y(v) + 4}" class="tick" text-anchor="end">${v}</text>`).join("");
  const xt = ticks.map(([v, l]) => `<text x="${X(v)}" y="${H - B + 20}" class="tick" text-anchor="middle">${l}</text>`).join("");
  const pts = [...rows].sort((a, b) => a.score - b.score).map((r) => {
    const st = STATUS[r.status];
    return `<circle class="mdot" data-id="${esc(r.id)}" cx="${X(xv(r)).toFixed(1)}" cy="${Y(100 * r.accel).toFixed(1)}"
      r="${r.status === "Act now" ? 8 : 6}" fill="${st.color}" style="stroke:var(--card)" stroke-width="1.6"/>`;
  }).join("");
  return `<svg class="map" viewBox="0 0 ${W} ${H}" role="img" aria-label="Carte accélération et notoriété">
    <rect x="${X(0)}" y="${T}" width="${X(25) - X(0)}" height="${ph}" class="band-nopage"/>
    <rect x="${X(0)}" y="${Y(100)}" width="${X(thr) - X(0)}" height="${Y(yAct) - Y(100)}" class="band-act"/>
    <text x="${X(thr) - 8}" y="${Y(100) + 16}" class="band-label" text-anchor="end">ZONE « AGIR MAINTENANT »</text>
    ${grid}${xt}
    <text x="${L + pw / 2}" y="${H - 6}" class="axis-title" text-anchor="middle">Notoriété : vues Wikipedia par mois →</text>
    <text transform="translate(14 ${T + ph / 2}) rotate(-90)" class="axis-title" text-anchor="middle">Accélération dans sa communauté (centile) →</text>
    ${pts}
  </svg>`;
}

/** Two fan trajectories side by side: this story over the last 2 years, and its twin over the 2
 *  years before the radar would have flagged it. Both relative to the last point (= 100 %). */
export function twinChart(traj, mineLabel, twinLabel) {
  const W = 480, H = 150, L = 44, B = 26, T = 12, Rm = 10;
  const months = [...traj.months, 0];
  const mine = [...traj.mine, 1], twin = [...traj.twin, 1];
  const all = [...mine, ...twin].filter((v) => v !== null && v > 0);
  if (all.length < 4) return "";
  const lo = Math.log10(Math.min(...all)), hi = Math.log10(Math.max(...all, 1));
  const X = (m) => L + ((24 - m) / 24) * (W - L - Rm);
  const Y = (v) => T + (H - T - B) - ((Math.log10(v) - lo) / ((hi - lo) || 1)) * (H - T - B);
  const path = (vals) => vals.map((v, i) => (v ? `${X(months[i]).toFixed(1)},${Y(v).toFixed(1)}` : null))
    .filter(Boolean).map((p, i) => `${i ? "L" : "M"}${p}`).join(" ");
  const ticks = [0.1, 0.25, 0.5, 1].filter((v) => Math.log10(v) >= lo - 0.01 && Math.log10(v) <= hi + 0.01);
  return `<svg class="mini twin-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Trajectoires comparées">
    ${ticks.map((v) => `<line x1="${L}" x2="${W - Rm}" y1="${Y(v)}" y2="${Y(v)}" class="gridline"/>
      <text x="${L - 6}" y="${Y(v) + 4}" class="tick" text-anchor="end">${Math.round(v * 100)} %</text>`).join("")}
    ${[24, 12].map((m) => `<text x="${X(m)}" y="${H - 8}" class="tick" text-anchor="middle">−${m} mois</text>`).join("")}
    <text x="${W - 2}" y="${H - 8}" class="tick" text-anchor="end">alerte / aujourd'hui</text>
    <path d="${path(twin)}" fill="none" stroke="${PALETTE.plum2}" stroke-width="2.5" stroke-dasharray="6 4"/>
    <path d="${path(mine)}" fill="none" stroke="${PALETTE.coral}" stroke-width="2.5"/>
  </svg>
  <div class="twin-legend"><span style="color:${PALETTE.coral}">— ${esc(mineLabel)}, aujourd'hui</span>
    <span style="color:${PALETTE.plum2}">- - ${esc(twinLabel)}, avant son alerte</span></div>`;
}

/** Line chart for a time series [[isoDate, value], ...]. */
export function lineChart(points, { color = PALETTE.coral, label = "" } = {}) {
  if (!points?.length) return "";
  const W = 520, H = 220, L = 52, B = 30, T = 14, Rm = 14;
  const xs = points.map((p) => new Date(p[0]).getTime());
  const ys = points.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  let y0 = Math.min(...ys), y1 = Math.max(...ys);
  const pad = (y1 - y0) * 0.15 || y1 * 0.1 || 1; y0 = Math.max(0, y0 - pad); y1 += pad;
  const X = (v) => L + ((v - x0) / (x1 - x0 || 1)) * (W - L - Rm);
  const Y = (v) => T + (H - T - B) - ((v - y0) / (y1 - y0 || 1)) * (H - T - B);
  const path = points.map((p, i) => `${i ? "L" : "M"}${X(xs[i]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(" ");
  const area = `${path} L${X(x1)},${Y(y0)} L${X(x0)},${Y(y0)} Z`;
  const step = niceStep(y1 - y0);
  const yt = []; for (let v = Math.ceil(y0 / step) * step; v <= y1; v += step) yt.push(v);
  const months = points.map((p) => new Date(p[0]).toLocaleDateString("fr-FR", { month: "short", year: "2-digit" }));
  // dates: the last one always, then leftwards only those that leave room (points can be a month apart on a 2-year axis)
  const last = points.length - 1;
  const shown = new Set([last]);
  for (let i = last - 1, edge = W - Rm; i >= 0; i--) {
    if (edge - X(xs[i]) >= 62) { shown.add(i); edge = X(xs[i]); }
  }
  const dateLabel = (i) => (!shown.has(i) ? "" : i === last && points.length > 1
    ? `<text x="${W - 2}" y="${H - 8}" class="tick" text-anchor="end">${months[i]}</text>`
    : `<text x="${X(xs[i])}" y="${H - 8}" class="tick" text-anchor="middle">${months[i]}</text>`);
  return `<svg class="mini" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">
    ${yt.map((v) => `<line x1="${L}" x2="${W - Rm}" y1="${Y(v)}" y2="${Y(v)}" class="gridline"/>
      <text x="${L - 8}" y="${Y(v) + 4}" class="tick" text-anchor="end">${k(v)}</text>`).join("")}
    <path d="${area}" fill="${color}" opacity=".10"/>
    <path d="${path}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linejoin="round"/>
    ${points.map((p, i) => `<circle cx="${X(xs[i])}" cy="${Y(p[1])}" r="4" fill="${color}" style="stroke:var(--card)" stroke-width="1.5"><title>${months[i]} : ${nf.format(p[1])}</title></circle>
      ${dateLabel(i)}`).join("")}
  </svg>`;
}

/** Bar chart: [[label, value], ...]. */
export function barChart(points, { color = PALETTE.plum, every = 1, label = "", highlightLast = false } = {}) {
  if (!points?.length) return "";
  const W = 520, H = 220, L = 52, B = 30, T = 14, Rm = 10;
  const ys = points.map((p) => p[1]);
  const y1 = Math.max(...ys) * 1.12 || 1;
  const bw = (W - L - Rm) / points.length;
  const Y = (v) => T + (H - T - B) - (v / y1) * (H - T - B);
  const step = niceStep(y1);
  const yt = []; for (let v = 0; v <= y1; v += step) yt.push(v);
  return `<svg class="mini" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">
    ${yt.map((v) => `<line x1="${L}" x2="${W - Rm}" y1="${Y(v)}" y2="${Y(v)}" class="gridline"/>
      <text x="${L - 8}" y="${Y(v) + 4}" class="tick" text-anchor="end">${k(v)}</text>`).join("")}
    ${points.map((p, i) => `<rect x="${(L + i * bw + bw * 0.16).toFixed(1)}" y="${Y(p[1]).toFixed(1)}" width="${(bw * 0.68).toFixed(1)}"
        height="${(Y(0) - Y(p[1])).toFixed(1)}" rx="3" fill="${highlightLast && i === points.length - 1 ? PALETTE.coral : color}">
        <title>${esc(p[0])} : ${nf.format(Math.round(p[1]))}</title></rect>
      ${i % every === 0 ? `<text x="${L + i * bw + bw / 2}" y="${H - 8}" class="tick" text-anchor="middle">${esc(p[2] ?? p[0])}</text>` : ""}`).join("")}
  </svg>`;
}

/** Backtest timeline: radar alert -> deal, with the first Wikipedia page. */
export function timeline(rows) {
  const W = 900, rowH = 70, L = 230, Rm = 190, T = 20;
  const H = T + rows.length * rowH + 36;
  const t0 = new Date("2018-01-01").getTime(), t1 = new Date("2024-06-01").getTime();
  const X = (iso) => L + ((new Date(iso).getTime() - t0) / (t1 - t0)) * (W - L - Rm);
  const years = [2018, 2019, 2020, 2021, 2022, 2023, 2024];
  const body = rows.map((r, i) => {
    const y = T + i * rowH + rowH / 2;
    const hit = r.lead_months !== null && r.lead_months !== undefined;
    return `<text x="${L - 18}" y="${y + 5}" class="tl-title" text-anchor="end">${esc(r.title)}</text>
      ${r.radar_alert ? `<line x1="${X(r.radar_alert)}" x2="${X(r.announcement_date)}" y1="${y}" y2="${y}" class="tl-span"/>
        <circle cx="${X(r.radar_alert)}" cy="${y}" r="9" fill="${PALETTE.coral}"><title>Alerte : ${esc(r.radar_alert)}</title></circle>` : ""}
      ${r.first_wikipedia_page ? `<circle cx="${X(r.first_wikipedia_page)}" cy="${y}" r="10" style="fill:var(--card)" stroke="${PALETTE.plum}" stroke-width="3"><title>Première page Wikipedia : ${esc(r.first_wikipedia_page)}</title></circle>` : ""}
      <circle cx="${X(r.announcement_date)}" cy="${y}" r="9" style="fill:var(--text)"><title>Contrat : ${esc(r.announcement_date)}</title></circle>
      <text x="${W - Rm + 18}" y="${y + 5}" class="${hit ? "tl-lead" : "tl-miss"}">${hit ? `${fmtMonths(r.lead_months)} mois d'avance` : "Raté : croissance lente"}</text>`;
  }).join("");
  return `<svg class="timeline" viewBox="0 0 ${W} ${H}" role="img" aria-label="Alertes du radar et contrats">
    ${years.map((yr) => `<line x1="${X(`${yr}-01-01`)}" x2="${X(`${yr}-01-01`)}" y1="${T - 6}" y2="${H - 30}" class="gridline"/>
      <text x="${X(`${yr}-01-01`)}" y="${H - 10}" class="tick" text-anchor="middle">${yr}</text>`).join("")}
    ${body}
  </svg>`;
}

/** Score ring for the story drawer. */
export function scoreRing(score, color) {
  const r = 34, c = 2 * Math.PI * r;
  return `<svg class="ring-score" viewBox="0 0 84 84" aria-label="Score ${score} sur 100">
    <circle cx="42" cy="42" r="${r}" class="ring-track"/>
    <circle cx="42" cy="42" r="${r}" fill="none" stroke="${color}" stroke-width="8" stroke-linecap="round"
      stroke-dasharray="${((score / 100) * c).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 42 42)"/>
    <text x="42" y="47" text-anchor="middle" class="ring-num">${score}</text></svg>`;
}
