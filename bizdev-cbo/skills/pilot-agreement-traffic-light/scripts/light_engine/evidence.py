"""Evidence: an answer about a text counts only with a quote that is in the text.

The model reads the agreement and answers closed questions. This module is the
gate between what the model says and what the engine records: an answer that
claims the text says something must carry the words, and the words must be
found in the text of the round. It checks that a quote exists. It does not
check that the quote was understood.
"""

import unicodedata

_QUOTES = {0x2018: "'", 0x2019: "'", 0x201A: "'", 0x201B: "'", 0x05F3: "'", 0x2032: "'",
           0x201C: '"', 0x201D: '"', 0x201E: '"', 0x201F: '"', 0x05F4: '"',
           0x2010: "-", 0x2012: "-", 0x05BE: "-"}


def plain(text):
    """A text as it is compared: one spelling of quotes and hyphens, no marks, single spaces, no case."""
    text = unicodedata.normalize("NFKC", str(text)).translate(_QUOTES)
    kept = [char for char in text if unicodedata.category(char) not in ("Mn", "Cf")]
    return " ".join("".join(kept).split()).casefold()


def found(quote, text):
    """True when the quote appears in the text, word for word."""
    needle = plain(quote)
    return bool(needle) and needle in plain(text)


def weigh(entry, text, book):
    """Why one answer is refused, as (code, blanks), or None when it is accepted."""
    checks = {check["id"]: check for check in book.tables["checks"]}
    name = entry.get("check")
    if name not in checks:
        return "unknown_check", {"check": name}
    allowed = book.allowed(checks[name])
    answer = entry.get("answer")
    if answer not in allowed:
        return "bad_answer", {"check": name, "answer": answer, "allowed": ", ".join(allowed)}
    quote = entry.get("quote")
    quote = quote.strip() if isinstance(quote, str) else ""
    if not book.row("answers", answer)["quote"]:
        if quote:
            return "quote_with_silent", {"check": name}
        return None
    if not quote:
        return "quote_missing", {"check": name}
    length = len(plain(quote))
    if length < book.limits["quote_min"]:
        return "quote_short", {"check": name, "limit": book.limits["quote_min"]}
    if length > book.limits["quote_max"]:
        return "quote_long", {"check": name, "limit": book.limits["quote_max"]}
    if not found(quote, text):
        return "quote_not_found", {"check": name}
    return None


def record(entries, row, book):
    """Record the answers that pass into a round. Returns (accepted ids, refusals)."""
    accepted, refused = [], []
    for entry in entries:
        verdict = weigh(entry, row["text"], book)
        if verdict:
            refused.append({"code": verdict[0], "params": verdict[1]})
            continue
        kept = {"answer": entry["answer"]}
        if book.row("answers", entry["answer"])["quote"]:
            kept["quote"] = entry["quote"].strip()
        row["answers"][entry["check"]] = kept
        accepted.append(entry["check"])
    return accepted, refused
