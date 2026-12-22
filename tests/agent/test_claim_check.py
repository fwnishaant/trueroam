import pytest

from travel_agent.agent.budget import Budget, Caller, Limits
from travel_agent.agent.check import CHECK_TOKENS, Verdicts, check_claims
from travel_agent.agent.write import Claim
from travel_agent.providers.llm import LLMReply, QuotaExceeded
from travel_agent.retrieval.lookup import Evidence


def page(text="Kinkaku-ji costs ¥500."):
    return Evidence(kind="guide", title="Kyoto > See", text=text, source_url="https://g",
                    as_of=None)  # fmt: skip


def claim(*ids, text="Kinkaku-ji costs ¥500."):
    return Claim(text=text, evidence_ids=list(ids), topic="price")


def verdicts(*items):
    return Verdicts(verdicts=[{"claim": n, "label": label, "reason": reason, **more}
                              for n, label, reason, *rest in items
                              for more in [rest[0] if rest else {}]])  # fmt: skip


class FakeClient:
    model = "checker"

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, prompt, *, system="", schema=None):
        self.prompts.append(prompt)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return LLMReply(text="x", parsed=reply, provider="groq", model="checker",
                        input_tokens=50, output_tokens=5, latency_ms=1)  # fmt: skip


def run(client, claims, evidence, sleep=lambda s: None):
    caller = Caller(client, None, Budget(Limits()), sleep)
    return check_claims("How much?", claims, evidence, caller, sleep)


def test_supported_claims_stay_and_unverified_ones_are_removed():
    client = FakeClient(verdicts((1, "supported", "stated"), (2, "unverified", "about Nara")))
    kept, removed = run(client, [claim(1), claim(2)], {1: page(), 2: page("Nara")})
    assert [c.evidence_ids for c in kept] == [[1]] and kept[0].label == "supported"
    assert removed[0].claim.evidence_ids == [2] and removed[0].reason == "about Nara"


def test_a_disputed_claim_stays_with_the_other_source():
    item = (1, "disputed", "[3] gives ¥600", {"other_ids": [3, 9]})
    kept, _ = run(FakeClient(verdicts(item)), [claim(1, 3)], {1: page(), 3: page("¥600")})
    assert kept[0].label == "disputed" and kept[0].other_ids == [3]


def test_a_claim_the_checker_skipped_or_repeated_is_unverified():
    reply = verdicts((1, "supported", "ok"), (1, "unverified", "no"), (7, "supported", "?"))
    kept, removed = run(FakeClient(reply), [claim(1), claim(1)], {1: page()})
    assert kept == [] and [r.reason for r in removed] == [
        "The checker gave two different verdicts.",
        "The checker gave no verdict.",
    ]


def test_the_same_verdict_twice_keeps_the_claim():
    reply = verdicts((1, "supported", "ok"), (1, "supported", "again"))
    kept, _ = run(FakeClient(reply), [claim(1)], {1: page()})
    assert len(kept) == 1


def test_the_other_source_must_be_evidence_the_checker_saw():
    item = (1, "disputed", "[2] differs", {"other_ids": [2]})
    kept, _ = run(FakeClient(verdicts(item)), [claim(1)], {1: page(), 2: page("¥600")})
    assert kept[0].other_ids == []  # [2] was not shown, so it cannot be the other side


def test_japanese_text_counts_as_more_tokens():
    japanese = {1: page("金閣寺" * (CHECK_TOKENS // 2))}  # few letters, many tokens
    _, removed = run(FakeClient(), [claim(1)], japanese)
    assert removed[0].reason == "Too much evidence to check."


def test_the_checker_sees_only_the_cited_evidence():
    client = FakeClient(verdicts((1, "supported", "ok")))
    run(client, [claim(1)], {1: page(), 2: page("Nara deer park")})
    assert "[1]" in client.prompts[0] and "[2]" not in client.prompts[0]


def test_big_evidence_is_checked_in_several_requests():
    big = {i: page("x" * (CHECK_TOKENS * 2)) for i in (1, 2, 3)}  # about half the limit each
    huge = {4: page("x" * (CHECK_TOKENS * 5))}
    replies = [verdicts((n, "supported", "ok")) for n in (1, 2, 3)]
    client = FakeClient(*replies)
    kept, removed = run(client, [claim(1), claim(2), claim(3), claim(4)], big | huge)
    assert len(client.prompts) == 3 and len(kept) == 3
    assert removed[0].reason == "Too much evidence to check."


def test_a_minute_limit_is_waited_out_once():
    waits = []
    client = FakeClient(QuotaExceeded("groq", 1), verdicts((1, "supported", "ok")))
    kept, _ = run(client, [claim(1)], {1: page()}, sleep=waits.append)
    assert kept and waits == [60]  # Groq says 1 s, but its token limit counts the whole minute


def test_a_minute_wait_that_would_pass_the_time_limit_is_not_made():
    waits, clock = [], iter([0, 70, 70, 70]).__next__
    caller = Caller(
        FakeClient(QuotaExceeded("groq", 1)), None, Budget(Limits(), clock), waits.append
    )
    with pytest.raises(QuotaExceeded):  # a scored run pauses, instead of a wrong decline
        check_claims("How much?", [claim(1)], {1: page()}, caller, waits.append)
    assert waits == []


def test_a_day_limit_is_not_waited_out():
    client = FakeClient(QuotaExceeded("groq", 3600))
    with pytest.raises(QuotaExceeded):
        run(client, [claim(1)], {1: page()})


def test_a_check_request_leaves_room_for_the_reply_inside_groqs_8000_tokens():
    from travel_agent.agent.check import GROQ_MINUTE_TOKENS, REPLY_ROOM

    assert CHECK_TOKENS + REPLY_ROOM <= GROQ_MINUTE_TOKENS  # a bigger request is refused (413)


def test_many_claims_are_split_so_the_whole_request_fits():
    from travel_agent.agent.check import SYSTEM

    long = "Kinkaku-ji costs ¥500 " + "and is worth seeing " * 15  # about 80 tokens a claim
    claims = [claim(1, text=f"{n}. {long}") for n in range(80)]
    client = FakeClient(*[verdicts(*((n, "supported", "ok") for n in range(1, 81)))] * 20)
    run(client, claims, {1: page()})
    assert len(client.prompts) > 1
    assert all((len(SYSTEM) + len(p)) / 4 <= CHECK_TOKENS for p in client.prompts)


def test_a_request_holds_few_enough_claims_for_the_reply_to_fit():
    from travel_agent.agent.check import CLAIMS_PER_CHECK, REPLY_ROOM
    from travel_agent.providers.llm import GROQ_REPLY_TOKENS

    assert REPLY_ROOM == GROQ_REPLY_TOKENS
    claims = [claim(1, text=f"Kinkaku-ji costs ¥500, fact {n}.") for n in range(25)]
    client = FakeClient(*[verdicts(*((n, "supported", "ok") for n in range(1, 26)))] * 5)
    kept, _ = run(client, claims, {1: page()})
    sizes = [p.split("Claims:\n")[1].count("\n") + 1 for p in client.prompts]
    assert max(sizes) <= CLAIMS_PER_CHECK and sum(sizes) == 25 and len(kept) == 25


def test_the_size_estimate_is_no_lower_than_the_budgets():
    # Text full of numbers and web addresses can take about 3.3 letters a token.
    from travel_agent.agent.check import _size

    assert _size("x" * 3000) - _size("") >= 1000


def test_several_values_of_one_country_fact_are_not_a_dispute():
    def plug(value):
        return Evidence(kind="fact", title="Japan: plug type", text=f"Japan plug type: {value}",
                        source_url="https://w", as_of=None)  # fmt: skip

    evidence = {1: plug("NEMA 1-15"), 2: plug("NEMA 5-15"), 3: page("Japan uses Europlug.")}
    claims = [claim(1, text="Japan uses NEMA 1-15."), claim(2, 3, text="Japan uses NEMA 5-15.")]
    reply = verdicts(
        (1, "disputed", "[2] differs", {"other_ids": [2]}),
        (2, "disputed", "[1] and [3] differ", {"other_ids": [1, 3]}),
    )
    kept, _ = run(FakeClient(reply), claims, evidence)
    assert [(c.label, c.other_ids) for c in kept] == [("supported", []), ("disputed", [3])]
