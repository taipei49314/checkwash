"""Read binary64 bounds exactly, including Testify's rounded absolute difference."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from fractions import Fraction


# Every finite binary64 is an integer multiple of the least subnormal, 2**-1074.
_ONE = 1 << 1074
DECIMAL_FLOAT = r"(?:(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?|[0-9]+[eE][+-]?[0-9]+)"
_SIGNED_DECIMAL_FLOAT = re.compile(r"[+-]?" + DECIMAL_FLOAT)


def _spacing(units: int) -> int:
    """Spacing above the magnitude, in least-subnormal units (53 significant bits)."""
    return 1 << max(0, abs(units).bit_length() - 53)


def _floor_value(units: int) -> int:
    """Largest representable value at or below this point, including negative points."""
    step = _spacing(units)
    return units // step * step


def _rounded_units(value: Decimal) -> int:
    # Go converts the literal to binary64 by rounding to nearest, ties to even.
    scaled = Fraction(value) * _ONE if value else Fraction(0)
    step = _spacing(int(scaled))
    return round(scaled / step) * step


def lower_bound(source: str) -> int | None:
    """A finite signed decimal float literal passed through an interface as float64."""
    if len(source) > 64 or not _SIGNED_DECIMAL_FLOAT.fullmatch(source):
        return None
    try:
        value = Decimal(source)
    except InvalidOperation:
        return None
    if not value or value.adjusted() < -324:
        return 0
    if value.adjusted() > 308:
        return None
    units = _rounded_units(value)
    # The first unrepresentable power of two is 2**1024 in actual units.
    return units if abs(units).bit_length() <= 2098 else None


def accepted_interval(center: int, tolerances: list[Decimal]) -> tuple[int, int] | None:
    """Inclusive endpoints in least-subnormal units, accounting for both roundings.

    The caller admits a small integer center and a nonnegative decimal literal up
    to 2**24. Bound the negative exponent too, before constructing its exact ratio.
    """
    if any(value and value.adjusted() < -400 for value in tolerances):
        return None
    # At a common center the tightest tolerance enforces the intersection.
    tolerance = min(tolerances)
    radius = _rounded_units(tolerance)

    # Testify compares the rounded subtraction. Halfway from radius to its
    # successor still rounds to radius iff its least significant bit is even.
    step = _spacing(radius)
    odd = (radius // step) % 2
    distance = (2 * radius + step - odd) // 2
    center_units = center * _ONE
    return -_floor_value(distance - center_units), _floor_value(center_units + distance)
