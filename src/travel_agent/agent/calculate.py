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
}
# Each currency's signs and codes, written before or after a number, and its words, written after.
CURRENCIES: dict[str, tuple[list[str], list[str]]] = {
    "yen": (["¥", "JPY"], ["yen", "円"]),
    "baht": (["฿", "THB"], ["baht"]),
    "rupees": (["₹", "INR", "Rs.", "Rs"], ["rupees", "rupee"]),
    "Sri Lankan rupees": (["LKR", "SLR"], ["Sri Lankan rupees"]),
    "Nepalese rupees": (["NPR"], ["Nepalese rupees", "Nepali rupees"]),
    "euros": (["€", "EUR"], ["euros", "euro"]),
    "pounds sterling": (["£", "GBP"], ["pounds sterling", "pence"]),
    "Egyptian pounds": (["E£", "EGP", "LE"], ["Egyptian pounds", "Egyptian pound"]),
    "Swiss francs": (["CHF", "SFr.", "SFr", "Fr."], ["Swiss francs", "francs", "franc"]),
    "dirhams": (["AED", "Dhs", "Dh"], ["dirhams", "dirham"]),
    "lira": (["₺", "TRY", "TL"], ["lira", "liras"]),
    "won": (["₩", "KRW"], ["won"]),
    "ringgit": (["RM", "MYR"], ["ringgit"]),
    "rufiyaa": (["MVR", "Rf"], ["rufiyaa"]),
    "dong": (["₫", "VND"], ["dong"]),
    "rupiah": (["Rp", "IDR"], ["rupiah"]),
    "rand": (["ZAR"], ["rand"]),
    "reais": (["R$", "BRL"], ["reais"]),
    "pesos": (["M$", "MXN$", "MXN"], ["pesos", "peso"]),
    "dollars": (["$"], ["dollars", "dollar"]),
    "US dollars": (["US$", "USD"], ["US dollars"]),
    "Canadian dollars": (["C$", "CA$", "CAD"], ["Canadian dollars"]),
    "Australian dollars": (["A$", "AU$", "AUD"], ["Australian dollars"]),
    "New Zealand dollars": (["NZ$", "NZD"], ["New Zealand dollars"]),
    "Singapore dollars": (["S$", "SGD"], ["Singapore dollars"]),
}
UNITS |= {
    name: list(dict.fromkeys(x.casefold() for x in [*signs, *words]))
    for name, (signs, words) in CURRENCIES.items()
}
# "$" in Canada and "$" in the United States are different money.
SHARED = {"$", "dollar", "dollars", "rs", "rs.", "rupee", "rupees", "peso", "pesos"}
NAMES = {alias: unit for unit, aliases in UNITS.items() for alias in aliases}
MONEY = set(CURRENCIES)
_WORDS = "|".join(re.escape(w) for _, words in CURRENCIES.values() for w in words)
_SIGNS = "|".join(
    re.escape(s)
    for s in sorted({s for signs, _ in CURRENCIES.values() for s in signs}, key=len, reverse=True)
)
# An amount of money. Codes need their capitals: "try 2 dishes" is not Turkish lira.
MONEY_SIGN = re.compile(rf"(?<!\w)(?:{_SIGNS})\s?\d|\d\s?(?:(?:{_SIGNS})(?!\w)|(?i:{_WORDS})\b)")
FACTORS = {  # how many of the second make one of the first
    ("km", "mi"): 1 / Decimal("1.609344"),
    ("m", "ft"): 1 / Decimal("0.3048"),
    ("kg", "lb"): 1 / Decimal("0.45359237"),
}
_NUMBER = r"\d+(?:,\d{3})*(?:\.\d+)?"
OFFSET = "UTC offset"  # a time zone, counted in minutes
_OFFSET = r"([+\-−–])(\d{1,2}):(\d{2})"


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
        if self.unit == OFFSET:
            hours, minutes = divmod(abs(int(self.amount)), 60)
            sign = "-" if self.amount < 0 else "+"
            return f"{self.label} UTC{sign}{hours:02}:{minutes:02} [{self.evidence_id}]"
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
        if item.kind != "convert" and any(_plain_name(v.unit) in SHARED for v in item.values):
            ids = {n.evidence_id for n in numbers}
            countries = {evidence[i].country for i in ids}
            if len(ids) > 1 and (len(countries) > 1 or "" in countries):
                raise _Refused("the amounts may be in the currency of different countries.")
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


def _plain_name(unit: str) -> str:
    return " ".join(unit.casefold().split())


def _unit(name: str) -> str:
    return NAMES.get(_plain_name(name), _plain_name(name))


def _read(value: Value, evidence: dict[int, Evidence]) -> _Number:
    if offset := re.fullmatch(rf"(?:UTC\s?)?{_OFFSET}", value.number.strip()):
        return _read_offset(value, _minutes(*offset.groups()), evidence)
    number = re.fullmatch(rf"(?:{_SIGNS})?\s?([-−–]?)({_NUMBER})", value.number.strip())
    if number is None:
        raise _Refused(f"{value.number!r} is not a plain number.")
    if value.evidence_id not in evidence:
        raise _Refused(f"evidence [{value.evidence_id}] does not exist.")
    amount, unit = _amount(*number.groups()), _unit(value.unit)
    if not _stands_in(evidence[value.evidence_id].text, amount, unit):
        raise _Refused(f"{value.number} {value.unit} is not in evidence [{value.evidence_id}].")
    return _Number(label=value.label, evidence_id=value.evidence_id, amount=amount, unit=unit)


def _read_offset(value: Value, minutes: Decimal, evidence: dict[int, Evidence]) -> _Number:
    if value.evidence_id not in evidence:
        raise _Refused(f"evidence [{value.evidence_id}] does not exist.")
    stated = re.findall(rf"UTC{_OFFSET}(?!\d)", evidence[value.evidence_id].text)
    if minutes not in {_minutes(*s) for s in stated}:
        raise _Refused(f"{value.number} is not in evidence [{value.evidence_id}].")
    return _Number(label=value.label, evidence_id=value.evidence_id, amount=minutes, unit=OFFSET)


def _minutes(sign: str, hours: str, minutes: str) -> Decimal:
    return _amount("" if sign == "+" else sign, str(int(hours) * 60 + int(minutes)))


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
        # Both ways, because the checker refuses an order that the evidence does not state.
        lowest_first = ", ".join(n.label for n in reversed(ordered))
        return ordered, f"Highest to lowest: {items}. Lowest to highest: {lowest_first}"
    if kind == "difference":
        if len(numbers) != 2:
            raise _Refused("a difference needs exactly two values.")
        high, low = ordered
        if unit == OFFSET:
            return ordered, f"{high} - {low} = {_time_apart(high, low)}"
        return ordered, f"{high} - {low} = {_plain(high.amount - low.amount)} {unit}"
    if unit == OFFSET:
        raise _Refused("time zones can only be compared.")
    total = sum(n.amount for n in numbers)
    inputs = " + ".join(map(str, numbers))
    if kind == "sum":
        return numbers, f"{inputs} = {_plain(total)} {unit}"
    average = _rounded(total / len(numbers))
    return numbers, f"({inputs}) / {len(numbers)} = {average} {unit}"


def _time_apart(high: _Number, low: _Number) -> str:
    """Says who is ahead, because the checker refuses what the evidence does not state."""
    hours, minutes = divmod(int(high.amount - low.amount), 60)
    if not hours and not minutes:
        return "0 minutes. The clocks show the same time"
    parts = [(hours, "hour"), (minutes, "minute")]
    apart = " ".join(f"{n} {name}{'s' * (n > 1)}" for n, name in parts if n)
    return f"{apart}. The clock in {high.label} is ahead of {low.label}"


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
