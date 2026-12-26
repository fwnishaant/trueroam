import pytest

from travel_agent.agent.calculate import MONEY_SIGN, Calculation, calculate
from travel_agent.retrieval.lookup import Evidence


def climate(text):
    return Evidence(kind="climate", title="t", text=text, source_url="https://o", as_of=None)


EVIDENCE = {
    9: climate("Phuket. December: average high 29.3 °C, rain 135.8 mm, 12.5 rainy days"),
    10: climate("Ko Samui. December: rain 223.1 mm"),
    11: climate("Leh. January: average high -5.2 °C, average low -13.5 °C, rain 35.0 mm"),
    12: climate("Entry costs ¥2,500, or 1,000 yen for residents. The walk is 3-5 km."),
    13: climate("Sapporo: average low −10.1 °C. Altitude 3,096 m. Pass 300 baht."),
    14: climate("Krabi: rain 135.8 mm"),
}


def value(evidence_id, number, unit, label="A"):
    return {"label": label, "evidence_id": evidence_id, "number": number, "unit": unit}


def run(kind, *values, to_unit=""):
    return calculate(Calculation(kind=kind, values=values, to_unit=to_unit), EVIDENCE)


def test_difference_is_exact():
    result = run(
        "difference", value(9, "135.8", "mm", "Phuket"), value(10, "223.1", "mm", "Ko Samui")
    )
    assert result.text == "Ko Samui 223.1 mm [10] - Phuket 135.8 mm [9] = 87.3 mm"
    assert (result.kind, result.inputs) == ("calculation", [10, 9])
    assert "[9]" in result.date_note and "[10]" in result.date_note


def test_difference_of_negative_numbers():
    result = run("difference", value(11, "-13.5", "°C"), value(13, "-10.1", "C"))
    assert result.text.endswith("= 3.4 °C")


def test_sum_and_average():
    values = [value(9, "135.8", "mm"), value(10, "223.1", "mm"), value(14, "135.8", "mm")]
    assert run("sum", *values).text.endswith("= 494.7 mm")
    assert run("average", *values).text.endswith("= 164.9 mm")


def test_rank_orders_and_keeps_ties():
    text = run("rank", value(9, "135.8", "mm", "Phuket"), value(10, "223.1", "mm", "Ko Samui"),
               value(14, "135.8", "mm", "Krabi"), value(11, "35.0", "mm", "Leh")).text  # fmt: skip
    assert text == (
        "Highest to lowest: 1. Ko Samui 223.1 mm [10]; 2. Phuket 135.8 mm [9]; "
        "2. Krabi 135.8 mm [14]; 4. Leh 35.0 mm [11]. "
        "Lowest to highest: Leh, Krabi, Phuket, Ko Samui"
    )


@pytest.mark.parametrize(
    "bad",
    [
        value(9, "136", "mm"),  # rounded
        value(9, "35.8", "mm"),  # part of another number
        value(11, "13.5", "°C"),  # lost its minus sign
        value(99, "135.8", "mm"),  # no such evidence
        value(9, "about 135.8", "mm"),
        value(9, "135.8", "°C"),  # the evidence gives it in mm
        value(12, "-5", "km"),  # "3-5 km" is a range
        value(9, "", "mm"),
    ],
)
def test_a_number_not_in_its_evidence_is_refused(bad):
    result = run("difference", value(10, "223.1", "mm"), bad)
    assert isinstance(result, str) and result


def test_thousands_and_money_signs_are_read():
    result = run("difference", value(12, "¥2,500", "yen"), value(12, "1,000", "yen"))
    assert result.text.endswith("= 1500 yen")


def test_mixed_units_and_currency_are_refused():
    assert "unit" in run("sum", value(9, "135.8", "mm"), value(9, "29.3", "°C"))
    assert "unit" in run("sum", value(12, "2,500", "yen"), value(13, "300", "baht"))
    assert "exchange" in run("convert", value(12, "2,500", "yen"), to_unit="USD")
    assert isinstance(run("convert", value(9, "135.8", "mm"), to_unit="°F"), str)


def test_convert_handles_negative_temperatures():
    assert run("convert", value(11, "-13.5", "°C"), to_unit="°F").text == "A -13.5 °C [11] = 7.7 °F"


def test_convert_lengths():
    assert run("convert", value(13, "3,096", "m"), to_unit="feet").text.endswith("= 10157.5 ft")
    assert run("convert", value(12, "5", "km"), to_unit="miles").text.endswith("= 3.1 mi")


@pytest.mark.parametrize("kind", ["difference", "sum", "average", "rank"])
def test_one_value_is_not_enough(kind):
    assert "two" in run(kind, value(9, "135.8", "mm"))


def test_a_difference_takes_exactly_two():
    three = [value(9, "135.8", "mm"), value(10, "223.1", "mm"), value(14, "135.8", "mm")]
    assert isinstance(run("difference", *three), str)
    assert isinstance(run("convert", to_unit="°F"), str)


@pytest.mark.parametrize(
    "text, number, unit",
    [
        ("The bus takes 2 hours 30 minutes.", "30", "hours"),
        ("Adults 200 baht 300 seats", "300", "baht"),
    ],
)
def test_a_unit_that_belongs_to_the_number_before_is_refused(text, number, unit):
    evidence = {1: Evidence(kind="guide", title="t", text=text, source_url="https://g", as_of=None)}
    item = Calculation(kind="sum", values=[value(1, number, unit)] * 2)
    assert isinstance(calculate(item, evidence), str)


@pytest.mark.parametrize(
    "text",
    ["12 euros", "€12", "£8", "CHF 20", "AED 50", "Rs 300", "₩9,000", "RM 15", "R$ 40", "50 lira",
     "20 rand", "100 pesos", "₫50,000", "¥500", "300 baht", "₹980", "Rs. 50", "THB 100", "$5",
     "US$5", "EGP 200", "50 Egyptian pounds", "Rp 20,000", "IDR 5000", "9,000 won", "₺40",
     "MVR 30", "15 rufiyaa", "NZ$12", "30 dollars", "5 Swiss francs", "200 dirhams"],
)  # fmt: skip
def test_every_currency_is_known_as_money(text):
    assert MONEY_SIGN.search(f"It costs {text}.")


@pytest.mark.parametrize(
    "text",
    ["We won 3 medals.", "Try 2 dishes.", "10 real people", "It has 3 rooms.", "A 5 km walk"],
)
def test_other_words_are_not_money(text):
    assert not MONEY_SIGN.search(text)


def priced(country, text):
    return Evidence(kind="guide", title="t", text=text, source_url="https://g", as_of=None,
                    country=country)  # fmt: skip


def test_money_of_two_currencies_is_not_compared():
    evidence = {
        1: priced("Canada", "Entry is $20."),
        2: priced("United States", "Entry is $30, or $25 online."),
        3: priced("United States", "Entry is $10."),
        4: priced("", "Entry is $10."),
        5: priced("", "Entry is €10."),
        6: priced("", "Entry is €4."),
    }

    def result(*pairs, unit="$"):
        values = [value(i, n, unit) for i, n in pairs]
        return calculate(Calculation(kind="difference", values=values), evidence)

    assert "currency" in result((1, "20"), (2, "30"))
    assert "currency" in result((3, "10"), (4, "10"))  # a page of an unknown country
    assert result((2, "30"), (3, "10")).text.endswith("= 20 dollars")
    assert result((2, "30"), (2, "25")).text.endswith("= 5 dollars")
    assert result((5, "10"), (6, "4"), unit="euros").text.endswith("= 6 euros")


ZONES = {
    1: climate("Nepal time zone: UTC+05:45"),
    2: climate("India time zone: UTC+05:30 (Kolkata)"),
    3: climate("Brazil time zone: UTC−03:00 (Sao Paulo)"),
    4: climate("Italy time zone: UTC+01:00 (Rome; UTC+02:00 in summer)"),
    5: climate("The walk takes 345 minutes."),
}


def zones(kind, *values):
    return calculate(Calculation(kind=kind, values=values), ZONES)


@pytest.mark.parametrize("number, unit", [("+05:45", ""), ("UTC+05:45", "UTC"), ("+5:45", "hours")])
def test_a_time_difference_says_who_is_ahead(number, unit):
    result = zones(
        "difference", value(2, "+05:30", "UTC", "India"), value(1, number, unit, "Nepal")
    )
    assert result.text == (
        "Nepal UTC+05:45 [1] - India UTC+05:30 [2] = 15 minutes. "
        "The clock in Nepal is ahead of India"
    )


def test_a_time_difference_crosses_zero_and_knows_summer_time():
    result = zones(
        "difference", value(3, "-03:00", "UTC", "Brazil"), value(4, "+02:00", "UTC", "Italy")
    )
    assert "Brazil UTC-03:00 [3] = 5 hours." in result.text
    result = zones(
        "difference", value(2, "+05:30", "UTC", "India"), value(4, "+02:00", "UTC", "Italy")
    )
    assert "= 3 hours 30 minutes. The clock in India is ahead of Italy" in result.text


def test_the_same_time_zone_has_no_difference():
    result = zones(
        "difference", value(1, "+05:45", "UTC", "Nepal"), value(1, "+05:45", "UTC", "Pokhara")
    )
    assert result.text.endswith("= 0 minutes. The clocks show the same time")


def test_a_wrong_time_zone_is_refused():
    italy = value(4, "+01:00", "UTC", "Italy")
    assert "not in evidence" in zones("difference", value(1, "+05:30", "UTC"), italy)
    assert "not in evidence" in zones("difference", value(1, "-05:45", "UTC"), italy)
    assert "different units" in zones("difference", value(5, "345", "minutes"), italy)
    assert isinstance(zones("sum", value(1, "+05:45", "UTC"), italy), str)
