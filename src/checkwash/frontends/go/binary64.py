"""Accepted binary64 inputs for Testify's absolute difference at a small integer center."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction


# Every finite binary64 is an integer multiple of the least subnormal, 2**-1074.
_ONE = 1 << 1074


def _spacing(units: int) -> int:
    """Spacing above the magnitude, in least-subnormal units (53 significant bits)."""
    return 1 << max(0, abs(units).bit_length() - 53)


def _floor_value(units: int) -> int:
    """Largest representable value at or below this point, including negative points."""
    step = _spacing(units)
    return units // step * step


def accepted_interval(center: int, tolerances: list[Decimal]) -> tuple[int, int] | None:
    """Inclusive endpoints in least-subnormal units, accounting for both roundings.

    The caller admits a small integer center and a nonnegative decimal literal up
    to 2**24. Bound the negative exponent too, before constructing its exact ratio.
    """
    if any(value and value.adjusted() < -400 for value in tolerances):
        return None
    # At a common center the tightest tolerance enforces the intersection.
    tolerance = min(tolerances)
    scaled = Fraction(tolerance) * _ONE if tolerance else Fraction(0)
    step = _spacing(int(scaled))
    # Go converts the literal to binary64 by rounding to nearest, ties to even.
    radius = round(scaled / step) * step

    # Testify compares the rounded subtraction. Halfway from radius to its
    # successor still rounds to radius iff its least significant bit is even.
    step = _spacing(radius)
    odd = (radius // step) % 2
    distance = (2 * radius + step - odd) // 2
    center_units = center * _ONE
    return -_floor_value(distance - center_units), _floor_value(center_units + distance)
