"""Numbers in one form, shared by the agent's checks and the scoring."""

import re
import unicodedata

_NUMBER = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?")
_TIME = re.compile(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*([ap])\.?\s*m\b\.?", re.IGNORECASE)
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
# A time, date or number as it is written, so each can be compared in its one form.
AS_WRITTEN = re.compile(rf"{_TIME.pattern}|{_ISO_DATE.pattern}|{_NUMBER.pattern}", re.IGNORECASE)


def _24_hour(found: re.Match) -> str:
    hour = int(found[1]) % 12 + (12 if found[3].lower() == "p" else 0)
    return f"{hour}:{found[2] or '00'}"


def numbers_in(text: str) -> set[str]:
    """Numbers in one form: 1,600 is 1600, 793.0 is 793, 09 is 9 and 5pm is 17:00."""
    numbers = set()
    text = unicodedata.normalize("NFKC", text)  # full-width digits
    text = _TIME.sub(_24_hour, text)  # 5pm is 17:00
    text = _ISO_DATE.sub(lambda d: f"{int(d[3])} {d[1]}", text)  # 2026-10-01 is 1 October 2026
    for found in _NUMBER.findall(text):
        whole, _, decimals = found.replace(",", "").partition(".")
        whole, decimals = whole.lstrip("0") or "0", decimals.rstrip("0")
        numbers.add(f"{whole}.{decimals}" if decimals else whole)
    return numbers
