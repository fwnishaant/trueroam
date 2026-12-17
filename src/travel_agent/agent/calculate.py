"""Calculations in code, only with numbers that stand in the evidence with the same unit."""

import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from travel_agent.retrieval.lookup import Evidence

UNITS = {
    "mm": ["mm", "millimetres", "millimeters"],
    "cm": ["cm", "centimetres", "centimeters"],
    "m": ["m", "metres", "meters", "metre", "meter"],
    "km": ["km", "kilometres", "kilometers", "kilometre", "kilometer"],
    "ft": ["ft", "feet", "foot"],
    "mi": ["mi", "miles", "mile"],
    "kg": ["kg", "kilograms", "kilogram"],
    "lb": ["lb", "lbs", "pounds", "pound"],
    "°C": ["°c", "c", "celsius", "degrees celsius", "degrees c"],
    "°F": ["°f", "f", "fahrenheit", "degrees fahrenheit", "degrees f"],
    "hours": ["hours", "hour", "hrs", "hr", "h"],
    "minutes": ["minutes", "minute", "mins", "min"],
    "rainy days": ["rainy days", "rainy day"],
    "yen": ["yen", "jpy", "¥", "円"],
    "baht": ["baht", "thb", "฿"],
    "rupees": ["rupees", "rupee", "inr", "₹", "rs.", "rs"],
}
NAMES = {alias: unit for unit, aliases in UNITS.items() for alias in aliases}
MONEY = {"yen", "baht", "rupees", "usd", "us dollars", "$", "eur", "euro", "euros", "€", "gbp", "£"}
FACTORS = {  # how many of the second make one of the first
    ("km", "mi"): 1 / Decimal("1.609344"),
    ("m", "ft"): 1 / Decimal("0.3048"),
    ("kg", "lb"): 1 / Decimal("0.45359237"),
}
_NUMBER = r"\d+(?:,\d{3})*(?:\.\d+)?"


class Value(BaseModel):
    label: str  # such as "Phuket"
    evidence_id: int
    number: str  # exactly as written in the evidence
    unit: str


class Calculation(BaseModel):
    kind: Literal["difference", "sum", "average", "rank", "convert"]
    values: list[Value]
    to_unit: str = ""  # for "convert"


class _Refused(Exception):
    pass


class _Number(BaseModel):
    label: str
    evidence_id: int
    amount: Decimal
    unit: str

    def __str__(self) -> str:
        return f"{self.label} {self.amount:f} {self.unit} [{self.evidence_id}]"


def calculate(item: Calculation, evidence: dict[int, Evidence]) -> Evidence | str:
    """The result as new evidence, or why it was refused."""
    try:
        numbers = [_read(value, evidence) for value in item.values]
        numbers, text = (
            _convert(numbers, item.to_unit)
            if item.kind == "convert"
            else _combine(item.kind, numbers)
        )
    except _Refused as reason:
        return f"The {item.kind} was not calculated: {reason}"
    return Evidence(
        kind="calculation",
        title=f"Calculated {item.kind}",
        text=text,
        source_url="",
        as_of=None,
        inputs=list(dict.fromkeys(n.evidence_id for n in numbers)),
    )


def _unit(name: str) -> str:
    plain = " ".join(name.casefold().split())
    return NAMES.get(plain, plain)


def _read(value: Value, evidence: dict[int, Evidence]) -> _Number:
    number = re.fullmatch(rf"[¥₹฿$€£]?\s?([-−–]?)({_NUMBER})", value.number.strip())
    if number is None:
        raise _Refused(f"{value.number!r} is not a plain number.")
    if value.evidence_id not in evidence:
        raise _Refused(f"evidence [{value.evidence_id}] does not exist.")
    amount, unit = _amount(*number.groups()), _unit(value.unit)
    if not _stands_in(evidence[value.evidence_id].text, amount, unit):
        raise _Refused(f"{value.number} {value.unit} is not in evidence [{value.evidence_id}].")
    return _Number(label=value.label, evidence_id=value.evidence_id, amount=amount, unit=unit)


def _amount(sign: str, digits: str) -> Decimal:
    return Decimal(digits.replace(",", "")) * (-1 if sign else 1)


def _stands_in(text: str, amount: Decimal, unit: str) -> bool:
    """True when the text has this whole number, with its sign, next to this unit."""
    names = "|".join(
        re.escape(n) for n in sorted([*UNITS.get(unit, []), unit], key=len, reverse=True)
    )
    if not unit:
        return False
    for found in re.finditer(rf"(?<![\d.,])((?<!\w)[-−–])?({_NUMBER})(?![\d]|[.,]\d)", text):
        if _amount(found[1] or "", found[2]) != amount:
            continue
        # Only money comes before its number, and "200 baht 300" gives 200 its unit, not 300.
        # The unit can also follow a range, such as "3-5 km".
        after = rf"(?:\s?(?:[-–—]|to)\s?{_NUMBER})?[\s-]?(?:{names})(?!\w)"
        before = rf"(?<!\w)(?<!\d\s)(?:{names})\s?$"
        if re.match(after, text[found.end() :], re.IGNORECASE) or (
            unit in MONEY and re.search(before, text[: found.start()], re.IGNORECASE)
        ):
            return True
    return False


def _combine(kind: str, numbers: list[_Number]) -> tuple[list[_Number], str]:
    if len(numbers) < 2:
        raise _Refused("it needs at least two values.")
    if len({n.unit for n in numbers}) > 1:
        raise _Refused("the values have different units.")
    unit = numbers[0].unit
    ordered = sorted(numbers, key=lambda n: -n.amount)
    if kind == "rank":
        places = [1 + sum(o.amount > n.amount for o in numbers) for n in ordered]
        items = "; ".join(f"{p}. {n}" for p, n in zip(places, ordered, strict=True))
        return ordered, f"Highest to lowest: {items}"
    if kind == "difference":
        if len(numbers) != 2:
            raise _Refused("a difference needs exactly two values.")
        high, low = ordered
        return ordered, f"{high} - {low} = {_plain(high.amount - low.amount)} {unit}"
    total = sum(n.amount for n in numbers)
    inputs = " + ".join(map(str, numbers))
    if kind == "sum":
        return numbers, f"{inputs} = {_plain(total)} {unit}"
    average = _rounded(total / len(numbers))
    return numbers, f"({inputs}) / {len(numbers)} = {average} {unit}"


def _convert(numbers: list[_Number], to_unit: str) -> tuple[list[_Number], str]:
    if not numbers:
        raise _Refused("it has no value.")
    to = _unit(to_unit)
    if to in MONEY or any(n.unit in MONEY for n in numbers):
        raise _Refused("no exchange rate is stored.")
    parts = [f"{n} = {_rounded(_converted(n, to))} {to}" for n in numbers]
    return numbers, "; ".join(parts)


def _converted(number: _Number, to: str) -> Decimal:
    amount, change = number.amount, (number.unit, to)
    if change == ("°C", "°F"):
        return amount * 9 / 5 + 32
    if change == ("°F", "°C"):
        return (amount - 32) * 5 / 9
    if change in FACTORS:
        return amount * FACTORS[change]
    if change[::-1] in FACTORS:
        return amount / FACTORS[change[::-1]]
    raise _Refused(f"{number.unit} cannot be changed to {to or 'an unnamed unit'}.")


def _rounded(amount: Decimal) -> str:
    """One decimal, or two for small numbers, so 0.04 does not become 0."""
    return _plain(round(amount, 1 if abs(amount) >= 1 else 2))


def _plain(amount: Decimal) -> str:
    text = f"{amount:f}"
    return (text.rstrip("0").rstrip(".") or "0") if "." in text else text
