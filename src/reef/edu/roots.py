"""Bracketed scalar root finding (Brent's method)."""

from __future__ import annotations

from typing import Callable


class BracketError(ValueError):
    def __init__(self, message: str, low_value: float, high_value: float) -> None:
        super().__init__(message)
        self.low_value = low_value
        self.high_value = high_value


def brent(
    function: Callable[[float], float],
    a: float,
    b: float,
    *,
    xtol: float,
    fa: float | None = None,
    fb: float | None = None,
    max_iterations: int = 100,
    label: str = "root",
) -> float:
    fa = function(a) if fa is None else fa
    fb = function(b) if fb is None else fb
    if fa == 0.0:
        return a
    if fb == 0.0:
        return b
    if fa * fb > 0:
        raise BracketError(f"{label}: no sign change between {a:.6g} and {b:.6g}", fa, fb)
    c, fc = a, fa
    d = e = b - a
    for _ in range(max_iterations):
        if fb * fc > 0:
            c, fc = a, fa
            d = e = b - a
        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb
        tol = 2e-12 * abs(b) + 0.5 * xtol
        m = 0.5 * (c - b)
        if abs(m) <= tol or fb == 0.0:
            return b
        if abs(e) >= tol and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:
                p, q = 2.0 * m * s, 1.0 - s
            else:
                q, r = fa / fc, fb / fc
                p = s * (2.0 * m * q * (q - r) - (b - a) * (r - 1.0))
                q = (q - 1.0) * (r - 1.0) * (s - 1.0)
            if p > 0:
                q = -q
            else:
                p = -p
            if 2.0 * p < min(3.0 * m * q - abs(tol * q), abs(e * q)):
                e, d = d, p / q
            else:
                d = e = m
        else:
            d = e = m
        a, fa = b, fb
        b += d if abs(d) > tol else (tol if m > 0 else -tol)
        fb = function(b)
    raise ValueError(f"{label}: did not converge")
