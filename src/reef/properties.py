from __future__ import annotations

from dataclasses import dataclass
from math import exp, log


@dataclass(frozen=True)
class RefrigerantState:
    pressure_pa: float
    temperature_k: float
    enthalpy_j_per_kg: float
    entropy_j_per_kg_k: float
    density_kg_per_m3: float
    quality: float | None
    phase: str


class RefrigerantBackend:
    name = "abstract"

    def maximum_saturation_temperature(self) -> float:
        raise NotImplementedError

    def saturation_pressure(self, temperature_k: float) -> float:
        raise NotImplementedError

    def saturation_temperature(self, pressure_pa: float) -> float:
        raise NotImplementedError

    def state_pt(self, pressure_pa: float, temperature_k: float) -> RefrigerantState:
        raise NotImplementedError

    def state_pq(self, pressure_pa: float, quality: float) -> RefrigerantState:
        raise NotImplementedError

    def state_ph(self, pressure_pa: float, enthalpy_j_per_kg: float) -> RefrigerantState:
        raise NotImplementedError

    def enthalpy_ps(self, pressure_pa: float, entropy_j_per_kg_k: float) -> float:
        raise NotImplementedError


class CachedRefrigerantBackend(RefrigerantBackend):
    """Per-solve memoization for deterministic refrigerant property queries."""

    def __init__(self, backend: RefrigerantBackend) -> None:
        self.backend = backend
        self.name = backend.name
        self._cache: dict[tuple[object, ...], object] = {}

    def maximum_saturation_temperature(self) -> float:
        return self._cached(("maximum_saturation_temperature",), self.backend.maximum_saturation_temperature)

    def saturation_pressure(self, temperature_k: float) -> float:
        return self._cached(("saturation_pressure", temperature_k), self.backend.saturation_pressure, temperature_k)

    def saturation_temperature(self, pressure_pa: float) -> float:
        return self._cached(("saturation_temperature", pressure_pa), self.backend.saturation_temperature, pressure_pa)

    def state_pt(self, pressure_pa: float, temperature_k: float) -> RefrigerantState:
        return self._cached(("state_pt", pressure_pa, temperature_k), self.backend.state_pt, pressure_pa, temperature_k)

    def state_pq(self, pressure_pa: float, quality: float) -> RefrigerantState:
        return self._cached(("state_pq", pressure_pa, quality), self.backend.state_pq, pressure_pa, quality)

    def state_ph(self, pressure_pa: float, enthalpy_j_per_kg: float) -> RefrigerantState:
        return self._cached(("state_ph", pressure_pa, enthalpy_j_per_kg), self.backend.state_ph, pressure_pa, enthalpy_j_per_kg)

    def enthalpy_ps(self, pressure_pa: float, entropy_j_per_kg_k: float) -> float:
        return self._cached(("enthalpy_ps", pressure_pa, entropy_j_per_kg_k), self.backend.enthalpy_ps, pressure_pa, entropy_j_per_kg_k)

    def _cached(self, key: tuple[object, ...], function, *args):
        if key not in self._cache:
            self._cache[key] = function(*args)
        return self._cache[key]  # type: ignore[return-value]


def per_solve_cached_backend(backend: RefrigerantBackend) -> CachedRefrigerantBackend:
    base = backend.backend if isinstance(backend, CachedRefrigerantBackend) else backend
    return CachedRefrigerantBackend(base)


class IdealR290Backend(RefrigerantBackend):
    """Deterministic R290-like backend for tests and development.

    This is not a substitute for CoolProp validation. It preserves basic phase
    behavior and cycle ordering without requiring compiled external packages.
    """

    name = "ideal_r290"
    t_ref_k = 231.05
    p_ref_pa = 101_325.0
    gas_constant = 188.6
    latent_j_per_kg = 360_000.0
    cp_liquid = 2400.0
    cp_vapor = 1700.0
    rho_liquid_ref = 510.0
    liquid_expansion_per_k = 0.0015
    k_vapor = 1.13
    critical_temperature_k = 369.89

    def maximum_saturation_temperature(self) -> float:
        return self.critical_temperature_k - 0.01

    def saturation_pressure(self, temperature_k: float) -> float:
        return self.p_ref_pa * exp(-self.latent_j_per_kg / self.gas_constant * (1.0 / temperature_k - 1.0 / self.t_ref_k))

    def saturation_temperature(self, pressure_pa: float) -> float:
        denominator = 1.0 / self.t_ref_k - self.gas_constant / self.latent_j_per_kg * log(pressure_pa / self.p_ref_pa)
        return 1.0 / denominator

    def state_pt(self, pressure_pa: float, temperature_k: float) -> RefrigerantState:
        tsat = self.saturation_temperature(pressure_pa)
        if temperature_k >= tsat:
            h_g = self._h_liquid(tsat) + self.latent_j_per_kg
            h = h_g + self.cp_vapor * (temperature_k - tsat)
            rho = pressure_pa / (self.gas_constant * temperature_k)
            s = self.cp_vapor * log(temperature_k / 273.15) - self.gas_constant * log(pressure_pa / 101_325.0)
            return RefrigerantState(pressure_pa, temperature_k, h, s, rho, None, "vapor")
        h = self._h_liquid(temperature_k)
        rho = self._rho_liquid(temperature_k)
        s = self.cp_liquid * log(temperature_k / 273.15)
        return RefrigerantState(pressure_pa, temperature_k, h, s, rho, None, "liquid")

    def state_pq(self, pressure_pa: float, quality: float) -> RefrigerantState:
        if not 0 <= quality <= 1:
            raise ValueError("quality must be in [0, 1]")
        tsat = self.saturation_temperature(pressure_pa)
        hf = self._h_liquid(tsat)
        hg = hf + self.latent_j_per_kg
        rho_l = self._rho_liquid(tsat)
        rho_v = pressure_pa / (self.gas_constant * tsat)
        specific_volume = quality / rho_v + (1.0 - quality) / rho_l
        s_f = self.cp_liquid * log(tsat / 273.15)
        s_g = self.cp_vapor * log(tsat / 273.15) - self.gas_constant * log(pressure_pa / 101_325.0)
        phase = "liquid" if quality == 0 else "vapor" if quality == 1 else "two_phase"
        return RefrigerantState(pressure_pa, tsat, hf + quality * (hg - hf), s_f + quality * (s_g - s_f), 1.0 / specific_volume, quality, phase)

    def state_ph(self, pressure_pa: float, enthalpy_j_per_kg: float) -> RefrigerantState:
        tsat = self.saturation_temperature(pressure_pa)
        hf = self._h_liquid(tsat)
        hg = hf + self.latent_j_per_kg
        if hf <= enthalpy_j_per_kg <= hg:
            return self.state_pq(pressure_pa, (enthalpy_j_per_kg - hf) / (hg - hf))
        if enthalpy_j_per_kg > hg:
            return self.state_pt(pressure_pa, tsat + (enthalpy_j_per_kg - hg) / self.cp_vapor)
        return self.state_pt(pressure_pa, enthalpy_j_per_kg / self.cp_liquid + 273.15)

    def enthalpy_ps(self, pressure_pa: float, entropy_j_per_kg_k: float) -> float:
        temperature_k = 273.15 * exp((entropy_j_per_kg_k + self.gas_constant * log(pressure_pa / 101_325.0)) / self.cp_vapor)
        # The fallback model is only intended to preserve cycle topology. During
        # compression, keep the isentropic endpoint in the vapor region even when
        # the crude entropy relation would otherwise cross the saturation dome.
        temperature_k = max(temperature_k, self.saturation_temperature(pressure_pa) + 1.0)
        return self.state_pt(pressure_pa, temperature_k).enthalpy_j_per_kg

    def _h_liquid(self, temperature_k: float) -> float:
        return self.cp_liquid * (temperature_k - 273.15)

    def _rho_liquid(self, temperature_k: float) -> float:
        return max(250.0, self.rho_liquid_ref * (1.0 - self.liquid_expansion_per_k * (temperature_k - 273.15)))


class CoolPropBackend(RefrigerantBackend):
    name = "coolprop"

    def __init__(self, refrigerant: str = "R290") -> None:
        try:
            from CoolProp.CoolProp import PhaseSI, PropsSI  # type: ignore
        except Exception as exc:  # pragma: no cover - depends on optional external package
            raise RuntimeError("CoolProp backend requires an importable CoolProp.CoolProp module") from exc
        self._props = PropsSI
        self._phase = PhaseSI
        self.refrigerant = refrigerant

    def maximum_saturation_temperature(self) -> float:
        return float(self._props("Tcrit", self.refrigerant)) - 0.01

    def saturation_pressure(self, temperature_k: float) -> float:
        return float(self._props("P", "T", temperature_k, "Q", 0, self.refrigerant))

    def saturation_temperature(self, pressure_pa: float) -> float:
        return float(self._props("T", "P", pressure_pa, "Q", 0, self.refrigerant))

    def state_pt(self, pressure_pa: float, temperature_k: float) -> RefrigerantState:
        return self._state("P", pressure_pa, "T", temperature_k)

    def state_pq(self, pressure_pa: float, quality: float) -> RefrigerantState:
        return self._state("P", pressure_pa, "Q", quality)

    def state_ph(self, pressure_pa: float, enthalpy_j_per_kg: float) -> RefrigerantState:
        return self._state("P", pressure_pa, "H", enthalpy_j_per_kg)

    def enthalpy_ps(self, pressure_pa: float, entropy_j_per_kg_k: float) -> float:
        return float(self._props("H", "P", pressure_pa, "S", entropy_j_per_kg_k, self.refrigerant))

    def _state(self, key1: str, val1: float, key2: str, val2: float) -> RefrigerantState:
        p = float(self._props("P", key1, val1, key2, val2, self.refrigerant))
        t = float(self._props("T", key1, val1, key2, val2, self.refrigerant))
        h = float(self._props("H", key1, val1, key2, val2, self.refrigerant))
        s = float(self._props("S", key1, val1, key2, val2, self.refrigerant))
        d = float(self._props("D", key1, val1, key2, val2, self.refrigerant))
        try:
            q_value = float(self._props("Q", key1, val1, key2, val2, self.refrigerant))
            quality = q_value if 0.0 <= q_value <= 1.0 else None
        except Exception:
            quality = None
        raw_phase = str(self._phase(key1, val1, key2, val2, self.refrigerant)).lower()
        if quality is not None and 0.0 < quality < 1.0:
            phase = "two_phase"
        elif "gas" in raw_phase:
            phase = "vapor"
        elif "liquid" in raw_phase:
            phase = "liquid"
        else:
            phase = raw_phase
        return RefrigerantState(p, t, h, s, d, quality, phase)
