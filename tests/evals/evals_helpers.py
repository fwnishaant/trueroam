from travel_agent.baseline import BaselineAnswer, BaselineReply


def as_answer(text: str) -> BaselineAnswer:
    return BaselineAnswer(
        question="",
        reply=BaselineReply(answer=text, citations=[], declined=False),
        evidence=[],
        web_failed=False,
        model="m",
        tokens=0,
        latency_ms=0,
    )
