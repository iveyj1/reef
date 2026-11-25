// System schematic: coils drawn as bars split into refrigerant zones, lines
// coloured by phase. Pure function: result -> SVG markup.
import { fmt } from "./units.js";

const W = 800;
const H = 400;

function phaseClass(phase) {
  if (phase === "liquid") return "ph-liquid";
  if (phase === "two_phase") return "ph-two";
  return "ph-vapor";
}

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
}

function tag(x, y, label, value, anchor = "middle", extra = "", title = "") {
  const width = Math.max(64, (label.length + value.length) * 6.6 + 18);
  const left = anchor === "middle" ? x - width / 2 : anchor === "end" ? x - width : x;
  return `<g class="tag ${extra}" transform="translate(${left},${y - 11})">
    ${title ? `<title>${esc(title)}</title>` : ""}
    <rect width="${width}" height="22" rx="11"/>
    <text x="10" y="15"><tspan class="tag-label">${esc(label)}</tspan> <tspan class="tag-value">${esc(value)}</tspan></text>
  </g>`;
}

// Segments drawn in flow order starting at `start` heading in `dir` (+1 right, -1 left).
function coil(x, y, width, zones, order, dir) {
  const h = 28;
  let out = `<rect class="coil-track" x="${x}" y="${y}" width="${width}" height="${h}" rx="6"/>`;
  const gap = 2;
  let cursor = dir > 0 ? x : x + width;
  const parts = order.filter((z) => zones[z.key] > 0.002);
  parts.forEach((zone, i) => {
    const full = zones[zone.key] * width;
    const w = Math.max(full - (i < parts.length - 1 ? gap : 0), 1);
    const left = dir > 0 ? cursor : cursor - w;
    out += `<rect class="zone ${zone.cls}" x="${left.toFixed(1)}" y="${y}" width="${w.toFixed(1)}" height="${h}" rx="5"><title>${zone.label} ${(zones[zone.key] * 100).toFixed(0)} % of coil</title></rect>`;
    cursor += dir * full;
  });
  return out;
}

function zoneCaption(zones, order) {
  return order
    .filter((z) => zones[z.key] > 0.002)
    .map((z) => `${z.label} ${(zones[z.key] * 100).toFixed(0)}%`)
    .join("  ·  ");
}

const COND_ORDER = [
  { key: "vapor", cls: "ph-vapor", label: "Vapor" },
  { key: "two_phase", cls: "ph-two", label: "Condensing" },
  { key: "liquid", cls: "ph-liquid", label: "Subcooled" },
];
const EVAP_ORDER = [
  { key: "liquid", cls: "ph-liquid", label: "Liquid" },
  { key: "two_phase", cls: "ph-two", label: "Boiling" },
  { key: "vapor", cls: "ph-vapor", label: "Superheat" },
];

export function renderSchematic(result, system, device, inputs) {
  if (!result) return emptySchematic();
  const r = result.readings;
  const s = result.states;
  const T = (c) => fmt(system, "temperature", c);
  const D = (k) => fmt(system, "delta", k);
  const restricted = (result.metering.liquid_line_restriction_drop_pa || 0) > 1000;
  const condOutPhase = phaseClass(s.condenser_outlet.phase);
  const meterInPhase = phaseClass(s.metering_inlet.phase);
  const suctionPhase = phaseClass(s.suction.phase);
  const flash = result.qualities.metering_inlet;

  const condX = 480, condW = 260, coilY = 96;
  const evapX = 80, evapW = 240, evapY = 250;

  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="System schematic">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
      <path d="M2 1 L8 5 L2 9" class="arrowhead"/>
    </marker>
  </defs>
  <rect class="unit-frame" x="16" y="16" width="344" height="368" rx="14"/>
  <rect class="unit-frame" x="440" y="16" width="344" height="368" rx="14"/>
  <text class="unit-label" x="32" y="40">Indoor unit</text>
  <text class="unit-label" x="456" y="40">Outdoor unit</text>
  <text class="unit-label muted" x="400" y="40" text-anchor="middle">Line set</text>

  <!-- refrigerant lines -->
  <path class="pipe ph-vapor" d="M692 300 H760 V110 H740"/>
  <path class="pipe ${condOutPhase}" d="M480 110 H${restricted ? 462 : 440}"/>
  <path class="pipe ${meterInPhase}" d="M${restricted ? 448 : 440} 110 H60 V150"/>
  <path class="pipe ph-two" d="M60 200 V264 H80"/>
  <path class="pipe ${suctionPhase}" d="M320 264 H345 V300 H628"/>
  <path class="flow" d="M760 220 V180" marker-end="url(#arrow)"/>
  <path class="flow" d="M250 110 H210" marker-end="url(#arrow)"/>
  <path class="flow" d="M500 300 H540" marker-end="url(#arrow)"/>
  `;

  // coils
  svg += coil(condX, coilY, condW, result.zones.condenser, COND_ORDER, -1);
  svg += `<text class="comp-label" x="${condX}" y="${coilY - 12}">Condenser</text>`;
  svg += `<text class="sat-reading" x="${condX + condW}" y="${coilY - 12}" text-anchor="end">Cond. sat. ${T(r.condensing_c)}<title>Pressure-derived condensing saturation indication; bubble reference for blends.</title></text>`;
  svg += `<text class="zone-note" x="${condX + condW}" y="${coilY + 43}" text-anchor="end">Coil area fraction</text>`;
  svg += `<text class="caption" x="${condX + condW}" y="${coilY + 57}" text-anchor="end">${zoneCaption(result.zones.condenser, COND_ORDER)}</text>`;
  svg += coil(evapX, evapY, evapW, result.zones.evaporator, EVAP_ORDER, 1);
  svg += `<text class="comp-label" x="${evapX}" y="${evapY - 9}">Evaporator</text>`;
  svg += `<text class="sat-reading" x="${evapX + evapW}" y="${evapY - 9}" text-anchor="end">Evap. sat. ${T(r.evaporating_c)}<title>Evaporating saturation temperature; dew reference for blends.</title></text>`;
  svg += `<text class="zone-note" x="${evapX}" y="${evapY + 43}">Coil area fraction</text>`;
  svg += `<text class="caption" x="${evapX}" y="${evapY + 57}">${zoneCaption(result.zones.evaporator, EVAP_ORDER)}</text>`;

  // air streams
  svg += `<text class="air" x="${condX}" y="${coilY + 76}">Outdoor air ${T(r.outdoor_air_c)} → ${T(r.condenser_leaving_air_c)}</text>`;
  svg += `<text class="air" x="${evapX}" y="${evapY + 79}">Return ${T(r.return_air_c)} → supply ${T(r.supply_air_c)}</text>`;
  svg += `<text class="air muted" x="${evapX}" y="${evapY + 97}">Split ${D(r.indoor_delta_t_k)} · ${result.air.coil_surface_state} coil</text>`;

  // drier / restriction
  if (restricted) {
    svg += `<rect class="drier active" x="448" y="101" width="18" height="18" rx="3"><title>Restricted filter drier</title></rect>`;
  } else {
    svg += `<rect class="drier" x="452" y="104" width="12" height="12" rx="2"><title>Filter drier</title></rect>`;
  }

  // metering device
  if (device === "txv") {
    const open = result.metering.opening_fraction;
    svg += `<path class="valve" d="M48 152 L72 152 L48 198 L72 198 Z"/>
      <path class="bulb-line" d="M72 175 H100 Q110 175 110 185 V214 Q110 222 120 222 H330 V258"/>
      <circle class="bulb" cx="330" cy="262" r="5"/>
      <text class="comp-label" x="84" y="160">TXV</text>
      <text class="caption" x="84" y="176">${(open * 100).toFixed(0)}% open</text>`;
  } else {
    svg += `<rect class="valve" x="50" y="150" width="20" height="50" rx="4"/>
      <rect class="orifice" x="58" y="150" width="4" height="50"/>
      <text class="comp-label" x="84" y="168">Piston</text>`;
  }

  // compressor
  svg += `<circle class="compressor" cx="660" cy="300" r="32"/>
    <path class="compressor-mark" d="M644 312 L676 288 M644 288 L676 312"/>
    <text class="comp-label" x="660" y="356" text-anchor="middle">Compressor</text>
    <text class="caption" x="660" y="372" text-anchor="middle">${fmt(system, "current", r.compressor_current_a)}</text>`;

  // temperature tags
  svg += tag(760, 236, "Discharge", T(r.discharge_c), "end");
  svg += tag(400, 82, "Liquid", T(r.liquid_line_c));
  svg += tag(400, 146, "Subcool", D(r.subcooling_k), "middle", "", "Condensing saturation temperature minus liquid-line temperature. This is a temperature difference, not an absolute temperature.");
  svg += tag(400, 298, "Superheat", D(r.superheat_k), "middle", "", "Suction temperature minus evaporating saturation temperature. This is a temperature difference, not an absolute temperature.");
  svg += tag(470, 326, "Suction", T(r.suction_line_c), "middle");
  if (restricted) svg += tag(200, 82, "After drier", T(r.metering_inlet_c), "middle", "warn");
  if (flash > 0.001) svg += tag(200, 136, "Flash gas", `${(flash * 100).toFixed(0)}% vapor`, "middle", "warn");
  if (result.flags.floodback) svg += tag(470, 274, "Liquid floodback", `${((1 - result.qualities.evaporator_outlet) * 100).toFixed(0)}% liquid`, "middle", "warn");

  svg += `</svg>`;
  return svg;
}

function emptySchematic() {
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="No solution">
    <rect class="unit-frame" x="16" y="16" width="344" height="368" rx="14"/>
    <rect class="unit-frame" x="440" y="16" width="344" height="368" rx="14"/>
    <text class="unit-label" x="400" y="205" text-anchor="middle">No operating point</text>
  </svg>`;
}

// Manifold-style gauge: 270° sweep, needle, and a baseline tick.
export function renderGauge({ title, side, display, unit, sat, min, max, valueDisplay, baselineDisplay }) {
  const cx = 70, cy = 70, rad = 54;
  const start = Math.PI * 0.75, sweep = Math.PI * 1.5;
  const angle = (v) => start + sweep * Math.min(Math.max((v - min) / (max - min), 0), 1);
  const point = (a, rr) => [cx + rr * Math.cos(a), cy + rr * Math.sin(a)];
  const [ax, ay] = point(start, rad);
  const [bx, by] = point(start + sweep, rad);
  let ticks = "";
  for (let i = 0; i <= 10; i++) {
    const a = start + (sweep * i) / 10;
    const [x1, y1] = point(a, rad - (i % 5 === 0 ? 9 : 5));
    const [x2, y2] = point(a, rad);
    ticks += `<line class="g-tick" x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}"/>`;
  }
  let needle = "";
  if (valueDisplay !== null) {
    const [nx, ny] = point(angle(valueDisplay), rad - 12);
    needle = `<line class="g-needle" x1="${cx}" y1="${cy}" x2="${nx.toFixed(1)}" y2="${ny.toFixed(1)}"/>`;
  }
  let ghost = "";
  if (baselineDisplay !== null && baselineDisplay !== undefined) {
    const [gx1, gy1] = point(angle(baselineDisplay), rad + 2);
    const [gx2, gy2] = point(angle(baselineDisplay), rad - 10);
    ghost = `<line class="g-ghost" x1="${gx1.toFixed(1)}" y1="${gy1.toFixed(1)}" x2="${gx2.toFixed(1)}" y2="${gy2.toFixed(1)}"><title>No-fault reading</title></line>`;
  }
  return `<div class="gauge ${side}">
    <svg viewBox="0 0 140 120" aria-hidden="true">
      <path class="g-arc" d="M${ax.toFixed(1)} ${ay.toFixed(1)} A${rad} ${rad} 0 1 1 ${bx.toFixed(1)} ${by.toFixed(1)}"/>
      ${ticks}${ghost}${needle}<circle class="g-hub" cx="${cx}" cy="${cy}" r="5"/>
    </svg>
    <div class="gauge-text">
      <div class="gauge-title">${esc(title)}</div>
      <div class="gauge-value">${esc(display)} <span>${esc(unit)}</span></div>
      <div class="gauge-sat">${esc(sat)}</div>
    </div>
  </div>`;
}
