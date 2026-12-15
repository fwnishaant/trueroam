from datetime import UTC, date, datetime

import pytest

from travel_agent.models import Listing, Section, StoredGuide
from travel_agent.store import Store


def make_guide(title="Kyoto", page_id=18579, country="Japan", **changes) -> StoredGuide:
    values = {
        "page_id": page_id,
        "title": title,
        "revision_id": 1001,
        "revised_at": datetime(2026, 11, 20, tzinfo=UTC),
        "kind": "city",
        "quality": "guide",
        "parent": "Kansai",
        "lat": 35.0,
        "lon": 135.7,
        "country": country,
        "wikidata_id": "Q34600",
        "featured": True,
        "source_url": "https://en.wikivoyage.org/w/index.php?title=Kyoto&oldid=1001",
        "sections": [
            Section(heading="Overview", path="Overview", position=0, text="Old capital."),
            Section(heading="See", path="See", position=1, text="Temples."),
        ],
        "listings": [
            Listing(kind="see", name="Kinkaku-ji", section_path="See", price="¥500",
                    last_edited=date(2024, 5, 1)),
            Listing(kind="see", name="Undated", section_path="See"),
        ],
    }  # fmt: skip
    return StoredGuide(**(values | changes))


@pytest.fixture
def kyoto():
    return make_guide()


@pytest.fixture
def store(tmp_path):
    with Store(tmp_path / "t.sqlite") as s:
        yield s
