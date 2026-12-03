// Story Radar — the radar in 3D (canvas, no library). A tilted plate; each story is a beacon placed
// like on the 2D radar (books on the left, webtoons on the right, closer to the centre = higher
// score) and rising as high as its score. Drag to turn it; hover a beacon for a summary, click it to
// open the story. The colours come from the theme (CSS variables).
import { STATUS, radarSectors, radarAngle } from "./config.js";
import { hash } from "./charts.js";
import { esc, showTip, hideTip } from "./ui.js";

const TAU = Math.PI * 2;

export function mountRadar3D(host, rows, { onOpen, animate = true } = {}) {
  host.innerHTML = `<canvas class="r3d" aria-label="Radar en 3D : une balise par histoire"></canvas>
    <div class="r3d-hint">Glissez pour faire tourner · survolez une balise · cliquez pour ouvrir la fiche</div>`;
  const canvas = host.querySelector("canvas");
  const g = canvas.getContext("2d");
  const css = getComputedStyle(document.documentElement);
  const v = (name, fallback) => (css.getPropertyValue(name).trim() || fallback);
  const C = { ring: v("--ring", "#E3DEEC"), ring2: v("--ring-2", "#D8D1E6"), text: v("--text", "#1F1A2E"),
    muted: v("--muted", "#6B6680"), card: v("--card", "#fff"), surface: v("--surface-2", "#FBFAFD"),
    coral: "#FF5A4E" };
  const dark = document.documentElement.dataset.theme === "control";
  const reduce = !animate || matchMedia("(prefers-reduced-motion: reduce)").matches;

  // story positions on the plate, as on the 2D radar (angle from 12 o'clock, clockwise)
  const sectors = radarSectors(rows);
  const beacons = rows.map((r) => {
    const t = (hash(r.id) % 997) / 997;
    const deg = radarAngle(sectors, r, t);
    return { r, a: (deg * Math.PI) / 180, d: 0.08 + 0.92 * (1 - r.score / 100), st: STATUS[r.status] };
  });
  // a label in the middle of each sector (two halves: left and right, as before)
  const sectorLabels = sectors.map((s) => [s.label, (((sectors.length === 2 ? (s.id === "books" ? 270 : 90)
    : s.from + s.span / 2)) * Math.PI) / 180]);

  let W = 0, H = 0, dpr = 1, phi = -0.35, drag = null, hover = null, raf = 0, t0 = performance.now();
  // the plate (2 x R x tilt high) and the tallest beacon (0.62 R) must fit, labels included
  const geom = () => {
    const tilt = 0.36;
    const R = Math.min(W * 0.44, (H - 56) / (2 * tilt + 0.62));
    const hMax = R * 0.62;
    // centred: from the top of the tallest beacon to the ring labels under the plate
    return { R, cx: W / 2, cy: H / 2 + (hMax - 30) / 2, tilt, hMax };
  };
  const project = (b, G) => {
    const u = b.d * G.R * Math.sin(b.a), w = -b.d * G.R * Math.cos(b.a);
    const uu = u * Math.cos(phi) - w * Math.sin(phi), ww = u * Math.sin(phi) + w * Math.cos(phi);
    const x = G.cx + uu, y = G.cy + ww * G.tilt;
    const h = (b.r.score / 100) * G.hMax;
    return { x, y, hx: x, hy: y - h, depth: ww };
  };
  const hint = host.querySelector(".r3d-hint");
  const resize = () => {
    W = host.clientWidth;
    // fill the frame the page gives us (its height comes from the gauges and the log beside it)
    const room = host.clientHeight - (hint?.offsetHeight || 0) - 6;
    H = Math.max(320, Math.round(Math.min(Math.max(room, W * 0.6), W * 1.1)));
    dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    canvas.style.width = `${W}px`; canvas.style.height = `${H}px`;
    draw(performance.now());
  };

  function ellipse(cx, cy, rx, ry) { g.beginPath(); g.ellipse(cx, cy, rx, ry, 0, 0, TAU); }

  function draw(now) {
    if (!W) return;
    const G = geom();
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, W, H);
    // the plate
    const plate = g.createRadialGradient(G.cx, G.cy, 0, G.cx, G.cy, G.R);
    plate.addColorStop(0, dark ? "rgba(255,90,78,.10)" : "rgba(255,90,78,.06)");
    plate.addColorStop(0.55, dark ? "rgba(91,63,140,.10)" : "rgba(91,63,140,.05)");
    plate.addColorStop(1, dark ? "rgba(255,255,255,.02)" : "rgba(91,63,140,.02)");
    ellipse(G.cx, G.cy, G.R, G.R * G.tilt); g.fillStyle = plate; g.fill();
    g.lineWidth = 1.5; g.strokeStyle = C.ring2; g.stroke();
    // score rings and labels
    g.font = "600 11px 'Segoe UI', system-ui, sans-serif"; g.textAlign = "center";
    for (const s of [80, 60, 40, 20]) {
      const rr = (0.08 + 0.92 * (1 - s / 100)) * G.R;
      ellipse(G.cx, G.cy, rr, rr * G.tilt); g.lineWidth = 1; g.strokeStyle = C.ring; g.stroke();
      g.fillStyle = C.muted; g.fillText(String(s), G.cx, G.cy + rr * G.tilt + 13);
    }
    // the lines between the sectors, turning with the plate (two halves: one line across, as before)
    const split = (ang) => { const u = Math.sin(ang), w = -Math.cos(ang);
      return [u * Math.cos(phi) - w * Math.sin(phi), u * Math.sin(phi) + w * Math.cos(phi)]; };
    g.setLineDash([4, 6]); g.strokeStyle = C.ring2; g.beginPath();
    if (sectors.length === 2) {
      const [u1, w1] = split(0), [u2, w2] = split(Math.PI);
      g.moveTo(G.cx + u1 * G.R, G.cy + w1 * G.R * G.tilt); g.lineTo(G.cx + u2 * G.R, G.cy + w2 * G.R * G.tilt);
    } else {
      for (const s of sectors) {
        const [u, w] = split(((s.from - 7) * Math.PI) / 180);
        g.moveTo(G.cx, G.cy); g.lineTo(G.cx + u * G.R, G.cy + w * G.R * G.tilt);
      }
    }
    g.stroke();
    g.setLineDash([]);
    // the sweep
    if (!reduce) {
      const sa = ((now - t0) / 2600) % TAU;
      g.save(); g.translate(G.cx, G.cy); g.scale(1, G.tilt);
      const grad = g.createRadialGradient(0, 0, 0, 0, 0, G.R);
      grad.addColorStop(0, "rgba(255,90,78,.28)"); grad.addColorStop(1, "rgba(255,90,78,0)");
      g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, G.R, sa - 0.55, sa); g.closePath(); g.fillStyle = grad; g.fill();
      g.strokeStyle = "rgba(255,90,78,.55)"; g.lineWidth = 1.4 / G.tilt;
      g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(sa) * G.R, Math.sin(sa) * G.R); g.stroke();
      g.restore();
    }
    // beacons, back to front
    const pts = beacons.map((b) => ({ b, ...project(b, G) })).sort((p, q) => p.depth - q.depth);
    const pulse = reduce ? 0 : (Math.sin(now / 380) + 1) / 2;
    for (const p of pts) {
      const { b } = p; const hot = b.r.status === "Act now"; const on = hover === b;
      const fade = 0.55 + 0.45 * ((p.depth / G.R + 1) / 2);
      g.globalAlpha = fade;
      // foot on the plate
      ellipse(p.x, p.y, hot ? 5 : 3.5, (hot ? 5 : 3.5) * G.tilt); g.fillStyle = b.st.color; g.fill();
      // stem
      const stem = g.createLinearGradient(p.x, p.y, p.hx, p.hy);
      stem.addColorStop(0, `${b.st.color}22`); stem.addColorStop(1, b.st.color);
      g.strokeStyle = stem; g.lineWidth = hot ? 2.4 : 1.6;
      g.beginPath(); g.moveTo(p.x, p.y); g.lineTo(p.hx, p.hy); g.stroke();
      // head
      if (hot) {
        g.shadowColor = C.coral; g.shadowBlur = dark ? 16 : 10;
        g.beginPath(); g.arc(p.hx, p.hy, 9 + 6 * pulse, 0, TAU); g.fillStyle = `rgba(255,90,78,${0.22 * (1 - pulse)})`; g.fill();
      }
      g.beginPath(); g.arc(p.hx, p.hy, on ? 8 : hot ? 6.5 : 4.5, 0, TAU);
      g.fillStyle = b.st.color; g.fill();
      g.shadowBlur = 0;
      g.lineWidth = on ? 2.5 : 1.5; g.strokeStyle = on ? C.text : C.card; g.stroke();
      g.globalAlpha = 1;
      p.b.screen = { x: p.hx, y: p.hy, depth: p.depth };
    }
    // sector labels, turning with the plate: drawn last, on a halo, so the beacons never hide them
    for (const [label, ang] of sectorLabels) {
      const [u, w] = split(ang);
      g.font = "700 12px 'Segoe UI', system-ui, sans-serif";
      g.globalAlpha = 0.55 + 0.45 * (1 - (w + 1) / 2 * 0.6);
      const lx = Math.max(70, Math.min(W - 70, G.cx + u * G.R * 1.12));
      const ly = G.cy + w * G.R * G.tilt * 1.12 + 4;
      g.lineJoin = "round"; g.lineWidth = 5; g.strokeStyle = C.card; g.strokeText(label, lx, ly);
      g.fillStyle = C.muted; g.fillText(label, lx, ly);
      g.globalAlpha = 1;
    }
    // centre
    g.beginPath(); g.arc(G.cx, G.cy, 4, 0, TAU); g.fillStyle = C.text; g.fill();
  }

  function loop(now) {
    if (!host.isConnected) { cancelAnimationFrame(raf); ro.disconnect(); return; }
    if (!drag && !reduce) phi += 0.0016;
    draw(now);
    raf = requestAnimationFrame(loop);
  }

  // interaction: drag to turn, hover for a summary, click to open
  const pick = (e) => {
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    let best = null, bestD = 14;
    for (const b of beacons) {
      if (!b.screen) continue;
      const d = Math.hypot(b.screen.x - x, b.screen.y - y);
      if (d < bestD || (d === bestD && best && b.screen.depth > best.screen.depth)) { best = b; bestD = d; }
    }
    return best;
  };
  canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, moved: false }; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", (e) => {
    if (drag) {
      const dx = e.clientX - drag.x;
      if (Math.abs(dx) > 2) drag.moved = true;
      phi += dx * 0.008; drag.x = e.clientX; hideTip();
      if (reduce) draw(performance.now());
      return;
    }
    const b = pick(e);
    if (b !== hover) { hover = b; if (reduce) draw(performance.now()); }
    canvas.style.cursor = b ? "pointer" : "grab";
    if (b) {
      showTip(`<b>${esc(b.r.title)}</b>${esc(b.st.label)} · score ${b.r.score}<br><span style="opacity:.8">${esc(b.r.reasons[0])}</span>`,
        e.clientX, e.clientY);
    } else hideTip();
  });
  canvas.addEventListener("pointerup", (e) => {
    const moved = drag?.moved; drag = null;
    if (!moved) { const b = pick(e); if (b && onOpen) { hideTip(); onOpen(b.r.id); } }
  });
  canvas.addEventListener("pointerleave", () => { hover = null; hideTip(); });

  const ro = new ResizeObserver(resize);
  ro.observe(host);
  resize();
  if (!reduce) raf = requestAnimationFrame(loop);
  return { destroy() { cancelAnimationFrame(raf); ro.disconnect(); } };
}
