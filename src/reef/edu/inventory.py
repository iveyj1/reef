"""Refrigerant mass in each zone and connecting volume.

Two-phase zones use the Zivi slip void fraction, averaged over a linear
quality profile along the zone (uniform heat flux). Homogeneous density would
understate liquid held in two-phase regions by roughly a factor of two.
"""

from __future__ import annotations

from .props import Saturation

_POINTS = 24


def zivi_void_fraction(quality: float, vapor_density: float, liquid_density: float) -> float:
    if quality <= 0.0:
        return 0.0
    if quality >= 1.0:
        return 1.0
    slip_term = (vapor_density / liquid_density) ** (2.0 / 3.0)
    return 1.0 / (1.0 + (1.0 - quality) / quality * slip_term)


def two_phase_mean_density(sat: Saturation, quality_a: float, quality_b: float) -> float:
    low, high = sorted((min(max(quality_a, 0.0), 1.0), min(max(quality_b, 0.0), 1.0)))
    if high - low < 1e-9:
        alpha = zivi_void_fraction(low, sat.vapor_density, sat.liquid_density)
        return alpha * sat.vapor_density + (1.0 - alpha) * sat.liquid_density
    total = 0.0
    for i in range(_POINTS):  # midpoint rule
        x = low + (i + 0.5) * (high - low) / _POINTS
        alpha = zivi_void_fraction(x, sat.vapor_density, sat.liquid_density)
        total += alpha * sat.vapor_density + (1.0 - alpha) * sat.liquid_density
    return total / _POINTS
