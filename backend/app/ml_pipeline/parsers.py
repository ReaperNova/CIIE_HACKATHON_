"""Deterministic quantity / time / location parsers."""

import re
from datetime import datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

UNITS = ("thalis|portions|plates|meals|servings|packets|boxes|pieces|pcs|"
         "kg|g|grams|litres|liters|l|ml|dozen")
_QTY_RE = re.compile(
    rf"(\d{{1,5}})\s+(?:veg|vegetarian|non[- ]?veg|jain|fresh|hot)?\s*({UNITS})\b",
    re.IGNORECASE)
_QTY_BARE_RE = re.compile(r"\b(\d{1,5})\s+(?=[a-z])", re.IGNORECASE)
_TIME_RE = re.compile(
    r"(?:till|until|by|before|upto|up to)\s*"
    r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", re.IGNORECASE)
_TIME_BARE_RE = re.compile(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\b", re.IGNORECASE)
_LOC_RE = re.compile(
    r"\b(?:at|in|near|outside|behind)\s+"
    r"([A-Za-z][A-Za-z0-9 .'-]{2,60}?)(?=,|\.| till | until | by \d|$)",
    re.IGNORECASE)


def parse_quantity(text: str) -> tuple[int | None, str | None, str | None]:
    m = _QTY_RE.search(text)
    if m:
        qty, unit = int(m.group(1)), m.group(2).lower()
        if unit == "dozen":
            return qty * 12, "pieces", m.group(0)
        return qty, unit, m.group(0)
    m = _QTY_BARE_RE.search(text)
    if m:
        return int(m.group(1)), None, m.group(0)
    return None, None, None


def parse_pickup_time(
    text: str, reference: datetime | None = None
) -> tuple[datetime | None, str | None]:
    ref = reference or datetime.now(IST)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=IST)
    m = _TIME_RE.search(text) or _TIME_BARE_RE.search(text)
    if not m:
        return None, None
    hour = int(m.group(1))
    minute = int(m.group(2) or 0)
    ampm = (m.group(3) or "").lower()
    if ampm == "pm" and hour < 12:
        hour += 12
    elif ampm == "am" and hour == 12:
        hour = 0
    elif not ampm and hour <= 8:
        hour += 12  # donor shorthand "till 4" almost always means 4 pm
    if hour > 23 or minute > 59:
        return None, None
    candidate = datetime.combine(ref.date(), time(hour, minute), tzinfo=ref.tzinfo)
    if candidate <= ref:
        candidate += timedelta(days=1)
    return candidate, m.group(0)


def parse_location(text: str) -> tuple[str | None, str | None]:
    m = _LOC_RE.search(text)
    if not m:
        return None, None
    loc = m.group(1).strip(" .")
    # reject time-ish or quantity-ish captures
    if not loc or loc[0].isdigit() or len(loc) < 3:
        return None, None
    return loc, m.group(0)
