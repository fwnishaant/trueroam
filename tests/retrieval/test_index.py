import numpy as np
import pytest
from conftest import make_guide

from travel_agent.models import Listing, Section
from travel_agent.retrieval import index as index_module
from travel_agent.retrieval.index import GuideIndex, IndexNotReady, build_index

WORDS = ["golden", "train", "noodles", "beach"]


class FakeEmbedder:
    """One axis for each known word, so similar texts share words."""

    name = "fake"

    def passages(self, texts):
        rows = [[float(w in t.lower()) for w in WORDS] + [0.1] for t in texts]
        return np.array(rows, dtype="float32")

    def question(self, text):
        return self.passages([text])[0]


class FailingEmbedder(FakeEmbedder):
    def passages(self, texts):
        raise RuntimeError("stopped")


class PrefersBeaches:
    def scores(self, question, texts):
        return [float("beach" in t.lower()) for t in texts]


@pytest.fixture
def loaded(store):
    sections = [
        Section(heading="Get in", path="Get in", position=0, text="Take the night train."),
        Section(heading="Eat", path="Eat", position=1, text="Buckwheat noodles."),
        Section(heading="Do", path="Do", position=2, text="A quiet beach."),
    ]
    listing = Listing(kind="see", name="Kinkaku-ji", section_path="See", description="Golden.")
    store.replace_guides("Japan", [make_guide(sections=sections, listings=[listing])])
    return store


@pytest.fixture
def built(loaded, tmp_path):
    assert build_index(loaded, ["Japan"], FakeEmbedder(), tmp_path / "index") == 4
    return tmp_path / "index"


@pytest.fixture
def index(built, loaded):
    return GuideIndex(built, loaded, FakeEmbedder(), PrefersBeaches())


def test_keyword_search_finds_an_exact_name(index):
    hits = index.search("Kinkaku-ji", mode="keyword")
    assert hits[0].passage.listing == "Kinkaku-ji"
    assert hits[0].passage.as_of is None


def test_keyword_search_ignores_accents_and_word_endings(index):
    assert index.search("nóodle", mode="keyword")[0].passage.section == "Eat"


def test_meaning_search_uses_the_question_vector(index):
    assert index.search("train", mode="meaning")[0].passage.section == "Get in"


def test_hybrid_returns_each_passage_once(index):
    ids = [h.passage.id for h in index.search("golden train in Kyoto", mode="hybrid")]
    assert len(ids) == len(set(ids)) == 4


def test_reranked_order_follows_the_reranker(index):
    hits = index.search("golden train in Kyoto", limit=2)
    assert len(hits) == 2
    assert hits[0].passage.section == "Do"


def test_punctuation_in_a_question_is_safe(index):
    question = 'What\'s "open" (late) in Kyoto? AND OR * : ~ ^2 [a TO b] \\'
    for mode in ("keyword", "meaning", "hybrid", "reranked"):
        assert index.search(question, mode=mode)


def test_question_without_known_words_is_not_an_error(index):
    assert index.search("zzz", mode="keyword") == []


def test_reloaded_guides_make_the_index_out_of_date(index, built, loaded):
    # No finished run is recorded, as when a reload stops after the first country.
    loaded.replace_guides("Japan", [make_guide()])
    with pytest.raises(IndexNotReady, match="tra index"):
        GuideIndex(built, loaded, FakeEmbedder())
    with pytest.raises(IndexNotReady, match="tra index"):
        index.search("Kyoto")  # an index that was already open


def test_every_batch_is_indexed(loaded, tmp_path, monkeypatch):
    monkeypatch.setattr(index_module, "BATCH", 3)
    assert build_index(loaded, ["Japan"], FakeEmbedder(), tmp_path / "i") == 4
    index = GuideIndex(tmp_path / "i", loaded, FakeEmbedder())
    assert index.table.count_rows() == 4


def test_hybrid_uses_keywords_and_puts_the_best_first(index):
    # "Buckwheat" means nothing to the fake embedder, so only keywords can rank it first.
    hits = index.search("buckwheat", mode="hybrid")
    assert hits[0].passage.section == "Eat"
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


def test_another_embedding_model_makes_the_index_out_of_date(built, loaded):
    other = FakeEmbedder()
    other.name = "other"
    with pytest.raises(IndexNotReady, match="tra index"):
        GuideIndex(built, loaded, other)


def test_missing_index_says_what_to_run(tmp_path, store):
    with pytest.raises(IndexNotReady, match="tra index"):
        GuideIndex(tmp_path, store, FakeEmbedder())


def test_interrupted_build_is_not_used(built, loaded):
    with pytest.raises(RuntimeError):
        build_index(loaded, ["Japan"], FailingEmbedder(), built)
    with pytest.raises(IndexNotReady, match="tra index"):
        GuideIndex(built, loaded, FakeEmbedder())
