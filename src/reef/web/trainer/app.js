import { chargeBars, phChart, stripChart } from "./charts.js";
import { renderGauge, renderSchematic } from "./schematic.js";
import { compact, conv, deltaValue, fmt, number, unitOf, value } from "./units.js";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const state = {
  meta: null,
  device: "txv",
  units: "ip",
  conditions: {},
  faults: {},
  live: { result: null, baseline: null, error: null, baselineError: null },
  timeline: null,
  frame: null,
  playing: null,
  loop: false,
  mode: "quasi_steady",
  layout: readPreference("reef-layout", "tabs"),
  tab: readPreference("reef-tab", "system"),
  events: [],
  showNormal: false,
  seq: 0,
};

function readPreference(key, fallback) {
  try {
    return localStorage.getItem(key) || fallback;
  } catch {
    return fallback;
  }
}

function writePreference(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* storage unavailable: preference lasts for this page only */
  }
}

// Charts draw at their container's pixel width; skip hidden ones and redraw
// when they become visible or their size changes (window resize or zoom).
const visible = (el) => el.offsetParent !== null && el.clientWidth > 0;

const STRIPS = [
  ["suction_pressure_pa", "Suction pressure", "pressure"],
  ["head_pressure_pa", "Head pressure", "pressure"],
  ["superheat_k", "Superheat", "delta"],
  ["subcooling_k", "Subcooling", "delta"],
  ["condenser_outlet_quality", "Condenser outlet vapor", "quality"],
  ["discharge_c", "Discharge temperature", "temperature"],
  ["compressor_current_a", "Compressor current", "current"],
  ["capacity_w", "Capacity", "capacity"],
];

const PRESETS = {
  leak: { label: "Slow leak", events: [{ target: "fault:undercharge", value: 1, start: 5, duration: 60 }] },
  filter: { label: "Filter loading", events: [{ target: "fault:low_indoor_airflow", value: 0.9, start: 5, duration: 50 }] },
  afternoon: { label: "Hot afternoon", events: [{ target: "condition:outdoor_c", value: 41, start: 5, duration: 40 }] },
  fan: { label: "Condenser fan fails", events: [{ target: "fault:outdoor_fan_failure", value: 1, start: 10, duration: 2 }] },
  drier: { label: "Drier plugging", events: [{ target: "fault:liquid_line_restriction", value: 1, start: 5, duration: 50 }] },
  overcharge: { label: "Overcharging", events: [{ target: "fault:overcharge", value: 1, start: 5, duration: 40 }] },
};

// ------------------------------------------------------------------ API

async function api(path, body) {
  const response = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = await response.json();
  if (!response.ok) throw new Error(data.message || data.error || response.statusText);
  return data;
}

// ------------------------------------------------------------------ controls

function conditionDef(id) {
  return state.meta.conditions.find((c) => c.id === id);
}

function toDisplay(kind, si) {
  return conv(state.units, kind).to(si);
}

function fromDisplay(kind, shown) {
  const c = conv(state.units, kind);
  return c.from ? c.from(shown) : shown;
}

function buildConditions() {
  const host = $("#conditions");
  host.innerHTML = "";
  for (const def of state.meta.conditions) {
    const min = toDisplay(def.kind, def.min), max = toDisplay(def.kind, def.max);
    const step = def.kind === "temperature" ? (state.units === "ip" ? 1 : 0.5) : 1;
    const row = document.createElement("label");
    row.className = "slider-row";
    row.innerHTML = `<span class="slider-label">${def.label}</span>
      <output></output>
      <input type="range" min="${min}" max="${max}" step="${step}">`;
    const input = $("input", row);
    input.value = toDisplay(def.kind, state.conditions[def.id]);
    const sync = () => {
      $("output", row).textContent = fmt(state.units, def.kind, state.conditions[def.id]);
    };
    input.addEventListener("input", () => {
      state.conditions[def.id] = fromDisplay(def.kind, Number(input.value));
      sync();
      scheduleSolve();
    });
    sync();
    host.append(row);
  }
}

const CHARGE_SNAP_PERCENT = 5;

function buildChargeFaultControl(host) {
  const undercharge = state.meta.faults.find((fault) => fault.id === "undercharge");
  const overcharge = state.meta.faults.find((fault) => fault.id === "overcharge");
  if (!undercharge?.devices.includes(state.device) || !overcharge?.devices.includes(state.device)) return;
  const row = document.createElement("div");
  row.className = "fault-row charge-fault-row";
  row.innerHTML = `<div class="fault-head">
      <span class="fault-label">Refrigerant charge condition</span>
      <output></output>
      <button class="icon-btn" title="About charge faults" aria-label="About undercharge and overcharge">i</button>
    </div>
    <input type="range" min="-100" max="100" step="5" value="0" aria-label="Refrigerant charge condition; left is undercharge, center is normal, right is overcharge">
    <div class="charge-fault-scale"><span>Undercharge</span><span>Normal</span><span>Overcharge</span></div>
    <div class="fault-note">Left: ${undercharge.severity_meaning}. Right: ${overcharge.severity_meaning}.</div>`;
  const input = $("input", row);
  const initial = state.faults.overcharge ? state.faults.overcharge * 100 : state.faults.undercharge ? -state.faults.undercharge * 100 : 0;
  input.value = initial;
  const sync = (percent) => {
    const magnitude = Math.abs(percent);
    $("output", row).textContent = percent < 0 ? `Under ${magnitude}%` : percent > 0 ? `Over ${magnitude}%` : "Normal";
    row.classList.toggle("active", percent !== 0);
    row.classList.toggle("undercharge", percent < 0);
    row.classList.toggle("overcharge", percent > 0);
  };
  const apply = (rawPercent) => {
    const percent = Math.abs(rawPercent) <= CHARGE_SNAP_PERCENT ? 0 : rawPercent;
    input.value = percent;
    delete state.faults.undercharge;
    delete state.faults.overcharge;
    if (percent < 0) state.faults.undercharge = Math.abs(percent) / 100;
    if (percent > 0) state.faults.overcharge = percent / 100;
    sync(percent);
    updateFaultCount();
    scheduleSolve();
  };
  input.addEventListener("input", () => apply(Number(input.value)));
  input.addEventListener("keydown", (event) => {
    if (Number(input.value) !== 0) return;
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      apply(-10);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      apply(10);
    }
  });
  $(".icon-btn", row).addEventListener("click", () => openHelp("fault", "undercharge"));
  sync(initial);
  host.append(row);
}

function buildFaults() {
  const host = $("#faults");
  host.innerHTML = "";
  buildChargeFaultControl(host);
  for (const fault of state.meta.faults) {
    if (["undercharge", "overcharge"].includes(fault.id)) continue;
    if (!fault.devices.includes(state.device)) continue;
    const row = document.createElement("div");
    row.className = "fault-row";
    row.innerHTML = `<div class="fault-head">
        <span class="fault-label">${fault.label}</span>
        <output>${Math.round((state.faults[fault.id] || 0) * 100)}%</output>
        <button class="icon-btn" title="About this fault" aria-label="About ${fault.label}">i</button>
      </div>
      <input type="range" min="0" max="100" step="5" value="${Math.round((state.faults[fault.id] || 0) * 100)}" aria-label="${fault.label} severity">
      <div class="fault-note">${fault.severity_meaning}</div>`;
    const input = $("input", row);
    const sync = () => {
      const v = Number(input.value);
      $("output", row).textContent = `${v}%`;
      row.classList.toggle("active", v > 0);
    };
    input.addEventListener("input", () => {
      const v = Number(input.value) / 100;
      if (v > 0) state.faults[fault.id] = v;
      else delete state.faults[fault.id];
      sync();
      updateFaultCount();
      scheduleSolve();
    });
    $(".icon-btn", row).addEventListener("click", () => openHelp("fault", fault.id));
    sync();
    host.append(row);
  }
  updateFaultCount();
}

function updateFaultCount() {
  const n = Object.keys(state.faults).length;
  $("#fault-count").textContent = n ? `${n} active` : "none";
  $("#clear-faults").disabled = n === 0;
}

function resetConditions() {
  const design = state.meta.devices[state.device].design;
  state.conditions = { outdoor_c: design.outdoor_c, indoor_c: design.indoor_c, indoor_rh: design.indoor_rh };
}

function setSegmented(group, valueName) {
  $$(`[data-group="${group}"] button`).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.value === valueName)));
}

// ------------------------------------------------------------------ live solve

let timer = null;
function scheduleSolve() {
  clearTimeout(timer);
  $("#status").textContent = "Solving…";
  $("#status").className = "status busy";
  timer = setTimeout(solveNow, 180);
}

async function solveNow() {
  const seq = ++state.seq;
  try {
    const data = await api("/api/solve", { device: state.device, conditions: state.conditions, faults: state.faults });
    if (seq !== state.seq) return;
    const faulted = Object.keys(state.faults).length > 0;
    state.live = {
      result: data.result,
      baseline: faulted ? data.baseline : null,
      error: data.error,
      baselineError: faulted ? data.baseline_error : null,
    };
  } catch (error) {
    if (seq !== state.seq) return;
    state.live = { result: null, baseline: null, error: error.message, baselineError: null };
  }
  if (state.frame === null) render();
}

// ------------------------------------------------------------------ rendering

function currentView() {
  if (state.frame !== null && state.timeline) {
    const frame = state.timeline.frames[state.frame];
    const start = state.timeline.frames[0];
    return {
      result: frame.ok ? frame.result : null,
      baseline: start.ok ? start.result : null,
      error: frame.ok ? null : frame.error,
      compareLabel: "Start",
      time: state.timeline.times[state.frame],
      operatingMode: "timeline",
    };
  }
  if (state.showNormal) {
    const hasFaults = Object.keys(state.faults).length > 0;
    return {
      result: hasFaults ? state.live.baseline : state.live.result,
      baseline: null,
      error: hasFaults ? state.live.baselineError : state.live.error,
      baselineError: null,
      compareLabel: "",
      operatingMode: "normal",
    };
  }
  return {
    ...state.live,
    compareLabel: "No fault",
    operatingMode: Object.keys(state.faults).length ? "faulted" : "normal",
  };
}

function updateNormalViewToggle() {
  const button = $("#normal-view-toggle");
  button.setAttribute("aria-checked", String(state.showNormal));
  button.disabled = state.frame !== null;
  button.title = button.disabled
    ? "Return to the live operating point before switching faulted/normal view."
    : "Switch the displayed system between the configured faults and the same conditions with no faults. Fault controls are preserved.";
  $("#normal-view-label").textContent = state.showNormal ? "Normal" : "Faulted";
}

function toggleNormalView() {
  if (state.frame !== null) return;
  state.showNormal = !state.showNormal;
  render();
}

function render() {
  const view = currentView();
  const { result, baseline, error } = view;
  const status = $("#status");
  if (error) {
    status.textContent = error;
    status.className = "status error";
  } else if (view.time !== undefined) {
    status.textContent = `Timeline t = ${number(view.time, 0)}`;
    status.className = "status timeline";
  } else if (view.operatingMode === "normal" && state.showNormal) {
    status.textContent = "Normal · fault controls preserved";
    status.className = "status ok";
  } else if (view.operatingMode === "faulted") {
    status.textContent = "Faulted steady state";
    status.className = "status ok";
  } else {
    status.textContent = "Steady state · no active faults";
    status.className = "status ok";
  }
  updateNormalViewToggle();
  $("#back-to-live").hidden = view.time === undefined;
  renderFlags(result);
  $("#schematic").innerHTML = renderSchematic(result, state.units, state.device);
  renderGauges(result, baseline);
  renderTiles(result, baseline, view.compareLabel);
  renderReadings(result, baseline, view.compareLabel);
  chargeBars($("#charge"), result, baseline, state.units);
  renderPh(result, baseline);
  if (state.timeline && visible($("#strips"))) renderStrips();
}

function renderPh(result, baseline) {
  if (visible($("#ph"))) phChart($("#ph"), state.meta.dome, result, baseline, state.units);
}

function applyLayout() {
  const layout = $("#layout");
  layout.dataset.layout = state.layout;
  setSegmented("layout", state.layout);
  $$(".tabs [role=tab]").forEach((tab) => {
    const selected = tab.dataset.tab === state.tab;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
  });
  $$(".panel").forEach((panel) => panel.classList.toggle("active", panel.dataset.panel === state.tab));
}

function setTab(tab) {
  state.tab = tab;
  writePreference("reef-tab", tab);
  applyLayout();
  if (state.meta) render();
}

function renderFlags(result) {
  const host = $("#flags");
  if (!result) {
    host.innerHTML = "";
    return;
  }
  const active = Object.entries(result.flags).filter(([, on]) => on);
  host.innerHTML = active.length
    ? active.map(([key]) => `<span class="chip warn"><b aria-hidden="true">!</b>${state.meta.flags[key] || key}</span>`).join("")
    : `<span class="chip calm">No alarms</span>`;
}

function renderGauges(result, baseline) {
  const host = $("#gauges");
  const r = result?.readings;
  const b = baseline?.readings;
  const p = (si) => value(state.units, "pressure", si);
  const scale = state.units === "ip" ? { low: [0, 250], high: [0, 800] } : { low: [0, 1700], high: [0, 5500] };
  const unit = unitOf(state.units, "pressure");
  host.innerHTML =
    renderGauge({
      title: "Low side",
      side: "low",
      display: r ? number(p(r.suction_pressure_pa), 0) : "—",
      unit,
      sat: r ? `${fmt(state.units, "temperature", r.evaporating_c)} saturation` : "",
      min: scale.low[0],
      max: scale.low[1],
      valueDisplay: r ? p(r.suction_pressure_pa) : null,
      baselineDisplay: b && baseline !== result ? p(b.suction_pressure_pa) : null,
    }) +
    renderGauge({
      title: "High side",
      side: "high",
      display: r ? number(p(r.head_pressure_pa), 0) : "—",
      unit,
      sat: r ? `${fmt(state.units, "temperature", r.condensing_c)} saturation` : "",
      min: scale.high[0],
      max: scale.high[1],
      valueDisplay: r ? p(r.head_pressure_pa) : null,
      baselineDisplay: b && baseline !== result ? p(b.head_pressure_pa) : null,
    });
}

const TILES = [
  ["superheat_k", "Superheat", "delta"],
  ["subcooling_k", "Subcooling", "delta"],
  ["indoor_delta_t_k", "Temperature split", "delta"],
  ["compressor_current_a", "Compressor", "current"],
  ["capacity_w", "Capacity", "capacity"],
];

function deltaText(kind, now, base, compareLabel) {
  const d = deltaValue(state.units, kind, now, base);
  if (d === null) return "";
  const c = conv(state.units, kind);
  const digits = kind === "temperature" || kind === "delta" ? 1 : c.digits;
  const threshold = 0.5 * 10 ** -digits;
  if (Math.abs(d) < threshold) return `<span class="delta flat">no change vs ${compareLabel.toLowerCase()}</span>`;
  const shown = compact(c, Math.abs(d), digits);
  return `<span class="delta ${d > 0 ? "up" : "down"}">${d > 0 ? "▲" : "▼"} ${shown} vs ${compareLabel.toLowerCase()}</span>`;
}

function renderTiles(result, baseline, compareLabel) {
  const r = result?.readings;
  const b = baseline !== result ? baseline?.readings : null;
  $("#tiles").innerHTML = TILES.map(
    ([key, label, kind]) => `<div class="tile"><div class="tile-label">${label}</div>
      <div class="tile-value">${r ? fmt(state.units, kind, r[key]) : "—"}</div>
      ${(r && b && deltaText(kind, r[key], b[key], compareLabel)) || `<span class="delta">&nbsp;</span>`}</div>`,
  ).join("");
}

function renderReadings(result, baseline, compareLabel) {
  const r = result?.readings;
  const b = baseline?.readings;
  const showBase = b && baseline !== result;
  const groups = [];
  for (const item of state.meta.readings) {
    if (!groups.length || groups[groups.length - 1].name !== item.group) groups.push({ name: item.group, items: [] });
    groups[groups.length - 1].items.push(item);
  }
  const head = `<thead><tr><th>Reading</th><th class="num">Now</th>${showBase ? `<th class="num">${compareLabel}</th><th class="num">Change</th>` : ""}</tr></thead>`;
  $("#readings").innerHTML = groups
    .map((group, index) => {
      const rows = group.items
        .map((item) => {
          const now = r ? r[item.key] : null;
          let cells = `<td class="num">${fmt(state.units, item.kind, now)}</td>`;
          if (showBase) {
            const c = conv(state.units, item.kind);
            const d = deltaValue(state.units, item.kind, now, b[item.key]);
            const digits = item.kind === "temperature" || item.kind === "delta" ? 1 : c.digits;
            const significant = d !== null && Math.abs(d) >= Math.max(0.5 * 10 ** -digits, Math.abs(c.to(b[item.key]) || 0) * 0.02);
            const arrow = d > 0 ? "▲" : "▼";
            cells += `<td class="num muted">${fmt(state.units, item.kind, b[item.key])}</td>
              <td class="num change ${significant ? "sig" : ""}">${significant ? `${arrow} ${compact(c, Math.abs(d), digits)}` : "—"}</td>`;
          }
          return `<tr><td title="${item.label}">${item.label}</td>${cells}</tr>`;
        })
        .join("");
      // Fixed column widths keep tables aligned, so only the first table in
      // each grid column needs the header row.
      const cols = `<colgroup><col><col class="c-now">${showBase ? `<col class="c-base"><col class="c-change">` : ""}</colgroup>`;
      return `<table>${cols}<caption>${group.name}</caption>${index < 2 ? head : ""}<tbody>${rows}</tbody></table>`;
    })
    .join("");
}

// ------------------------------------------------------------------ timeline

function targetOptions(selected) {
  const options = state.meta.conditions.map((c) => [`condition:${c.id}`, c.label]);
  for (const fault of state.meta.faults) if (fault.devices.includes(state.device)) options.push([`fault:${fault.id}`, fault.label]);
  return options.map(([v, label]) => `<option value="${v}" ${v === selected ? "selected" : ""}>${label}</option>`).join("");
}

function eventKind(target) {
  if (target.startsWith("fault:")) return "fraction";
  return conditionDef(target.split(":")[1]).kind;
}

function renderEvents() {
  if (state.meta) updateTransport();
  const host = $("#events");
  if (!state.events.length) {
    host.innerHTML = `<p class="muted">No events. Pick a preset or add one. Events start from the conditions and faults set above.</p>`;
    return;
  }
  host.innerHTML = `<div class="event-row head"><span>Change</span><span>To</span><span>Start</span><span>Over</span><span></span></div>`;
  state.events.forEach((event, i) => {
    const kind = eventKind(event.target);
    const row = document.createElement("div");
    row.className = "event-row";
    row.innerHTML = `<select aria-label="Event target">${targetOptions(event.target)}</select>
      <span class="with-unit"><input type="number" step="any" aria-label="Target value" value="${number(conv(state.units, kind).to(event.value), kind === "temperature" ? 0 : 0).replace(/,/g, "")}"><i>${unitOf(state.units, kind)}</i></span>
      <input type="number" min="0" step="1" aria-label="Start time" value="${event.start}">
      <input type="number" min="0" step="1" aria-label="Ramp duration" value="${event.duration}">
      <button class="icon-btn" aria-label="Remove event">×</button>`;
    const [select, val, start, dur] = $$("select, input", row);
    select.addEventListener("change", () => {
      event.target = select.value;
      event.value = event.target.startsWith("fault:") ? 1 : state.conditions[event.target.split(":")[1]];
      renderEvents();
    });
    val.addEventListener("change", () => {
      const k = eventKind(event.target);
      event.value = fromDisplay(k, Number(val.value));
      if (k === "fraction") event.value = Math.min(Math.max(event.value, 0), 1);
    });
    start.addEventListener("change", () => (event.start = Math.max(0, Number(start.value))));
    dur.addEventListener("change", () => (event.duration = Math.max(0, Number(dur.value))));
    $("button", row).addEventListener("click", () => {
      state.events.splice(i, 1);
      renderEvents();
    });
    host.append(row);
  });
}

async function runTimeline() {
  if (!state.events.length) return;
  haltTimer();
  const button = $("#run-timeline");
  button.disabled = true;
  button.textContent = "Solving…";
  $("#timeline-status").textContent = state.mode === "quasi_steady" ? "Solving a steady state at every step — a few seconds." : "";
  try {
    state.timeline = await api("/api/timeline", {
      device: state.device,
      conditions: state.conditions,
      faults: state.faults,
      events: state.events,
      mode: state.mode,
      samples: state.mode === "quasi_steady" ? 41 : 61,
    });
    const failures = state.timeline.frames.filter((f) => !f.ok).length;
    $("#timeline-status").textContent = failures ? `${failures} step(s) outside model range (gaps in the plots).` : "";
    $("#timeline-body").hidden = false;
    const scrub = $("#scrub");
    scrub.max = state.timeline.times.length - 1;
    setFrame(0);
  } catch (error) {
    $("#timeline-status").textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Run timeline";
    updateTransport();
  }
}

function frameValue(frame, key) {
  if (!frame.ok) return null;
  if (key === "condenser_outlet_quality") return frame.result.qualities.condenser_outlet;
  return frame.result.readings[key];
}

function renderStrips() {
  const host = $("#strips");
  if (!host.children.length) {
    host.innerHTML = STRIPS.map(([key]) => `<div class="strip" data-key="${key}"></div>`).join("");
  }
  const t = state.timeline;
  for (const [key, title, kind] of STRIPS) {
    const el = $(`.strip[data-key="${key}"]`, host);
    const c = conv(state.units, kind);
    stripChart(el, {
      title,
      unit: c.unit,
      times: t.times,
      values: t.frames.map((f) => {
        const v = frameValue(f, key);
        return v === null || v === undefined ? null : c.to(v);
      }),
      cursor: state.frame,
      events: t.events,
      onCursor: (i) => setFrame(i),
      formatValue: (v) => `${number(v, kind === "delta" || kind === "temperature" ? 1 : c.digits)} ${c.unit}`,
    });
  }
}

function setFrame(index) {
  state.frame = index;
  $("#scrub").value = index;
  $("#scrub-time").textContent = `t = ${number(state.timeline.times[index], 0)}`;
  render();
  updateTransport();
}

// ------------------------------------------------------------------ transport

const FRAME_MS = 220;

function haltTimer() {
  if (state.playing) clearInterval(state.playing);
  state.playing = null;
}

async function play() {
  if (state.playing) return;
  if (!state.timeline) {
    if (!state.events.length) return;
    await runTimeline();
    if (!state.timeline) return;
  }
  const last = state.timeline.times.length - 1;
  if (state.frame === null || state.frame >= last) setFrame(0);
  state.playing = setInterval(() => {
    if (state.frame < last) setFrame(state.frame + 1);
    else if (state.loop) setFrame(0);
    else pause();
  }, FRAME_MS);
  updateTransport();
}

function pause() {
  haltTimer();
  updateTransport();
}

function stop() {
  haltTimer();
  if (state.timeline) setFrame(0);
  updateTransport();
}

function toggleLoop() {
  state.loop = !state.loop;
  updateTransport();
}

function updateTransport() {
  const hasTimeline = Boolean(state.timeline);
  const canPlay = hasTimeline || state.events.length > 0;
  const playing = Boolean(state.playing);
  const paused = !playing && hasTimeline && state.frame !== null && state.frame > 0;
  const playBtn = $("#tp-play");
  playBtn.disabled = !canPlay || playing;
  playBtn.title = !canPlay ? "Add timeline events on the Timeline tab first" : hasTimeline ? "Play timeline" : "Run and play timeline";
  playBtn.setAttribute("aria-pressed", String(playing));
  $("#tp-pause").disabled = !playing;
  $("#tp-pause").setAttribute("aria-pressed", String(paused));
  $("#tp-stop").disabled = !hasTimeline || (!playing && state.frame === 0);
  $("#tp-loop").setAttribute("aria-pressed", String(state.loop));
  $("#transport-time").textContent =
    hasTimeline && state.frame !== null ? `t ${number(state.timeline.times[state.frame], 0)} / ${number(state.timeline.horizon, 0)}` : "";
}

function backToLive() {
  haltTimer();
  state.frame = null;
  render();
  updateTransport();
}

// ------------------------------------------------------------------ help drawer

const ARROWS = { up: "▲ up", down: "▼ down", flat: "— steady", varies: "~ varies" };
const SIGNATURE_LABELS = {
  suction_pressure_pa: "Suction pressure",
  head_pressure_pa: "Head pressure",
  superheat_k: "Superheat",
  subcooling_k: "Subcooling",
  discharge_c: "Discharge temp",
  indoor_delta_t_k: "Temp split",
  compressor_current_a: "Amps",
  capacity_w: "Capacity",
};

function fidelityEntry(entry) {
  return `<article class="help-entry" id="help-${entry.id}">
    <header><h3>${entry.title}</h3>${entry.tier !== "-" ? `<span class="tier tier-${entry.tier}" title="Fidelity tier">Tier ${entry.tier}</span>` : ""}</header>
    <p class="lead">${entry.summary}</p>
    <p>${entry.represents}</p>
    ${entry.good_for.length ? `<h4>Shows well</h4><ul>${entry.good_for.map((x) => `<li>${x}</li>`).join("")}</ul>` : ""}
    ${entry.compromises.length ? `<h4>Compromises</h4><ul>${entry.compromises.map((x) => `<li>${x}</li>`).join("")}</ul>` : ""}
  </article>`;
}

function faultEntry(fault) {
  const sig = fault.signature[state.device] || fault.signature[fault.devices[0]];
  return `<article class="help-entry" id="fault-${fault.id}">
    <header><h3>${fault.label}</h3></header>
    <p class="lead">${fault.description}</p>
    <p class="muted">Severity: ${fault.severity_meaning}</p>
    <h4>Typical symptoms (${state.device === "txv" ? "TXV" : "piston"})</h4>
    <table class="sig">${Object.entries(sig)
      .map(([k, v]) => `<tr class="${fault.key_symptoms.includes(k) ? "key-symptom" : ""}"><td>${SIGNATURE_LABELS[k]}</td><td>${ARROWS[v]}</td></tr>`)
      .join("")}</table>
    <p class="muted small">Bold rows are the symptoms that identify this fault.</p>
  </article>`;
}

function openHelp(kind, id) {
  const drawer = $("#help");
  const body = $("#help-body");
  if (kind === "fault") {
    body.innerHTML = `<h2>Fault guide</h2>` + state.meta.faults.filter((f) => f.devices.includes(state.device)).map(faultEntry).join("");
  } else {
    const entries = id ? state.meta.fidelity.filter((e) => e.topics.includes(id)) : state.meta.fidelity;
    body.innerHTML =
      `<h2>${id ? "About this view" : "How the model works"}</h2>` +
      entries.map(fidelityEntry).join("") +
      (id ? `<button class="link" id="help-all">Show all model notes</button>` : "");
    $("#help-all")?.addEventListener("click", () => openHelp("topic", null));
  }
  drawer.hidden = false;
  drawer.setAttribute("aria-hidden", "false");
  const target = kind === "fault" ? $(`#fault-${id}`, body) : null;
  if (target) target.scrollIntoView({ block: "start" });
  else body.scrollTop = 0;
  $("#help-close").focus();
}

function closeHelp() {
  $("#help").hidden = true;
}

// ------------------------------------------------------------------ setup

function rebuildForUnits() {
  buildConditions();
  renderEvents();
  render();
}

async function init() {
  state.meta = await api("/api/meta");
  $("#refrigerant").textContent = state.meta.refrigerant.replace("R410A", "R-410A");
  applyLayout();
  resetConditions();
  buildConditions();
  buildFaults();
  renderEvents();

  $$("[data-group=device] button").forEach((b) =>
    b.addEventListener("click", () => {
      if (b.dataset.value === state.device) return;
      state.device = b.dataset.value;
      setSegmented("device", state.device);
      for (const id of Object.keys(state.faults)) {
        const fault = state.meta.faults.find((f) => f.id === id);
        if (!fault.devices.includes(state.device)) delete state.faults[id];
      }
      state.events = state.events.filter((e) => !e.target.startsWith("fault:") || state.meta.faults.find((f) => `fault:${f.id}` === e.target).devices.includes(state.device));
      state.timeline = null;
      $("#timeline-body").hidden = true;
      $("#strips").innerHTML = "";
      backToLive();
      buildFaults();
      renderEvents();
      scheduleSolve();
    }),
  );
  $$("[data-group=units] button").forEach((b) =>
    b.addEventListener("click", () => {
      state.units = b.dataset.value;
      setSegmented("units", state.units);
      $("#strips").innerHTML = "";
      rebuildForUnits();
    }),
  );
  $$("[data-group=mode] button").forEach((b) =>
    b.addEventListener("click", () => {
      state.mode = b.dataset.value;
      setSegmented("mode", state.mode);
    }),
  );
  $("#reset-conditions").addEventListener("click", () => {
    resetConditions();
    buildConditions();
    scheduleSolve();
  });
  $("#clear-faults").addEventListener("click", () => {
    state.faults = {};
    buildFaults();
    scheduleSolve();
  });
  $("#presets").innerHTML = `<option value="">Presets…</option>` + Object.entries(PRESETS).map(([k, p]) => `<option value="${k}">${p.label}</option>`).join("");
  $("#presets").addEventListener("change", (e) => {
    const preset = PRESETS[e.target.value];
    e.target.value = "";
    if (!preset) return;
    state.events = preset.events.filter((ev) => !ev.target.startsWith("fault:") || state.meta.faults.find((f) => `fault:${f.id}` === ev.target).devices.includes(state.device)).map((ev) => ({ ...ev }));
    renderEvents();
  });
  $("#add-event").addEventListener("click", () => {
    state.events.push({ target: "fault:undercharge", value: 1, start: 5, duration: 30 });
    renderEvents();
  });
  $("#run-timeline").addEventListener("click", runTimeline);
  $("#tp-play").addEventListener("click", play);
  $("#tp-pause").addEventListener("click", pause);
  $("#tp-stop").addEventListener("click", stop);
  $("#tp-loop").addEventListener("click", toggleLoop);
  $("#scrub").addEventListener("input", (e) => {
    haltTimer();
    setFrame(Number(e.target.value));
  });
  $("#back-to-live").addEventListener("click", backToLive);
  $("#normal-view-toggle").addEventListener("click", toggleNormalView);
  $("#help-open").addEventListener("click", () => openHelp("topic", null));
  $$("[data-help]").forEach((b) => b.addEventListener("click", () => openHelp("topic", b.dataset.help)));
  $("#help-close").addEventListener("click", closeHelp);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeHelp();
  });
  $$("[data-group=layout] button").forEach((b) =>
    b.addEventListener("click", () => {
      state.layout = b.dataset.value;
      writePreference("reef-layout", state.layout);
      applyLayout();
      render();
    }),
  );
  const tabs = $$(".tabs [role=tab]");
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => setTab(tab.dataset.tab));
    tab.addEventListener("keydown", (e) => {
      const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (!step) return;
      const next = tabs[(i + step + tabs.length) % tabs.length];
      setTab(next.dataset.tab);
      next.focus();
    });
  });
  // Redraw pixel-sized charts when their container changes width (resize,
  // zoom, tab or layout switch, scrollbar appearing).
  const widths = new Map();
  let redraw = null;
  const observer = new ResizeObserver((entries) => {
    let changed = false;
    for (const entry of entries) {
      const w = Math.round(entry.contentRect.width);
      if (widths.get(entry.target) !== w) {
        widths.set(entry.target, w);
        changed = true;
      }
    }
    if (!changed) return;
    cancelAnimationFrame(redraw);
    redraw = requestAnimationFrame(() => {
      const view = currentView();
      renderPh(view.result, view.baseline);
      if (state.timeline && visible($("#strips"))) renderStrips();
    });
  });
  observer.observe($("#ph"));
  observer.observe($("#strips"));
  solveNow();
}

init().catch((error) => {
  $("#status").textContent = `Could not start: ${error.message}`;
  $("#status").className = "status error";
});
