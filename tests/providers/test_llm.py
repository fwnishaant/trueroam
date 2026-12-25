from types import SimpleNamespace as Fake

import groq
import httpx
import httpx2
import pytest
from google.genai import errors as gemini_errors
from groq import BadRequestError, InternalServerError, RateLimitError
from pydantic import BaseModel

from travel_agent.providers.llm import (
    BadReply,
    GeminiClient,
    GroqClient,
    ProviderError,
    QuotaExceeded,
    RawReply,
    StructuredClient,
    Unavailable,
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


def test_html_codes_in_a_reply_become_their_signs():
    client = Scripted('{"city": "S&atilde;o Paulo, &pound;20, V&A &quot;x&quot;"}')
    assert client.generate("x", schema=City).parsed.city == 'São Paulo, £20, V&A "x"'


def test_a_web_address_in_a_reply_is_not_changed():
    client = Scripted('{"city": "https://x.org/?a=1&copy=2"}')
    assert client.generate("x", schema=City).parsed.city == "https://x.org/?a=1&copy=2"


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


def gemini_replying(text, finish, usage=True):
    counts = Fake(prompt_token_count=1, candidates_token_count=1, thoughts_token_count=0)
    reply = Fake(
        text=text,
        candidates=[Fake(finish_reason=finish)],
        usage_metadata=counts if usage else None,
    )
    client = GeminiClient("key", "m")
    client._create = lambda **_: reply
    return client


def groq_replying(*choices):
    completion = Fake(choices=list(choices), usage=None)
    client = GroqClient("key", "m")
    client._create = lambda **_: Fake(headers={}, parse=lambda: completion)
    return client


def groq_choice(text, finish):
    return Fake(message=Fake(content=text), finish_reason=finish)


def test_complete_replies_are_accepted():
    assert gemini_replying("ok", "STOP").generate("x").text == "ok"
    assert gemini_replying("ok", "STOP", usage=False).generate("x").input_tokens == 0
    assert groq_replying(groq_choice("ok", "stop")).generate("x").text == "ok"


def test_cut_off_replies_are_never_accepted():
    with pytest.raises(BadReply):
        gemini_replying("The fee is 1", "MAX_TOKENS").generate("x")
    with pytest.raises(BadReply):
        groq_replying(groq_choice("The fee is 1", "length")).generate("x")


def test_unreadable_replies_become_provider_errors():
    with pytest.raises(ProviderError):
        groq_replying().generate("x")
    response = httpx.Response(400, request=httpx.Request("POST", "https://x.test"))
    client = GroqClient("key", "m")
    client._create = raising(BadRequestError("no", response=response, body={"error": "text"}))
    with pytest.raises(ProviderError, match="400"):
        client.generate("x")


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_busy_or_broken_service_is_unavailable(status):
    gemini = GeminiClient("key", "m")
    gemini._create = raising(gemini_errors.ServerError(status, {"error": {"code": status}}))
    response = httpx.Response(status, request=httpx.Request("POST", "https://x.test"))
    groq = GroqClient("key", "m")
    groq._create = raising(InternalServerError("busy", response=response, body=None))
    for client in (gemini, groq):
        with pytest.raises(Unavailable, match=str(status)):
            client.generate("hi")


def test_requests_time_out_after_a_minute():
    assert GeminiClient("key", "m").client._api_client._http_options.timeout == 60_000
    assert GroqClient("key", "m").client.timeout == 60


def test_a_timeout_is_unavailable_so_it_can_be_tried_again():
    request = httpx.Request("POST", "https://x.test")
    gemini, spare = GeminiClient("key", "m"), GroqClient("key", "m")
    gemini._create = raising(httpx.ReadTimeout("slow", request=request))
    spare._create = raising(groq.APITimeoutError(request=request))
    for client in (gemini, spare):
        with pytest.raises(Unavailable):
            client.generate("x")


def test_a_lost_connection_is_unavailable_so_it_can_be_tried_again():
    request = httpx.Request("POST", "https://x.test")
    gemini, spare = GeminiClient("key", "m"), GroqClient("key", "m")
    gemini._create = raising(httpx.ConnectError("lost", request=request))
    spare._create = raising(groq.APIConnectionError(request=request))
    for client in (gemini, spare):
        with pytest.raises(Unavailable):
            client.generate("x")


def test_replies_say_how_many_requests_they_used():
    assert Scripted("not json", '{"city": "Kyoto"}').generate("x", schema=City).requests == 2
    with pytest.raises(BadReply) as e:
        Scripted("bad", "bad").generate("x", schema=City)
    assert (e.value.requests, e.value.tokens) == (2, 30)


def test_groq_replies_are_capped_so_a_request_fits_its_minute_limit():
    # Groq counts a request as its prompt plus the reply it may give, against 8,000 a minute.
    from travel_agent.providers.llm import GROQ_REPLY_TOKENS

    sent = {}
    completion = Fake(choices=[groq_choice("ok", "stop")], usage=None)
    client = GroqClient("key", "m")
    client._create = lambda **options: (
        sent.update(options) or Fake(headers={}, parse=lambda: completion)
    )
    client.generate("x")
    assert sent["max_completion_tokens"] == GROQ_REPLY_TOKENS


@pytest.mark.parametrize("error", [httpx2.ReadTimeout("slow"), httpx2.ConnectError("no line")])
def test_a_network_failure_in_googles_own_library_can_be_tried_again(error):
    client = GeminiClient("key", "m")

    def create(**kwargs):
        raise error

    client._create = create
    with pytest.raises(Unavailable):
        client.generate("x")


def test_a_reply_with_broken_characters_is_asked_again():
    broken = '{"city": "39.8 \\u0084\\u0192C"}'
    client = Scripted(broken, '{"city": "39.8 °C"}')
    reply = client.generate("x", schema=City)
    assert reply.parsed.city == "39.8 °C" and reply.requests == 2
    assert Scripted('{"city": "a\\nb\\tc"}').generate("x", schema=City).requests == 1
