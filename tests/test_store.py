import sqlite3

import pytest
from conftest import make_guide

from travel_agent.store import Store


def test_saves_and_reads_back_everything(store, kyoto):
    store.replace_guides("Japan", [kyoto])
    place = store.get_place("Kyoto")
    assert place.model_dump(exclude={"facts", "climate", "climate_source"}) == kyoto.model_dump()
    assert (place.facts, place.climate) == ([], [])


def test_saving_twice_creates_no_duplicates(store, kyoto):
    store.replace_guides("Japan", [kyoto])
    store.replace_guides("Japan", [kyoto])
    assert len(store.list_places("Japan")) == 1
    place = store.get_place("Kyoto")
    assert (len(place.sections), len(place.listings)) == (2, 2)


def test_failed_save_keeps_previous_data(store, kyoto):
    store.replace_guides("Japan", [kyoto])
    with pytest.raises(sqlite3.IntegrityError):
        store.replace_guides("Japan", [make_guide("Osaka", 5), make_guide("Nara", 5)])
    assert store.get_place("Kyoto") is not None
    assert store.get_place("Osaka") is None


def test_replacing_one_country_leaves_others(store, kyoto):
    store.replace_guides("Japan", [kyoto])
    store.replace_guides("India", [make_guide("Agra", 7, "India")])
    store.replace_guides("Japan", [])
    assert [p.title for p in store.list_places("India")] == ["Agra"]


def test_lookup_ignores_case_and_unknown_is_none(store, kyoto):
    store.replace_guides("Japan", [kyoto])
    assert store.get_place("kyoto").title == "Kyoto"
    assert store.get_place("Atlantis") is None


def test_data_survives_reopening(tmp_path, kyoto):
    with Store(tmp_path / "a.sqlite") as s:
        s.replace_guides("Japan", [kyoto])
    with Store(tmp_path / "a.sqlite") as s:
        assert s.get_place("Kyoto") is not None


def test_old_names_find_the_guide_but_real_titles_win(store):
    mumbai = make_guide("Mumbai", 1, "India", other_titles=["Bombay", "Agra"])
    store.replace_guides("India", [mumbai, make_guide("Agra", 2, "India")])
    assert store.get_place("bombay").title == "Mumbai"
    assert store.get_place("Agra").title == "Agra"


def test_a_second_command_waits_for_the_first(store):
    assert store._db.execute("PRAGMA busy_timeout").fetchone()[0] == 60_000


def test_a_guide_title_wins_over_another_guides_old_name(store):
    store.replace_guides(
        "Japan",
        [make_guide(other_titles=["Nara"]), make_guide(title="Nara", page_id=2)],
    )
    assert store.all_titles()["Nara"] == "Nara"


def test_a_saved_guide_reads_back_the_same(store):
    assert store.get_guide("Kyoto") is None
    store.save_guide("Kyoto", '{"place": "Kyoto"}')
    store.save_guide("Kyoto", '{"place": "Kyoto", "v": 2}')  # writing again replaces it
    assert store.get_guide("Kyoto") == '{"place": "Kyoto", "v": 2}'


def test_a_country_with_only_its_own_guide_has_basic_coverage(store):
    store.replace_guides("Peru", [make_guide("Peru", 1, "Peru", kind="country")])
    japan = [make_guide("Japan", 2, kind="country"), make_guide("Nara", 3)]
    store.replace_guides("Japan", japan)
    assert store.is_basic("Peru") and not store.is_basic("Japan") and not store.is_basic("Oz")
    assert store.countries() == ["Japan", "Peru"]


def test_all_written_guides_are_listed(tmp_path):
    with Store(tmp_path / "t.sqlite") as store:
        store.save_guide("Nice", "b")
        store.save_guide("Bath", "a")
        assert store.all_guides() == ["a", "b"]
