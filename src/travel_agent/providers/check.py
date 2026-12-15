"""Checks the keys and compares the free models on ten fixed cases."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Literal

import groq
import yaml
from google import genai
from pydantic import BaseModel

from travel_agent.config import Settings
from travel_agent.providers.llm import (
    BadReply,
    GeminiClient,
    GroqClient,
    LLMClient,
    ProviderError,
)
from travel_agent.providers.search import search_web


class KeyStatus(BaseModel):
    provider: str
    status: Literal["ok", "missing", "failed"]
    detail: str = ""
    models: list[str] = []


class SourceChoice(BaseModel):
    source: Literal["guides", "facts", "climate", "web"]


class GroundedAnswer(BaseModel):
    found: bool
    answer: str


class ClaimVerdict(BaseModel):
    supported: bool


class Case(BaseModel):
    id: str
    kind: Literal["plan", "answer", "claim"]
    question: str
    expected: str
    passage: str = ""


class CaseResult(BaseModel):
    case_id: str
    correct: bool
    note: str = ""
    tokens: int = 0
    latency_ms: int = 0


SYSTEM = {
    "plan": (
        "Choose the one best source for a travel question. "
        "guides: descriptions of places, sights, food, transport and customs. "
        "facts: fixed country facts such as currency, plugs and emergency numbers. "
        "climate: monthly temperature and rainfall averages. "
        "web: anything that changes, such as visas, fees, advisories and closures."
    ),
    "answer": (
        "Answer only from the passage. If the passage does not contain the answer, "
        "set found to false and leave answer empty."
    ),
    "claim": (
        "Decide whether the passage supports the claim. Simple arithmetic is allowed. "
        "If the claim says more than the passage, or differs from it, supported is false."
    ),
}
SCHEMAS = {"plan": SourceChoice, "answer": GroundedAnswer, "claim": ClaimVerdict}


def load_cases() -> list[Case]:
    text = Path(__file__).with_name("compare_prompts.yaml").read_text(encoding="utf-8")
    return [Case(**item) for item in yaml.safe_load(text)]


def score(case: Case, reply: BaseModel) -> bool:
    if isinstance(reply, SourceChoice):
        return reply.source == case.expected
    if isinstance(reply, ClaimVerdict):
        return reply.supported == (case.expected == "supported")
    if isinstance(reply, GroundedAnswer):
        if case.expected == "not_found":
            return not reply.found
        # Whole number only, so 1600 does not count as 600.
        return reply.found and case.expected in re.findall(r"\d+", reply.answer)
    return False


def run_case(client: LLMClient, case: Case) -> CaseResult:
    label = "Claim" if case.kind == "claim" else "Question"
    passage = f"Passage:\n{case.passage}\n\n" if case.passage else ""
    prompt = f"{passage}{label}: {case.question}"
    try:
        reply = client.generate(prompt, system=SYSTEM[case.kind], schema=SCHEMAS[case.kind])
    except BadReply:
        return CaseResult(case_id=case.id, correct=False, note="unusable reply")
    return CaseResult(
        case_id=case.id,
        correct=score(case, reply.parsed),
        note=reply.parsed.model_dump_json(),
        tokens=reply.input_tokens + reply.output_tokens,
        latency_ms=reply.latency_ms,
    )


def _check(provider: str, key, test: Callable[[str], KeyStatus]) -> KeyStatus:
    if key is None:
        return KeyStatus(provider=provider, status="missing", detail="Add this key to .env")
    try:
        return test(key.get_secret_value())
    except ProviderError as error:
        return KeyStatus(provider=provider, status="failed", detail=str(error))
    except Exception as error:
        # Only the type: some libraries put the key or full request in the message.
        return KeyStatus(provider=provider, status="failed", detail=type(error).__name__)


def _check_gemini(key: str) -> KeyStatus:
    client = genai.Client(api_key=key)  # kept in a variable: it closes when unused
    models = sorted(
        m.name.removeprefix("models/")
        for m in client.models.list()
        if "generateContent" in (m.supported_actions or [])
    )
    lite = [m for m in models if m.endswith("flash-lite")]
    if not lite:
        return KeyStatus(
            provider="gemini", status="failed", detail="No Flash-Lite model", models=models
        )
    GeminiClient(key, lite[-1]).generate("Reply with the word ready.")
    detail = f"{lite[-1]} replied. Read your limits in Google AI Studio."
    return KeyStatus(provider="gemini", status="ok", detail=detail, models=models)


def _check_groq(key: str) -> KeyStatus:
    models = sorted(m.id for m in groq.Groq(api_key=key).models.list().data)
    chat = [m for m in models if "gpt-oss" in m] or models
    client = GroqClient(key, chat[0])
    client.generate("Reply with the word ready.")
    limits = ", ".join(
        f"{k.removeprefix('x-ratelimit-limit-')}: {v}" for k, v in client.limits.items()
    )
    return KeyStatus(
        provider="groq", status="ok", detail=f"{chat[0]} replied. Limits: {limits}", models=models
    )


def _check_tavily(key: str) -> KeyStatus:
    found = search_web(key, "Kyoto official tourism website", max_results=1)
    return KeyStatus(provider="tavily", status="ok", detail=f"{len(found)} result returned")


def check_keys(settings: Settings) -> list[KeyStatus]:
    return [
        _check("gemini", settings.gemini_api_key, _check_gemini),
        _check("groq", settings.groq_api_key, _check_groq),
        _check("tavily", settings.tavily_api_key, _check_tavily),
    ]
