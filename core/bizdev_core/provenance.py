"""Where a number came from: did the founder actually say it?

A role turns the founder's words into structured numbers. This module reads
the numbers out of those words, so a gate can tell a quoted number from one
that was computed, estimated or invented, and ask the founder about the rest.
It flags; it never decides that a number is wrong.
"""

import re
from decimal import Decimal

_NUMBER = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?"
    r"(?:\s?(%|[kK]\b|M\b)|\s(thousand|million|אלף|מיליון)(?!\w))?")
_SCALE = {"k": 1000, "K": 1000, "M": 1000000, "thousand": 1000, "million": 1000000,
          "אלף": 1000, "מיליון": 1000000}


def numbers_in(text):
    """Every number a text states, as a set of Decimals.

    "4,800" gives 4800. "60%" gives 60 and 0.6. "3k", "3 thousand" and
    "3 אלף" give 3 and 3000, since the reader may have meant either.
    """
    found = set()
    for match in _NUMBER.finditer(str(text or "")):
        whole, fraction, attached, spoken = match.groups()
        base = Decimal(whole.replace(",", "") + (fraction or ""))
        found.add(base)
        if attached == "%":
            found.add(base / 100)
        elif attached or spoken:
            found.add(base * _SCALE[attached or spoken])
    return found


def quoted(number, texts):
    """True when the number appears in one of the texts as the founder wrote it."""
    for text in texts:
        if any(number == stated for stated in numbers_in(text)):
            return True
    return False
