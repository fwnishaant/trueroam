from travel_agent.numbers import numbers_in


def test_one_number_in_different_spellings_is_one_number():
    assert numbers_in("¥1,160 at 07:15, 793.0 m") == numbers_in("1160 yen at 7:15, 793 m")


def test_different_numbers_stay_different():
    assert numbers_in("1,600") != numbers_in("160") and numbers_in("0.5") == {"0.5"}


def test_full_width_digits_are_the_same_number():
    assert numbers_in("１，６００円") == numbers_in("１６００") == numbers_in("¥1,600") == {"1600"}
