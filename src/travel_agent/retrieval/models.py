"""The two local search models. They are downloaded once, then run on this computer."""

import os
from functools import cached_property
from typing import Protocol

import numpy as np

from travel_agent.config import Settings

# Exact versions, so scores can be repeated.
EMBEDDER = "BAAI/bge-small-en-v1.5"
EMBEDDER_REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
RERANKER = "BAAI/bge-reranker-v2-m3"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
# From the model card. Only questions get it, not passages.
QUESTION_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder(Protocol):
    name: str

    def passages(self, texts: list[str]) -> np.ndarray: ...
    def question(self, text: str) -> np.ndarray: ...


class Reranker(Protocol):
    def scores(self, question: str, texts: list[str]) -> list[float]: ...


def _options(settings: Settings, revision: str) -> dict:
    # Set before the model libraries load, because they read these only once.
    os.environ["HF_HUB_CACHE"] = str(settings.models_dir)
    os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
    import torch  # slow to load, so only when a model is needed
    from transformers.utils.logging import disable_progress_bar

    disable_progress_bar()
    gpu = torch.cuda.is_available()
    return {
        "revision": revision,
        "device": "cuda" if gpu else "cpu",
        "model_kwargs": {"dtype": torch.float16 if gpu else torch.float32},
    }


class LocalEmbedder:
    name = f"{EMBEDDER}@{EMBEDDER_REVISION}"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.cut = 0  # texts longer than the model can read, so far

    @cached_property
    def model(self):
        options = _options(self.settings, EMBEDDER_REVISION)
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(EMBEDDER, **options)

    def passages(self, texts: list[str]) -> np.ndarray:
        tokens = self.model.tokenizer(texts, truncation=False, verbose=False)["input_ids"]
        self.cut += sum(len(t) > self.model.max_seq_length for t in tokens)
        vectors = self.model.encode(texts, batch_size=128, normalize_embeddings=True)
        return vectors.astype("float32")

    def question(self, text: str) -> np.ndarray:
        return self.passages([QUESTION_PREFIX + text])[0]


class LocalReranker:
    def __init__(self, settings: Settings):
        self.settings = settings

    @cached_property
    def model(self):
        options = _options(self.settings, RERANKER_REVISION)
        from sentence_transformers import CrossEncoder

        return CrossEncoder(RERANKER, max_length=1024, **options)

    def scores(self, question: str, texts: list[str]) -> list[float]:
        return self.model.predict([(question, t) for t in texts], batch_size=16).tolist()
