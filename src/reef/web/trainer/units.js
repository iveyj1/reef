// Unit systems and formatting. Model values are SI; display converts.

const ATM_PA = 101325;
const PA_PER_PSI = 6894.757;

export const SYSTEMS = {
  ip: { label: "°F · psig" },
  si: { label: "°C · kPa" },
};

const converters = {
  ip: {
    pressure: { to: (pa) => (pa - ATM_PA) / PA_PER_PSI, unit: "psig", digits: 0 },
    temperature: { to: (c) => c * 1.8 + 32, from: (f) => (f - 32) / 1.8, unit: "°F", digits: 0 },
    delta: { to: (k) => k * 1.8, unit: "°F", digits: 1 },
    capacity: { to: (w) => w * 3.412142, unit: "Btu/h", digits: 0, compact: true },
    power: { to: (w) => w, unit: "W", digits: 0 },
    current: { to: (a) => a, unit: "A", digits: 1 },
    mass_flow: { to: (kg) => kg * 2.20462 * 60, unit: "lb/min", digits: 1 },
    mass: { to: (kg) => kg * 2.20462, unit: "lb", digits: 2 },
    ratio: { to: (x) => x, unit: "", digits: 2 },
    fraction: { to: (x) => x * 100, from: (p) => p / 100, unit: "%", digits: 0 },
    quality: { to: (x) => x * 100, unit: "%", digits: 0 },
    water: { to: (kg) => kg * 3600 * 0.264172, unit: "gal/h", digits: 2 },
    share: { to: (x) => x * 100, unit: "%", digits: 1 },
  },
  si: {
    pressure: { to: (pa) => (pa - ATM_PA) / 1000, unit: "kPa(g)", digits: 0 },
    temperature: { to: (c) => c, from: (c) => c, unit: "°C", digits: 1 },
    delta: { to: (k) => k, unit: "K", digits: 1 },
    capacity: { to: (w) => w / 1000, unit: "kW", digits: 2 },
    power: { to: (w) => w, unit: "W", digits: 0 },
    current: { to: (a) => a, unit: "A", digits: 1 },
    mass_flow: { to: (kg) => kg * 1000, unit: "g/s", digits: 1 },
    mass: { to: (kg) => kg, unit: "kg", digits: 2 },
    ratio: { to: (x) => x, unit: "", digits: 2 },
    fraction: { to: (x) => x * 100, from: (p) => p / 100, unit: "%", digits: 0 },
    quality: { to: (x) => x * 100, unit: "%", digits: 0 },
    water: { to: (kg) => kg * 3600, unit: "L/h", digits: 2 },
    share: { to: (x) => x * 100, unit: "%", digits: 1 },
  },
};

export function conv(system, kind) {
  return converters[system][kind];
}

export function value(system, kind, si) {
  if (si === null || si === undefined || Number.isNaN(si)) return null;
  return conv(system, kind).to(si);
}

export function number(x, digits) {
  if (x === null || x === undefined || !Number.isFinite(x)) return "—";
  return x.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function fmt(system, kind, si, { unit = true, digits } = {}) {
  const c = conv(system, kind);
  const v = value(system, kind, si);
  if (v === null) return "—";
  let text;
  text = compact(c, v, digits ?? c.digits);
  return unit && c.unit ? `${text} ${c.unit}` : text;
}

// Large capacities read better as "34.2k"; used for values and changes alike.
export function compact(c, v, digits) {
  if (c.compact && Math.abs(v) >= 1000) return number(v / 1000, 1) + "k";
  return number(v, digits);
}

export function unitOf(system, kind) {
  return conv(system, kind).unit;
}

// Delta between two SI values expressed in display units (pressure and
// temperature differences use their difference scale, not offset).
export function deltaValue(system, kind, a, b) {
  if (a === null || b === null || a === undefined || b === undefined) return null;
  const c = conv(system, kind);
  return c.to(a) - c.to(b);
}
