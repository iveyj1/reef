"""Fast refrigerant property access for the educational trainer model.

Uses CoolProp's low-level ``AbstractState``. R-410A is a pseudo-pure fluid in
CoolProp: ``P,Q`` updates with 0 < Q < 1 are not supported, so two-phase states
are always obtained from ``P,H``. Saturation results are memoized per pressure.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Saturation:
    pressure_pa: float
    bubble_temperature_k: float
    dew_temperature_k: float
    liquid_enthalpy: float
    vapor_enthalpy: float
    liquid_density: float
    vapor_density: float
    liquid_cp: float
    vapor_cp: float
    liquid_entropy: float
    vapor_entropy: float

    @property
    def latent_heat(self) -> float:
        return self.vapor_enthalpy - self.liquid_enthalpy

    @property
    def mean_temperature_k(self) -> float:
        return 0.5 * (self.bubble_temperature_k + self.dew_temperature_k)


@dataclass(frozen=True)
class State:
    pressure_pa: float
    enthalpy: float
    temperature_k: float
    density: float
    entropy: float
    quality: float | None  # None outside the two-phase dome

    @property
    def phase(self) -> str:
        if self.quality is None:
            return "unknown"
        if self.quality <= 0.0:
            return "liquid"
        if self.quality >= 1.0:
            return "vapor"
        return "two_phase"


class Fluid:
    """Thread-unsafe property wrapper; callers serialize access."""

    def __init__(self, name: str = "R410A") -> None:
        import CoolProp  # type: ignore
        from CoolProp.CoolProp import AbstractState  # type: ignore

        self.name = name
        self._cp = CoolProp
        self._state = AbstractState("HEOS", name)
        self._sat_cache: dict[float, Saturation] = {}
        self._psat_cache: dict[float, float] = {}
        self.critical_temperature_k = float(self._state.T_critical())
        self.critical_pressure_pa = float(self._state.p_critical())

    def saturation_pressure(self, temperature_k: float) -> float:
        """Dew-point pressure at the given temperature."""
        cached = self._psat_cache.get(temperature_k)
        if cached is None:
            self._state.update(self._cp.QT_INPUTS, 1.0, temperature_k)
            cached = float(self._state.p())
            self._psat_cache[temperature_k] = cached
        return cached

    def saturation(self, pressure_pa: float) -> Saturation:
        cached = self._sat_cache.get(pressure_pa)
        if cached is not None:
            return cached
        s = self._state
        s.update(self._cp.PQ_INPUTS, pressure_pa, 0.0)
        bubble = (s.T(), s.hmass(), s.rhomass(), s.cpmass(), s.smass())
        s.update(self._cp.PQ_INPUTS, pressure_pa, 1.0)
        dew = (s.T(), s.hmass(), s.rhomass(), s.cpmass(), s.smass())
        result = Saturation(
            pressure_pa=pressure_pa,
            bubble_temperature_k=bubble[0],
            dew_temperature_k=dew[0],
            liquid_enthalpy=bubble[1],
            vapor_enthalpy=dew[1],
            liquid_density=bubble[2],
            vapor_density=dew[2],
            liquid_cp=bubble[3],
            vapor_cp=dew[3],
            liquid_entropy=bubble[4],
            vapor_entropy=dew[4],
        )
        self._sat_cache[pressure_pa] = result
        return result

    def ph(self, pressure_pa: float, enthalpy: float) -> State:
        sat = self.saturation(pressure_pa)
        if sat.liquid_enthalpy < enthalpy < sat.vapor_enthalpy:
            quality = (enthalpy - sat.liquid_enthalpy) / sat.latent_heat
            # Linear temperature across the (tiny) pseudo-pure glide and
            # homogeneous mixture density/entropy; avoids pseudo-pure flash calls.
            temperature = sat.bubble_temperature_k + quality * (sat.dew_temperature_k - sat.bubble_temperature_k)
            volume = quality / sat.vapor_density + (1.0 - quality) / sat.liquid_density
            entropy = sat.liquid_entropy + quality * (sat.vapor_entropy - sat.liquid_entropy)
            return State(pressure_pa, enthalpy, temperature, 1.0 / volume, entropy, quality)
        self._state.update(self._cp.HmassP_INPUTS, enthalpy, pressure_pa)
        quality = 0.0 if enthalpy <= sat.liquid_enthalpy else 1.0
        return State(
            pressure_pa,
            enthalpy,
            float(self._state.T()),
            float(self._state.rhomass()),
            float(self._state.smass()),
            quality,
        )

    def pt(self, pressure_pa: float, temperature_k: float) -> State:
        self._state.update(self._cp.PT_INPUTS, pressure_pa, temperature_k)
        return self.ph(pressure_pa, float(self._state.hmass()))

    def isentropic_enthalpy(self, pressure_pa: float, entropy: float) -> float:
        self._state.update(self._cp.PSmass_INPUTS, pressure_pa, entropy)
        value = float(self._state.hmass())
        if not isfinite(value):
            raise ValueError("non-finite isentropic enthalpy")
        return value

    def clear_cache(self) -> None:
        self._sat_cache.clear()
        self._psat_cache.clear()
