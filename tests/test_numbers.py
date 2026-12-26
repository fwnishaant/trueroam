from travel_agent.numbers import numbers_in


def test_one_number_in_different_spellings_is_one_number():
    assert numbers_in("¥1,160 at 07:15, 793.0 m") == numbers_in("1160 yen at 7:15, 793 m")


def test_different_numbers_stay_different():
    assert numbers_in("1,600") != numbers_in("160") and numbers_in("0.5") == {"0.5"}


def test_full_width_digits_are_the_same_number():
    assert numbers_in("１，６００円") == numbers_in("１６００") == numbers_in("¥1,600") == {"1600"}


def test_12_hour_times_equal_24_hour_times():
    assert numbers_in("open 9am to 5 p.m.") == numbers_in("09:00–17:00")
    assert numbers_in("7:15PM") == numbers_in("19:15") and numbers_in("12 am") == {"0"}
    assert numbers_in("12:30pm") == numbers_in("12:30")


def test_a_date_written_two_ways_is_one_date():
    assert numbers_in("2026-10-01") == numbers_in("1 October 2026") == {"1", "2026"}


def test_a_time_with_a_dot_is_the_same_time():
    assert numbers_in("8.15 am to 6.30pm") == numbers_in("8:15 am to 6:30pm")
    assert numbers_in("8.15 am to 6.30pm") == numbers_in("08:15-18:30")
    assert numbers_in("a 6.30 pass") == {"6.3"}  # a price stays a price
