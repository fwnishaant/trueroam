import pytest
from pydantic import BaseModel

from travel_agent.agent.budget import Budget, Caller, LimitReached, Limits
from travel_agent.providers.llm import BadReply, LLMReply, QuotaExceeded, Unavailable


class City(BaseModel):
    city: str


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def reply(tokens=15, requests=1):
    return LLMReply(
        text="x", parsed=City(city="Kyoto"), provider="fake", model="m",
        input_tokens=tokens, output_tokens=0, latency_ms=1, requests=requests,
    )  # fmt: skip


class FakeClient:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), 0

    def generate(self, prompt, *, system="", schema=None):
        self.calls += 1
        result = self.replies.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def caller(main, backup=None, budget=None):
    waits = []
    return Caller(main, backup, budget or Budget(Limits()), sleep=waits.append), waits


def test_each_limit_stops_the_next_call():
    calls = Budget(Limits(ai_calls=1))
    calls.use_ai(reply())
    with pytest.raises(LimitReached, match="AI calls"):
        calls.check_ai("x")

    tokens = Budget(Limits(tokens=100))
    tokens.check_ai("x" * 300)
    tokens.use_ai(reply(tokens=1))
    with pytest.raises(LimitReached, match="tokens"):
        tokens.check_ai("x" * 300)

    web = Budget(Limits(web_searches=1))
    web.use_web()
    with pytest.raises(LimitReached, match="web searches"):
        web.use_web()
    assert web.web_searches == 1

    clock = Clock()
    timed = Budget(Limits(seconds=120), clock)
    timed.check_ai("x")
    clock.now = 120
    with pytest.raises(LimitReached, match="seconds"):
        timed.check_ai("x")
    with pytest.raises(LimitReached, match="seconds"):
        timed.use_web()


def test_a_repeated_bad_reply_counts_twice():
    budget = Budget(Limits())
    budget.use_ai(reply(requests=2))
    assert budget.ai_calls == 2


def test_two_unusable_replies_still_count():
    budget = Budget(Limits())
    ask, _ = caller(FakeClient(BadReply("bad", requests=2, tokens=30)), FakeClient(), budget)
    with pytest.raises(BadReply):
        ask.ask("x", system="", schema=City)
    assert (budget.ai_calls, budget.tokens) == (2, 30)


def test_one_call_is_kept_for_the_writer():
    budget = Budget(Limits())
    for _ in range(7):
        budget.use_ai(reply())
    with pytest.raises(LimitReached):
        budget.check_ai("x", keep=1)
    budget.check_ai("x")


def test_tokens_and_time_are_kept_for_the_writer_too():
    spent = Budget(Limits())
    spent.use_ai(reply(tokens=32_000))
    with pytest.raises(LimitReached, match="tokens"):
        spent.check_ai("x", keep=1)
    spent.check_ai("x")

    clock = Clock()
    late = Budget(Limits(), clock)
    clock.now = 100
    with pytest.raises(LimitReached, match="seconds"):
        late.check_ai("x", keep=1)
    late.check_ai("x")


def test_busy_waits_once_then_uses_the_backup():
    main, backup = FakeClient(Unavailable("busy"), Unavailable("busy")), FakeClient(reply())
    ask, waits = caller(main, backup)
    assert ask.ask("x", system="", schema=City).city == "Kyoto"
    assert (main.calls, backup.calls, waits) == (2, 1, [5])
    assert "backup" in ask.notes[0]


def test_quota_uses_the_backup_at_once():
    main, backup = FakeClient(QuotaExceeded("gemini")), FakeClient(reply())
    ask, waits = caller(main, backup)
    assert ask.ask("x", system="", schema=City).city == "Kyoto"
    assert (main.calls, backup.calls, waits) == (1, 1, [])


@pytest.mark.parametrize("error", [QuotaExceeded("gemini"), Unavailable("busy")])
def test_without_a_backup_the_error_is_raised(error):
    ask, _ = caller(FakeClient(error, error))
    with pytest.raises(type(error)):
        ask.ask("x", system="", schema=City)


def test_nothing_is_sent_after_a_limit():
    main = FakeClient(reply())
    ask, _ = caller(main, budget=Budget(Limits(ai_calls=0)))
    with pytest.raises(LimitReached):
        ask.ask("x", system="", schema=City)
    assert main.calls == 0


def test_the_rules_count_towards_the_token_estimate():
    ask, _ = caller(FakeClient(reply()), budget=Budget(Limits(tokens=100)))
    with pytest.raises(LimitReached, match="tokens"):
        ask.ask("x", system="r" * 600, schema=City)


def test_a_busy_service_is_reported_even_when_time_runs_out():
    clock = Clock()
    budget = Budget(Limits(), clock)

    class Slow:
        def generate(self, *args, **kwargs):
            clock.now += 100
            raise Unavailable("busy")

    with pytest.raises(Unavailable):  # a scored run then pauses
        caller(Slow(), budget=budget)[0].ask("x", system="", schema=City, keep=1)
