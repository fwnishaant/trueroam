"""Builds and searches the local guide index."""

import json
from collections.abc import Iterable
from itertools import batched
from pathlib import Path
from typing import Literal, get_args

import lancedb
import pyarrow as pa
from lancedb.index import FTS
from pydantic import BaseModel

from travel_agent.retrieval.models import Embedder, Reranker
from travel_agent.retrieval.passages import Passage, build_passages
from travel_agent.store import Store

Mode = Literal["keyword", "meaning", "hybrid", "reranked"]
MODES = get_args(Mode)
TABLE = "passages"
BATCH = 4096
CANDIDATES = 100  # taken from each ranking before they are joined; 30 lost a passage among 541,000
RRF_K = 60  # the usual constant for joining rankings


class IndexNotReady(Exception):
    """The index is missing, unfinished or older than the guides."""


class Hit(BaseModel):
    passage: Passage
    score: float


class IndexInfo(BaseModel):
    guides_run: int | None
    embedder: str
    passages: int


def _info_path(index_dir: Path) -> Path:
    return index_dir / "index_info.json"


def build_index(store: Store, countries: Iterable[str], embedder: Embedder, index_dir: Path) -> int:
    """Rebuild the whole index. Until it finishes, searches say it is not ready."""
    index_dir.mkdir(parents=True, exist_ok=True)
    _info_path(index_dir).unlink(missing_ok=True)
    guides_run = store.latest_run_id("guides_changed")
    passages = [
        passage
        for country in countries
        for place in store.list_places(country)
        for passage in build_passages(store.get_place(place.title))
    ]
    db, table = lancedb.connect(index_dir), None
    for batch in batched(passages, BATCH):
        vectors = embedder.passages([p.search_text for p in batch])
        rows = pa.table(
            {
                "id": [p.id for p in batch],
                "search_text": [p.search_text for p in batch],
                "passage": [p.model_dump_json() for p in batch],
                "vector": pa.array(list(vectors), pa.list_(pa.float32(), vectors.shape[1])),
            }
        )
        if table is None:
            table = db.create_table(TABLE, rows, mode="overwrite")
        else:
            table.add(rows)
    if table is None:
        raise IndexNotReady("No guides are stored. Run `tra ingest guides` first.")
    table.create_index(
        "search_text",
        config=FTS(language="English", stem=True, remove_stop_words=True, ascii_folding=True),
    )
    if table.count_rows() != len(passages):
        raise RuntimeError(f"Only {table.count_rows()} of {len(passages)} passages were saved.")
    info = IndexInfo(guides_run=guides_run, embedder=embedder.name, passages=len(passages))
    _info_path(index_dir).write_text(info.model_dump_json(), encoding="utf-8")
    return len(passages)


class GuideIndex:
    def __init__(
        self, index_dir: Path, store: Store, embedder: Embedder, reranker: Reranker | None = None
    ):
        if not _info_path(index_dir).exists():
            raise IndexNotReady("The search index is missing or unfinished. Run `tra index`.")
        info = IndexInfo(**json.loads(_info_path(index_dir).read_text(encoding="utf-8")))
        self.info, self.store, self.embedder, self.reranker = info, store, embedder, reranker
        self._check_current()
        self.table = lancedb.connect(index_dir).open_table(TABLE)

    def _check_current(self) -> None:
        now = (self.store.latest_run_id("guides_changed"), self.embedder.name)
        if (self.info.guides_run, self.info.embedder) != now:
            raise IndexNotReady("The search index is out of date. Run `tra index`.")

    def search(self, question: str, *, mode: Mode = "reranked", limit: int = 8) -> list[Hit]:
        self._check_current()
        if mode == "keyword":
            return self._keyword(question, limit)
        if mode == "meaning":
            return self._meaning(question, limit)
        hits = _join(self._keyword(question, CANDIDATES), self._meaning(question, CANDIDATES))
        if mode == "reranked" and hits:
            if self.reranker is None:
                raise ValueError("Reranked search needs a reranker.")
            scores = self.reranker.scores(question, [h.passage.search_text for h in hits])
            hits = [Hit(passage=h.passage, score=s) for h, s in zip(hits, scores, strict=True)]
            hits.sort(key=lambda h: -h.score)
        return hits[:limit]

    def _keyword(self, question: str, limit: int) -> list[Hit]:
        rows = self.table.search(question, query_type="fts").limit(limit).to_list()
        return [_hit(r, r["_score"]) for r in rows]

    def _meaning(self, question: str, limit: int) -> list[Hit]:
        query = self.table.search(self.embedder.question(question), query_type="vector")
        rows = query.distance_type("cosine").limit(limit).to_list()
        return [_hit(r, 1 - r["_distance"]) for r in rows]


def _hit(row: dict, score: float) -> Hit:
    return Hit(passage=Passage.model_validate_json(row["passage"]), score=score)


def _join(*rankings: list[Hit]) -> list[Hit]:
    """Reciprocal rank fusion: passages ranked high in either list come first."""
    scores: dict[str, float] = {}
    passages: dict[str, Passage] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, 1):
            key = hit.passage.id
            passages[key] = hit.passage
            scores[key] = scores.get(key, 0) + 1 / (RRF_K + rank)
    hits = [Hit(passage=passages[k], score=s) for k, s in scores.items()]
    return sorted(hits, key=lambda h: -h.score)
