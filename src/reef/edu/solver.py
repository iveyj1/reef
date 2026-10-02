"""Charge-coupled steady-state solve for the educational split system.

Unknowns and closing equations (nested, each bracketed):

* outer  - condensing temperature: modeled refrigerant inventory = charge
* middle - evaporating temperature: compressor flow = metering-device flow
* inner  - suction enthalpy: evaporator outlet = compressor inlet

Subcooling and superheat are outputs. Calibration fixes the metering size and
nominal charge so the design point reproduces the design superheat/subcooling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..air import CP_DRY_AIR, CP_WATER_VAPOR, cool_air_adp_bypass, heat_air_sensibly
from .components import (
    AirStream,
    CoilResult,
    CompressorResult,
    air_stream,
    compressor,
    condenser,
    dewpoint_from_rh,
    evaporator,
    orifice_flow,
    txv_opening,
    wet_bulb_c,
)
from .inventory import two_phase_mean_densities
from .props import Fluid, State
from .roots import BracketError, brent
from .system import Calibration, OperatingInputs, SystemDesign, design_inputs

AIRFLOW_UA_EXPONENT = 0.6
MIN_EVAPORATING_C = -35.0
CRITICAL_MARGIN_K = 2.0


class SolveFailure(ValueError):
    """The requested condition has no operating point inside model range."""

    def __init__(self, message: str, kind: str = "other") -> None:
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class Context:
    fluid: Fluid
    design: SystemDesign
    calibration: Calibration | None
    inputs: OperatingInputs
    evaporator_air: AirStream
    condenser_air: AirStream
    evaporator_ua: float
    condenser_ua: float

    @property
    def metering_device(self) -> str:
        return self.design.metering_device


def build_context(fluid: Fluid, design: SystemDesign, calibration: Calibration | None, inputs: OperatingInputs) -> Context:
    design.validate()
    inputs.validate()
    dewpoint = dewpoint_from_rh(inputs.indoor_c, inputs.indoor_rh)
    blanket = 1.0 / (1.0 + inputs.noncondensable_kpa / 400.0)
    return Context(
        fluid=fluid,
        design=design,
        calibration=calibration,
        inputs=inputs,
        evaporator_air=air_stream(inputs.indoor_c, dewpoint, design.indoor_airflow_m3_per_s * inputs.indoor_airflow_fraction),
        condenser_air=air_stream(inputs.outdoor_c, None, design.outdoor_airflow_m3_per_s * inputs.outdoor_airflow_fraction),
        evaporator_ua=design.evaporator_ua_w_per_k
        * inputs.evaporator_ua_fraction
        * inputs.indoor_airflow_fraction**AIRFLOW_UA_EXPONENT,
        condenser_ua=design.condenser_ua_w_per_k
        * inputs.condenser_ua_fraction
        * inputs.outdoor_airflow_fraction**AIRFLOW_UA_EXPONENT
        * blanket,
    )


@dataclass
class LoopPoint:
    evaporating_c: float
    condensing_c: float
    suction: State
    comp: CompressorResult
    cond: CoilResult
    condenser_outlet: State
    metering_inlet: State
    evap: CoilResult
    evaporator_outlet_enthalpy: float
    superheat_k: float
    sensed_superheat_k: float
    metering_opening: float
    metering_flow_kg_s: float
    extras: dict[str, Any] = field(default_factory=dict)


def _loop(ctx: Context, evaporating_c: float, condensing_c: float, suction_enthalpy: float) -> LoopPoint:
    fluid, design, inputs = ctx.fluid, ctx.design, ctx.inputs
    p_e = fluid.saturation_pressure(evaporating_c + 273.15)
    p_c = fluid.saturation_pressure(condensing_c + 273.15)
    suction = fluid.ph(p_e, suction_enthalpy)
    comp = compressor(
        fluid,
        suction,
        p_c + inputs.noncondensable_kpa * 1000.0,
        displacement_m3_per_s=design.displacement_m3_per_s,
        clearance_fraction=design.clearance_fraction,
        polytropic_exponent=design.polytropic_exponent,
        leak_factor=design.volumetric_leak_factor * inputs.compressor_volumetric_multiplier,
        isentropic_efficiency=design.isentropic_efficiency,
        motor_efficiency=design.motor_efficiency,
        voltage_v=design.supply_voltage_v,
        power_factor=design.power_factor,
    )
    m = comp.mass_flow_kg_s
    cond = condenser(
        fluid,
        p_c,
        m,
        fluid.ph(p_c, comp.discharge.enthalpy),
        ctx.condenser_air,
        ctx.condenser_ua,
        design.vapor_zone_conductance_factor,
        design.liquid_zone_conductance_factor,
    )
    condenser_outlet = fluid.ph(p_c, cond.outlet_enthalpy)
    restriction_pa = 0.0
    if inputs.liquid_line_restriction_kpa > 0 and ctx.calibration is not None:
        restriction_pa = inputs.liquid_line_restriction_kpa * 1000.0 * (m / ctx.calibration.design_mass_flow_kg_s) ** 2
        restriction_pa = min(restriction_pa, 0.9 * (p_c - p_e))
    metering_inlet = fluid.ph(p_c - restriction_pa, cond.outlet_enthalpy) if restriction_pa > 0 else condenser_outlet
    evap = evaporator(
        fluid,
        p_e,
        m,
        cond.outlet_enthalpy,
        ctx.evaporator_air,
        ctx.evaporator_ua,
        design.vapor_zone_conductance_factor,
    )
    sat_e = fluid.saturation(p_e)
    outlet_temperature = fluid.ph(p_e, evap.outlet_enthalpy).temperature_k if evap.outlet_enthalpy > sat_e.vapor_enthalpy else sat_e.dew_temperature_k
    superheat = outlet_temperature - sat_e.dew_temperature_k
    sensed = superheat + inputs.txv_bulb_offset_k
    if ctx.metering_device == "txv":
        opening = txv_opening(
            sensed, design.design_superheat_k, design.txv_proportional_band_k, design.txv_design_opening, inputs.txv_max_opening
        )
    else:
        opening = 1.0
    area = ctx.calibration.metering_area_m2 if ctx.calibration is not None else 0.0
    flow = orifice_flow(area * opening, metering_inlet, p_e)
    return LoopPoint(
        evaporating_c=evaporating_c,
        condensing_c=condensing_c,
        suction=suction,
        comp=comp,
        cond=cond,
        condenser_outlet=condenser_outlet,
        metering_inlet=metering_inlet,
        evap=evap,
        evaporator_outlet_enthalpy=evap.outlet_enthalpy,
        superheat_k=superheat,
        sensed_superheat_k=sensed,
        metering_opening=opening,
        metering_flow_kg_s=flow,
        extras={"restriction_pa": restriction_pa},
    )


def _solve_suction(ctx: Context, evaporating_c: float, condensing_c: float) -> LoopPoint:
    fluid = ctx.fluid
    p_e = fluid.saturation_pressure(evaporating_c + 273.15)
    sat = fluid.saturation(p_e)
    low = sat.liquid_enthalpy + 0.05 * sat.latent_heat
    high = fluid.pt(p_e, ctx.evaporator_air.inlet.dry_bulb_c + 273.15).enthalpy
    cache: dict[float, LoopPoint] = {}

    def residual(h: float) -> float:
        point = _loop(ctx, evaporating_c, condensing_c, h)
        cache[h] = point
        return point.evaporator_outlet_enthalpy - h

    try:
        root = brent(residual, low, high, xtol=1.0, label="suction state")
    except BracketError as exc:
        if exc.low_value < 0:
            # Deeper floodback than the model resolves: pin suction at 5 % quality.
            # Keeps outer residuals continuous; the solution is flagged downstream.
            return cache[low]
        raise SolveFailure("evaporator outlet state could not be solved") from exc
    return cache[root] if root in cache else _loop(ctx, evaporating_c, condensing_c, root)


def _solve_evaporating(ctx: Context, condensing_c: float, guess: float | None = None) -> LoopPoint:
    high = min(ctx.inputs.indoor_c - 0.5, condensing_c - 3.0)
    low = MIN_EVAPORATING_C
    if high <= low:
        raise SolveFailure("indoor air too cold for the evaporator to operate")
    cache: dict[float, LoopPoint] = {}

    def residual(t_e: float) -> float:
        point = _solve_suction(ctx, t_e, condensing_c)
        cache[t_e] = point
        return point.comp.mass_flow_kg_s - point.metering_flow_kg_s

    a, b, fa, fb = _bracket_near(residual, guess, low, high, 2.0)
    try:
        root = brent(residual, a, b, fa=fa, fb=fb, xtol=0.002, label="evaporating temperature")
    except BracketError as exc:
        if exc.low_value > 0:
            raise SolveFailure(
                "suction pressure falls below model range: metering device starving the evaporator", "starved"
            ) from exc
        raise SolveFailure("evaporator flooded at every suction pressure in range", "flooded") from exc
    return cache[root] if root in cache else _solve_suction(ctx, root, condensing_c)


def _bracket_near(residual, guess: float | None, low: float, high: float, step: float):
    """Try a narrow bracket around ``guess`` before falling back to full bounds."""
    if guess is not None and low < guess < high:
        a, b = max(low, guess - step), min(high, guess + step)
        fa, fb = residual(a), residual(b)
        if fa * fb <= 0:
            return a, b, fa, fb
        # widen toward the side where the sign change must be
        if (fa > 0) == (fb > 0):
            increasing_side = fa < 0  # both negative -> root above
            if increasing_side:
                return b, high, fb, residual(high)
            return low, a, residual(low), fa
    return low, high, residual(low), residual(high)


HIGH_SIDE_REGIONS = ("condenser_vapor", "condenser_two_phase", "condenser_liquid", "liquid_line", "compressor_and_discharge")
LOW_SIDE_REGIONS = ("evaporator_two_phase", "evaporator_vapor", "suction_line")


@dataclass(frozen=True)
class Inventory:
    phases_kg: dict[str, tuple[float, float]]  # region -> (liquid, vapor)

    @property
    def regions_kg(self) -> dict[str, float]:
        return {region: liquid + vapor for region, (liquid, vapor) in self.phases_kg.items()}

    @property
    def total_kg(self) -> float:
        return sum(liquid + vapor for liquid, vapor in self.phases_kg.values())

    def side_split(self) -> dict[str, dict[str, float]]:
        """Liquid and vapor mass on each pressure side (compressor shell is high side)."""
        split = {}
        for side, regions in (("high_side", HIGH_SIDE_REGIONS), ("low_side", LOW_SIDE_REGIONS)):
            split[side] = {
                "liquid": sum(self.phases_kg[r][0] for r in regions),
                "vapor": sum(self.phases_kg[r][1] for r in regions),
            }
        return split


def inventory(ctx: Context, point: LoopPoint) -> Inventory:
    fluid, design = ctx.fluid, ctx.design
    p_c = point.condenser_outlet.pressure_pa
    p_e = point.suction.pressure_pa
    sat_c, sat_e = fluid.saturation(p_c), fluid.saturation(p_e)
    discharge = fluid.ph(p_c, point.comp.discharge.enthalpy)
    vc, ve = design.condenser_volume_m3, design.evaporator_volume_m3
    cz, ez = point.cond.zones, point.evap.zones
    cx = point.cond.zone_qualities["two_phase"]
    ex = point.evap.zone_qualities["two_phase"]
    outlet = point.condenser_outlet
    liquid_mean = 0.5 * (sat_c.liquid_density + outlet.density) if outlet.phase == "liquid" else sat_c.liquid_density
    superheat_mean = 0.5 * (sat_e.vapor_density + point.suction.density) if point.suction.phase == "vapor" else sat_e.vapor_density
    cond_l, cond_v = two_phase_mean_densities(sat_c, cx[0], cx[1])
    evap_l, evap_v = two_phase_mean_densities(sat_e, ex[0], ex[1])
    phases = {
        "condenser_vapor": (0.0, cz["vapor"] * vc * 0.5 * (discharge.density + sat_c.vapor_density)),
        "condenser_two_phase": (cz["two_phase"] * vc * cond_l, cz["two_phase"] * vc * cond_v),
        "condenser_liquid": (cz["liquid"] * vc * liquid_mean, 0.0),
        "liquid_line": _line_phases(fluid, point.metering_inlet, design.liquid_line_volume_m3),
        "evaporator_two_phase": (ez["two_phase"] * ve * evap_l, ez["two_phase"] * ve * evap_v),
        "evaporator_vapor": (0.0, ez["vapor"] * ve * superheat_mean),
        "suction_line": _line_phases(fluid, point.suction, design.suction_line_volume_m3),
        "compressor_and_discharge": (
            0.0,
            (design.discharge_line_volume_m3 + design.compressor_shell_gas_volume_m3) * point.comp.discharge.density,
        ),
    }
    return Inventory(phases)


def _line_phases(fluid: Fluid, state: State, volume_m3: float) -> tuple[float, float]:
    if state.phase == "two_phase" and state.quality is not None:
        liquid, vapor = two_phase_mean_densities(fluid.saturation(state.pressure_pa), state.quality, state.quality)
        return volume_m3 * liquid, volume_m3 * vapor
    if state.phase == "liquid":
        return volume_m3 * state.density, 0.0
    return 0.0, volume_m3 * state.density


# --------------------------------------------------------------------------- calibration


def calibrate(fluid: Fluid, design: SystemDesign) -> Calibration:
    """Size metering and charge so the design point has design SH and SC."""
    ctx = build_context(fluid, design, None, design_inputs(design))
    sh, sc = design.design_superheat_k, design.design_subcooling_k

    def at_evaporating(t_e: float) -> tuple[LoopPoint, float]:
        p_e = fluid.saturation_pressure(t_e + 273.15)
        suction_h = fluid.pt(p_e, fluid.saturation(p_e).dew_temperature_k + sh).enthalpy

        def subcooling_error(t_c: float) -> float:
            point = _loop(ctx, t_e, t_c, suction_h)
            sat_c = fluid.saturation(point.condenser_outlet.pressure_pa)
            outlet = point.condenser_outlet
            achieved = sat_c.bubble_temperature_k - outlet.temperature_k
            if outlet.phase != "liquid":
                achieved = -10.0 * (outlet.quality or 1.0)
            return achieved - sc

        t_c = brent(
            subcooling_error,
            ctx.inputs.outdoor_c + 0.5,
            fluid.critical_temperature_k - 273.15 - CRITICAL_MARGIN_K,
            xtol=0.002,
            label="design condensing temperature",
        )
        point = _loop(ctx, t_e, t_c, suction_h)
        return point, point.superheat_k - sh

    t_e = brent(
        lambda value: at_evaporating(value)[1],
        -10.0,
        ctx.inputs.indoor_c - 8.0,
        xtol=0.002,
        label="design evaporating temperature",
    )
    point, _ = at_evaporating(t_e)
    delta_p = point.metering_inlet.pressure_pa - point.suction.pressure_pa
    unit_flow = orifice_flow(1.0, point.metering_inlet, point.suction.pressure_pa)
    design_opening = design.txv_design_opening if design.metering_device == "txv" else 1.0
    area = point.comp.mass_flow_kg_s / unit_flow / design_opening
    assert delta_p > 0
    charge = inventory(ctx, point).total_kg
    return Calibration(
        nominal_charge_kg=charge,
        metering_area_m2=area,
        design_mass_flow_kg_s=point.comp.mass_flow_kg_s,
        design_evaporating_c=t_e,
        design_condensing_c=point.condensing_c,
    )


# --------------------------------------------------------------------------- charge-coupled solve


@dataclass(frozen=True)
class SolveGuess:
    condensing_c: float
    evaporating_c: float


def solve(
    fluid: Fluid,
    design: SystemDesign,
    calibration: Calibration,
    inputs: OperatingInputs,
    guess: SolveGuess | None = None,
) -> dict[str, Any]:
    ctx = build_context(fluid, design, calibration, inputs)
    charge = calibration.nominal_charge_kg * inputs.charge_fraction
    evaporating_guess = [guess.evaporating_c if guess else calibration.design_evaporating_c]
    cache: dict[float, tuple[LoopPoint, Inventory]] = {}

    def residual(t_c: float) -> float:
        try:
            point = _solve_evaporating(ctx, t_c, evaporating_guess[0])
        except SolveFailure as exc:
            # Trial condensing temperatures outside the feasible band act as
            # "too little"/"too much" charge so the bracket moves past them.
            if exc.kind == "starved":
                return -charge
            if exc.kind == "flooded":
                return charge
            raise
        evaporating_guess[0] = point.evaporating_c
        inv = inventory(ctx, point)
        cache[t_c] = (point, inv)
        return inv.total_kg - charge

    low = inputs.outdoor_c + 0.3
    high = fluid.critical_temperature_k - 273.15 - CRITICAL_MARGIN_K
    discharge_limit_pa = 0.97 * fluid.critical_pressure_pa - inputs.noncondensable_kpa * 1000.0
    if discharge_limit_pa < fluid.saturation_pressure(high + 273.15):
        high = brent(
            lambda t: fluid.saturation_pressure(t + 273.15) - discharge_limit_pa, low, high, xtol=0.01, label="discharge limit"
        )
    if high <= low + 1.0:
        raise SolveFailure("outdoor temperature too high for the refrigerant (near critical point)", "high_head")
    start = guess.condensing_c if guess else calibration.design_condensing_c
    try:
        a, b, fa, fb = _bracket_near(residual, start, low, high, 3.0)
        root = brent(residual, a, b, fa=fa, fb=fb, xtol=0.003, label="condensing temperature")
    except BracketError as exc:
        if exc.low_value > 0:
            raise SolveFailure("charge too small: system cannot hold condensing pressure above outdoor temperature", "low_charge") from exc
        raise SolveFailure(
            "head pressure exceeds model range (well past a high-pressure switch trip)", "high_head"
        ) from exc
    if root not in cache:
        residual(root)
    if root not in cache:
        _solve_evaporating(ctx, root, evaporating_guess[0])  # raises the underlying failure
    point, inv = cache[root]
    return report(ctx, point, inv, charge)


# --------------------------------------------------------------------------- reporting


HIGH_PRESSURE_SWITCH_PA = 650 * 6894.757 + 101_325.0
LOW_PRESSURE_SWITCH_PA = 50 * 6894.757 + 101_325.0


def _state_dict(fluid: Fluid, state: State) -> dict[str, Any]:
    return {
        "pressure_pa": state.pressure_pa,
        "temperature_c": state.temperature_k - 273.15,
        "enthalpy_j_per_kg": state.enthalpy,
        "entropy_j_per_kg_k": state.entropy,
        "density_kg_per_m3": state.density,
        "quality": state.quality if state.phase == "two_phase" else None,
        "phase": state.phase,
    }


def report(ctx: Context, point: LoopPoint, inv: Inventory, charge_kg: float) -> dict[str, Any]:
    fluid, inputs = ctx.fluid, ctx.inputs
    p_e = point.suction.pressure_pa
    p_c = point.condenser_outlet.pressure_pa
    sat_e, sat_c = fluid.saturation(p_e), fluid.saturation(p_c)
    m = point.comp.mass_flow_kg_s
    capacity = point.evap.heat_w
    evap_air = ctx.evaporator_air
    supply, process = cool_air_adp_bypass(evap_air.inlet, capacity, evap_air.dry_air_mass_flow_kg_s, ctx.evaporator_ua)
    outdoor_out = heat_air_sensibly(ctx.condenser_air.inlet, point.cond.heat_w, ctx.condenser_air.dry_air_mass_flow_kg_s)
    cp_moist = CP_DRY_AIR + evap_air.inlet.humidity_ratio * CP_WATER_VAPOR
    sensible = evap_air.dry_air_mass_flow_kg_s * cp_moist * (evap_air.inlet.dry_bulb_c - supply.dry_bulb_c)
    head_gauge_pa = p_c + inputs.noncondensable_kpa * 1000.0
    liquid_temp_c = point.condenser_outlet.temperature_k - 273.15
    metering_inlet_quality = point.metering_inlet.quality if point.metering_inlet.phase == "two_phase" else 0.0
    if point.metering_inlet.phase == "vapor":
        metering_inlet_quality = 1.0
    evap_outlet_quality = point.evap.zone_qualities["two_phase"][1] if point.evap.zones["vapor"] == 0 else 1.0
    condenser_outlet_quality = point.condenser_outlet.quality if point.condenser_outlet.phase == "two_phase" else (0.0 if point.condenser_outlet.phase == "liquid" else 1.0)
    discharge_c = point.comp.discharge.temperature_k - 273.15
    flags = {
        "floodback": evap_outlet_quality < 0.999,
        "flash_gas_at_metering_device": metering_inlet_quality > 0.0,
        "coil_below_freezing": point.evaporating_c < 0.0,
        "high_pressure_trip": head_gauge_pa > HIGH_PRESSURE_SWITCH_PA,
        "low_pressure_trip": p_e < LOW_PRESSURE_SWITCH_PA,
        "high_discharge_temperature": discharge_c > 107.0,
        "metering_device_wide_open": ctx.metering_device == "txv" and point.metering_opening >= inputs.txv_max_opening - 1e-6,
        "metering_device_closed": ctx.metering_device == "txv" and point.metering_opening <= 1e-6,
    }
    states = {
        "suction": _state_dict(fluid, point.suction),
        "discharge": _state_dict(fluid, point.comp.discharge),
        "condenser_outlet": _state_dict(fluid, point.condenser_outlet),
        "metering_inlet": _state_dict(fluid, point.metering_inlet),
        "evaporator_inlet": _state_dict(fluid, fluid.ph(p_e, point.condenser_outlet.enthalpy)),
    }
    measured_subcooling = sat_c.bubble_temperature_k - point.condenser_outlet.temperature_k
    split = inv.side_split()
    total_mass = inv.total_kg
    apparent_bubble_c = fluid.saturation(head_gauge_pa).bubble_temperature_k - 273.15
    return {
        "model": "charge_coupled_educational",
        "refrigerant": fluid.name,
        "metering_device": ctx.metering_device,
        "inputs": {name: getattr(inputs, name) for name in inputs.__dataclass_fields__},
        "charge": {
            "configured_kg": charge_kg,
            "nominal_kg": ctx.calibration.nominal_charge_kg if ctx.calibration else None,
            "regions_kg": inv.regions_kg,
            "phases_kg": {region: {"liquid": liquid, "vapor": vapor} for region, (liquid, vapor) in inv.phases_kg.items()},
            "sides_kg": split,
            "modeled_total_kg": inv.total_kg,
        },
        "zones": {"condenser": point.cond.zones, "evaporator": point.evap.zones},
        "qualities": {
            "condenser_outlet": condenser_outlet_quality,
            "metering_inlet": metering_inlet_quality,
            "evaporator_inlet": (point.condenser_outlet.enthalpy - sat_e.liquid_enthalpy) / sat_e.latent_heat,
            "evaporator_outlet": evap_outlet_quality,
        },
        "states": states,
        "metering": {
            "opening_fraction": point.metering_opening,
            "flow_kg_s": point.metering_flow_kg_s,
            "sensed_superheat_k": point.sensed_superheat_k,
            "liquid_line_restriction_drop_pa": point.extras["restriction_pa"],
        },
        "readings": {
            "suction_pressure_pa": p_e,
            "head_pressure_pa": head_gauge_pa,
            "evaporating_c": sat_e.dew_temperature_k - 273.15,
            "condensing_c": apparent_bubble_c,
            "suction_line_c": point.suction.temperature_k - 273.15,
            "liquid_line_c": liquid_temp_c,
            "metering_inlet_c": point.metering_inlet.temperature_k - 273.15,
            "discharge_c": discharge_c,
            "superheat_k": point.superheat_k,
            "subcooling_k": max(apparent_bubble_c - liquid_temp_c, 0.0),
            "true_subcooling_k": max(measured_subcooling, 0.0),
            "return_air_c": evap_air.inlet.dry_bulb_c,
            "return_wet_bulb_c": wet_bulb_c(evap_air.inlet),
            "supply_air_c": supply.dry_bulb_c,
            "indoor_delta_t_k": evap_air.inlet.dry_bulb_c - supply.dry_bulb_c,
            "outdoor_air_c": ctx.condenser_air.inlet.dry_bulb_c,
            "condenser_leaving_air_c": outdoor_out.dry_bulb_c,
            "condensing_over_ambient_k": apparent_bubble_c - ctx.condenser_air.inlet.dry_bulb_c,
            "evaporator_td_k": evap_air.inlet.dry_bulb_c - (sat_e.dew_temperature_k - 273.15),
            "compressor_current_a": point.comp.current_a,
            "compressor_power_w": point.comp.electrical_power_w,
            "capacity_w": capacity,
            "sensible_capacity_w": min(sensible, capacity),
            "latent_capacity_w": max(capacity - sensible, 0.0),
            "sensible_heat_ratio": min(sensible, capacity) / capacity if capacity > 0 else None,
            "condensate_kg_s": max(evap_air.dry_air_mass_flow_kg_s * (evap_air.inlet.humidity_ratio - supply.humidity_ratio), 0.0),
            "heat_rejection_w": point.cond.heat_w,
            "mass_flow_kg_s": m,
            "cop": capacity / point.comp.electrical_power_w,
            "eer_compressor": capacity * 3.412142 / point.comp.electrical_power_w,
            "compression_ratio": point.comp.discharge.pressure_pa / p_e,
            "high_side_liquid_share": split["high_side"]["liquid"] / total_mass,
            "high_side_vapor_share": split["high_side"]["vapor"] / total_mass,
            "high_side_share": sum(split["high_side"].values()) / total_mass,
            "low_side_liquid_share": split["low_side"]["liquid"] / total_mass,
            "low_side_vapor_share": split["low_side"]["vapor"] / total_mass,
            "low_side_share": sum(split["low_side"].values()) / total_mass,
        },
        "air": {
            "supply_dewpoint_c": supply.dewpoint_c,
            "coil_surface_state": process["coil_surface_state"],
            "sensible_heat_ratio": process["sensible_heat_ratio"],
        },
        "flags": flags,
        "solver": {"evaporating_c": point.evaporating_c, "condensing_c": point.condensing_c},
    }
