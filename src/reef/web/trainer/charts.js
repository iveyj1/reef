// Small hand-built SVG charts: timeline strip charts, P–h diagram, charge bars.
import { conv, fmt, number, value } from "./units.js";

function niceTicks(min, max, count = 4) {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return [];
  if (max - min < 1e-9) {
    const pad = Math.max(Math.abs(min) * 0.05, 1);
    min = min >= 0 ? Math.max(0, min - pad) : min - pad;
    max += pad;
  }
  const raw = (max - min) / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => raw <= s) || 10 * mag;
  const ticks = [];
  const first = Math.floor(min / step) * step;
  for (let t = first; ticks.length < 50; t += step) {
    ticks.push(+t.toFixed(10));
    if (t >= max - 1e-9) break;
  }
  return ticks;
}

function decimalsFor(ticks) {
  if (ticks.length < 2) return 0;
  const step = Math.abs(ticks[1] - ticks[0]);
  for (let digits = 0; digits < 4; digits++) {
    if (Math.abs(step * 10 ** digits - Math.round(step * 10 ** digits)) < 1e-6) return digits;
  }
  return 3;
}

const rem = () => parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;

// ------------------------------------------------------------------ strip chart

export function stripChart(el, { title, unit, times, values, cursor, events, onCursor, formatValue }) {
  const width = Math.max(el.clientWidth, 200);
  const height = Math.round(7.5 * rem());
  const m = { l: 44, r: 12, t: 8, b: 22 };
  const finite = values.filter((v) => v !== null && Number.isFinite(v));
  const ticks = niceTicks(Math.min(...finite), Math.max(...finite));
  const yMin = ticks[0] ?? 0;
  const yMax = ticks[ticks.length - 1] ?? 1;
  const tMax = times[times.length - 1] || 1;
  const x = (t) => m.l + ((width - m.l - m.r) * t) / tMax;
  const y = (v) => m.t + (height - m.t - m.b) * (1 - (v - yMin) / (yMax - yMin || 1));
  const digits = decimalsFor(ticks);

  let grid = "";
  for (const t of ticks) {
    grid += `<line class="grid" x1="${m.l}" x2="${width - m.r}" y1="${y(t)}" y2="${y(t)}"/>
      <text class="axis" x="${m.l - 6}" y="${y(t) + 4}" text-anchor="end">${number(t, digits)}</text>`;
  }
  for (const t of niceTicks(0, tMax, 4).filter((t) => t <= tMax)) {
    grid += `<text class="axis" x="${x(t)}" y="${height - 6}" text-anchor="middle">${number(t, 0)}</text>`;
  }
  let marks = "";
  for (const event of events || []) {
    marks += `<line class="event-line" x1="${x(event.start)}" x2="${x(event.start)}" y1="${m.t}" y2="${height - m.b}"/>`;
    if (event.duration > 0) {
      marks += `<rect class="event-ramp" x="${x(event.start)}" y="${m.t}" width="${x(event.start + event.duration) - x(event.start)}" height="${height - m.t - m.b}"/>`;
    }
  }
  // line with gaps for failed frames
  let path = "";
  let pen = false;
  values.forEach((v, i) => {
    if (v === null || !Number.isFinite(v)) {
      pen = false;
      return;
    }
    path += `${pen ? "L" : "M"}${x(times[i]).toFixed(1)} ${y(v).toFixed(1)} `;
    pen = true;
  });
  const failed = values
    .map((v, i) => (v === null ? `<rect class="failed-band" x="${x(times[i]) - 2}" y="${m.t}" width="4" height="${height - m.t - m.b}"/>` : ""))
    .join("");
  let cursorMark = "";
  if (cursor !== null && cursor !== undefined && times[cursor] !== undefined) {
    const cx = x(times[cursor]);
    const v = values[cursor];
    cursorMark = `<line class="cursor" x1="${cx}" x2="${cx}" y1="${m.t}" y2="${height - m.b}"/>`;
    if (v !== null && Number.isFinite(v)) cursorMark += `<circle class="dot" cx="${cx}" cy="${y(v)}" r="4"/>`;
  }
  const current = cursor !== null && cursor !== undefined ? values[cursor] : values[values.length - 1];
  el.innerHTML = `<div class="strip-head"><span>${title}</span><span class="strip-value">${
    current === null || current === undefined ? "—" : formatValue(current)
  }</span></div>
    <svg width="${width}" height="${height}" role="img" aria-label="${title} over time">
      ${marks}${grid}${failed}<path class="series" d="${path}"/>${cursorMark}
      <rect class="hit" x="${m.l}" y="0" width="${width - m.l - m.r}" height="${height}"/>
    </svg>`;
  const hit = el.querySelector(".hit");
  const pick = (event) => {
    const box = hit.getBoundingClientRect();
    const t = ((event.clientX - box.left) / box.width) * tMax;
    let best = 0;
    times.forEach((time, i) => {
      if (Math.abs(time - t) < Math.abs(times[best] - t)) best = i;
    });
    onCursor(best);
  };
  hit.addEventListener("pointermove", pick);
  hit.addEventListener("pointerdown", pick);
  el.setAttribute("data-unit", unit);
}

// ------------------------------------------------------------------ P–h diagram

export function phChart(el, dome, current, baseline, system) {
  const width = Math.max(el.clientWidth, 220);
  const height = Math.round(14 * rem());
  const m = { l: 48, r: 12, t: 10, b: 30 };
  const pressures = dome.map((d) => d.p);
  const pMin = Math.min(...pressures), pMax = Math.max(...pressures);
  const hMin = 150e3, hMax = 500e3;
  const x = (h) => m.l + ((width - m.l - m.r) * (h - hMin)) / (hMax - hMin);
  const y = (p) => m.t + (height - m.t - m.b) * (1 - (Math.log(p) - Math.log(pMin)) / (Math.log(pMax) - Math.log(pMin)));
  const domePath =
    dome.map((d, i) => `${i ? "L" : "M"}${x(d.hl).toFixed(1)} ${y(d.p).toFixed(1)}`).join(" ") +
    " " +
    [...dome].reverse().map((d) => `L${x(d.hv).toFixed(1)} ${y(d.p).toFixed(1)}`).join(" ");
  const cycle = (result) => {
    if (!result) return "";
    const s = result.states;
    const pts = [
      [s.suction.enthalpy_j_per_kg, s.suction.pressure_pa],
      [s.discharge.enthalpy_j_per_kg, s.discharge.pressure_pa],
      [s.condenser_outlet.enthalpy_j_per_kg, s.discharge.pressure_pa],
      [s.metering_inlet.enthalpy_j_per_kg, s.metering_inlet.pressure_pa],
      [s.evaporator_inlet.enthalpy_j_per_kg, s.suction.pressure_pa],
    ];
    return pts.map(([h, p], i) => `${i ? "L" : "M"}${x(h).toFixed(1)} ${y(p).toFixed(1)}`).join(" ") + " Z";
  };
  const pc = conv(system, "pressure");
  let grid = "";
  const gaugeTicks = system === "ip" ? [50, 100, 200, 400, 600] : [250, 500, 1000, 2000, 4000];
  const toAbs = system === "ip" ? (g) => g * 6894.757 + 101325 : (g) => g * 1000 + 101325;
  for (const g of gaugeTicks) {
    const p = toAbs(g);
    if (p < pMin || p > pMax) continue;
    grid += `<line class="grid" x1="${m.l}" x2="${width - m.r}" y1="${y(p)}" y2="${y(p)}"/>
      <text class="axis" x="${m.l - 6}" y="${y(p) + 4}" text-anchor="end">${number(g, 0)}</text>`;
  }
  for (const h of [200e3, 300e3, 400e3]) {
    const label = system === "ip" ? number(h / 2326, 0) : number(h / 1000, 0);
    grid += `<text class="axis" x="${x(h)}" y="${height - 16}" text-anchor="middle">${label}</text>`;
  }
  const hUnit = system === "ip" ? "Btu/lb" : "kJ/kg";
  const showGhost = baseline && baseline !== current;
  el.innerHTML = `<svg width="${width}" height="${height}" role="img" aria-label="Pressure-enthalpy diagram">
      ${grid}
      <path class="dome" d="${domePath}"/>
      ${showGhost ? `<path class="cycle ghost" d="${cycle(baseline)}"/>` : ""}
      <path class="cycle" d="${cycle(current)}"/>
      <text class="axis" x="${width - m.r}" y="${height - 2}" text-anchor="end">Enthalpy, ${hUnit}</text>
      <text class="axis" x="${m.l}" y="${m.t + 2}" dy="8">${pc.unit} (log)</text>
    </svg>
    <div class="legend">
      <span><i class="key key-line"></i>Current</span>
      ${showGhost ? `<span><i class="key key-ghost"></i>No fault</span>` : ""}
      <span><i class="key key-dome"></i>Saturation dome</span>
    </div>`;
}

// ------------------------------------------------------------------ charge distribution

const COMPONENTS = [
  { label: "Condenser", parts: [["condenser_liquid", "liquid"], ["condenser_two_phase", "two"], ["condenser_vapor", "vapor"]] },
  { label: "Liquid line", parts: [["liquid_line", "line"]] },
  { label: "Evaporator", parts: [["evaporator_two_phase", "two"], ["evaporator_vapor", "vapor"]] },
  { label: "Suction line", parts: [["suction_line", "suction"]] },
  { label: "Compressor & discharge", parts: [["compressor_and_discharge", "vapor"]] },
];

const PHASE = { liquid: "ph-liquid", two_phase: "ph-two", vapor: "ph-vapor" };

export function chargeBars(el, result, baseline, system) {
  if (!result) {
    el.innerHTML = `<p class="muted">No operating point.</p>`;
    return;
  }
  const regions = result.charge.regions_kg;
  const linePhase = PHASE[result.states.metering_inlet.phase] || "ph-liquid";
  const suctionPhase = PHASE[result.states.suction.phase] || "ph-vapor";
  const cls = { liquid: "ph-liquid", two: "ph-two", vapor: "ph-vapor", line: linePhase, suction: suctionPhase };
  const totals = COMPONENTS.map((c) => c.parts.reduce((sum, [k]) => sum + regions[k], 0));
  const maxTotal = Math.max(1.6, ...totals);
  const nominal = result.charge.nominal_kg;
  const pct = (100 * result.charge.configured_kg) / nominal;
  let rows = "";
  COMPONENTS.forEach((component, i) => {
    let segs = "";
    component.parts.forEach(([key, kind]) => {
      const w = (100 * regions[key]) / maxTotal;
      if (w > 0.05) segs += `<span class="seg ${cls[kind]}" style="width:${w.toFixed(2)}%" title="${key.replace(/_/g, " ")}: ${fmt(system, "mass", regions[key])}"></span>`;
    });
    // The delta line is always present (blank when there is nothing to
    // compare) so the card keeps a constant height as faults come and go.
    let deltaText = "&nbsp;";
    if (baseline && baseline !== result) {
      const b = component.parts.reduce((sum, [k]) => sum + baseline.charge.regions_kg[k], 0);
      const d = value(system, "mass", totals[i]) - value(system, "mass", b);
      if (Math.abs(d) >= 0.01) deltaText = `${d > 0 ? "+" : "−"}${number(Math.abs(d), 2)}`;
    }
    const delta = `<span class="delta">${deltaText}</span>`;
    rows += `<div class="charge-row"><div class="charge-label">${component.label}</div>
      <div class="charge-bar">${segs}</div>
      <div class="charge-value">${fmt(system, "mass", totals[i])}${delta}</div></div>`;
  });
  el.innerHTML = `<div class="charge-total"><span class="big">${fmt(system, "mass", result.charge.configured_kg)}</span>
      <span class="muted">${number(pct, 0)}% of nominal ${fmt(system, "mass", nominal)}</span></div>
    ${rows}
    <div class="legend"><span><i class="key ph-liquid"></i>Liquid</span><span><i class="key ph-two"></i>Two-phase</span><span><i class="key ph-vapor"></i>Vapor</span>
    <span class="muted ${baseline && baseline !== result ? "" : "invisible"}">± vs no fault</span></div>`;
}
