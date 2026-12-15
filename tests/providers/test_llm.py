import httpx
import pytest
from google.genai import errors as gemini_errors
from groq import RateLimitError
from pydantic import BaseModel

from travel_agent.providers.llm import (
    BadReply,
    GeminiClient,
    GroqClient,
    ProviderError,
    QuotaExceeded,
    RawReply,
    StructuredClient,
)


class City(BaseModel):
    city: str


class Scripted(StructuredClient):
    provider = "fake"

    def __init__(self, *replies):
        super().__init__("fake-model")
        self.replies, self.calls = list(replies), 0

    def _send(self, prompt, system, schema):
        self.calls += 1
        return RawReply(self.replies.pop(0), 10, 5)


def raising(error):
    def call(**_):
        raise error

    return call


def test_invalid_structured_reply_is_retried_once():
    client = Scripted("not json", '{"city": "Kyoto"}')
    reply = client.generate("x", schema=City)
    assert reply.parsed.city == "Kyoto"
    assert client.calls == 2
    assert (reply.input_tokens, reply.output_tokens) == (20, 10)  # both attempts count


def test_second_invalid_reply_raises():
    with pytest.raises(BadReply):
        Scripted("bad", "bad").generate("x", schema=City)


def test_empty_text_reply_is_not_accepted():
    with pytest.raises(BadReply):
        Scripted("", " ").generate("x")


def test_groq_rate_limit_becomes_quota_exceeded():
    response = httpx.Response(
        429, headers={"retry-after": "7"}, request=httpx.Request("POST", "https://x.test")
    )
    client = GroqClient("key", "m")
    client._create = raising(RateLimitError("limit", response=response, body=None))
    with pytest.raises(QuotaExceeded) as e:
        client.generate("hi")
    assert (e.value.provider, e.value.retry_after_s) == ("groq", 7)


def test_gemini_rate_limit_becomes_quota_exceeded():
    body = {"error": {"code": 429, "message": "quota", "details": [{"retryDelay": "31s"}]}}
    client = GeminiClient("key", "m")
    client._create = raising(gemini_errors.ClientError(429, body))
    with pytest.raises(QuotaExceeded) as e:
        client.generate("hi")
    assert (e.value.provider, e.value.retry_after_s) == ("gemini", 31)


def test_other_errors_do_not_reveal_details():
    body = {"error": {"code": 400, "message": "bad key AIza-secret"}}
    client = GeminiClient("AIza-secret", "m")
    client._create = raising(gemini_errors.ClientError(400, body))
    with pytest.raises(ProviderError) as e:
        client.generate("hi")
    assert "AIza-secret" not in str(e.value)
    assert "400" in str(e.value)
