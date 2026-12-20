"""Numbers in one form, shared by the agent's checks and the scoring."""

import re
import unicodedata

_NUMBER = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    """Numbers in one form, so 1,600 equals 1600, 793.0 equals 793 and 09 equals 9."""
    numbers = set()
    for found in _NUMBER.findall(unicodedata.normalize("NFKC", text)):  # full-width digits
        whole, _, decimals = found.replace(",", "").partition(".")
        whole, decimals = whole.lstrip("0") or "0", decimals.rstrip("0")
        numbers.add(f"{whole}.{decimals}" if decimals else whole)
    return numbers
