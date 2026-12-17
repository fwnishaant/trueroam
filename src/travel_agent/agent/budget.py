"""Limits for one question, and AI calls that wait once and then use a backup."""

import json
import time
from collections.abc import Callable

from pydantic import BaseModel

from travel_agent.providers.llm import BadReply, LLMClient, LLMReply, QuotaExceeded, Unavailable

WAIT_S = 5
# Held back with each kept call, so the writer has room for its evidence and time to answer.
WRITER_TOKENS = 10_000
WRITER_SECONDS = 30


class Limits(BaseModel):
    ai_calls: int = 8
    tokens: int = 40_000
    web_searches: int = 4
    research_rounds: int = 2
    seconds: float = 120


class LimitReached(Exception):
    """The message names the limit."""


class Budget:
    def __init__(self, limits: Limits, clock: Callable[[], float] = time.monotonic):
        self.limits, self._clock, self._started = limits, clock, clock()
        self.ai_calls = self.tokens = self.web_searches = 0

    @property
    def seconds(self) -> float:
        return self._clock() - self._started

    def check_ai(self, prompt: str, keep: int = 0) -> None:
        """Raise when one more call would pass a limit. `keep` calls are held for the writer."""
        self._check_time(keep * WRITER_SECONDS)
        if self.ai_calls + 1 + keep > self.limits.ai_calls:
            raise LimitReached(f"Limit of {self.limits.ai_calls} AI calls reached.")
        # A token is about 4 letters of English, so 3 leaves some room.
        estimate = len(prompt) // 3 + keep * WRITER_TOKENS
        if self.tokens + estimate > self.limits.tokens:
            raise LimitReached(f"Limit of {self.limits.tokens:,} tokens reached.")

    def use_ai(self, reply: LLMReply) -> None:
        self.count(reply.requests, reply.input_tokens + reply.output_tokens)

    def count(self, requests: int, tokens: int) -> None:
        self.ai_calls += requests
        self.tokens += tokens

    def use_web(self) -> None:
        self._check_time(WRITER_SECONDS)
        if self.web_searches >= self.limits.web_searches:
            raise LimitReached(f"Limit of {self.limits.web_searches} web searches reached.")
        self.web_searches += 1

    def _check_time(self, kept: float) -> None:
        if self.seconds + kept >= self.limits.seconds:
            raise LimitReached(f"Limit of {self.limits.seconds:.0f} seconds reached.")


class Caller:
    """Asks the main model. With no backup, as in scored runs, a failure is raised."""

    def __init__(
        self,
        main: LLMClient,
        backup: LLMClient | None,
        budget: Budget,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.main, self.backup, self.budget, self._sleep = main, backup, budget, sleep
        self.notes: list[str] = []

    def ask[T: BaseModel](self, prompt: str, *, system: str, schema: type[T], keep: int = 0) -> T:
        def send(client: LLMClient) -> T:
            self.budget.check_ai(system + json.dumps(schema.model_json_schema()) + prompt, keep)
            try:
                reply = client.generate(prompt, system=system, schema=schema)
            except BadReply as error:
                self.budget.count(error.requests, error.tokens)
                raise
            self.budget.use_ai(reply)
            return reply.parsed

        try:
            try:
                return send(self.main)
            except Unavailable as busy:
                self._sleep(WAIT_S)
                try:
                    return send(self.main)
                except LimitReached:
                    if self.backup is None:  # the service is the cause, so a scored run pauses
                        raise busy from None
                    raise
        except (QuotaExceeded, Unavailable) as error:
            if self.backup is None:
                raise
            self.notes.append(f"{error} The backup model was used.")
            return send(self.backup)
