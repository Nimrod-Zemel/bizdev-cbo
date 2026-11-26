"""Exact money arithmetic: Decimal in, Decimal out. Floats never enter a calculation."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ZERO = Decimal("0")
ONE = Decimal("1")
TWELVE = Decimal("12")
_GROUPED = re.compile(r"^[+-]?\d{1,3}(,\d{3})+(\.\d+)?$")


class NotANumber(ValueError):
    """Raised when a value cannot be read as a finite number."""


def D(value):
    """Read an int, float, Decimal or numeric string as a finite Decimal."""
    if isinstance(value, bool) or value is None:
        raise NotANumber(repr(value))
    if isinstance(value, Decimal):
        number = value
    elif isinstance(value, int):
        number = Decimal(value)
    elif isinstance(value, float):
        number = Decimal(repr(value))
    elif isinstance(value, str):
        text = value.strip()
        if "," in text:
            # 1,200.50 is read as written. 1,5 could mean 1.5 or 15, so it is refused.
            if not _GROUPED.match(text):
                raise NotANumber(repr(value))
            text = text.replace(",", "")
        try:
            number = Decimal(text)
        except InvalidOperation:
            raise NotANumber(repr(value))
    else:
        raise NotANumber(repr(value))
    if not number.is_finite():
        raise NotANumber(repr(value))
    return number


def positive(value):
    """The value as a Decimal when it is a number above zero, otherwise None."""
    try:
        number = D(value)
    except NotANumber:
        return None
    return number if number > ZERO else None


def quantize(value, places=2):
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def out(value, places=2):
    """A JSON-friendly number: int when whole, float otherwise. None stays None."""
    if value is None:
        return None
    rounded = quantize(value, places)
    if rounded == rounded.to_integral_value():
        return int(rounded)
    return float(rounded)


def plain(value):
    """A Decimal as plain digits, without exponent or trailing zeros."""
    text = format(value.normalize(), "f")
    return "0" if text in ("-0", "") else text
