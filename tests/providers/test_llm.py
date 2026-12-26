import json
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
    CloudflareClient,
    GeminiClient,
    GroqClient,
    ProviderError,
    QuotaExceeded,
    RawReply,
    StructuredClient,
    TwoHosts,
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


def test_percent_codes_of_letters_in_a_reply_become_the_letters():
    client = Scripted('{"city": "%u00c1lvares, 100%, 5%u, %ud83d"}')
    assert client.generate("x", schema=City).parsed.city == "Álvares, 100%, 5%u, %ud83d"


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


def cloudflare(status=200, body=None, seen=None, error=None):
    def answer(request):
        if seen is not None:
            seen.append(request)
        if error:
            raise error
        return httpx.Response(status, json=body)

    client = CloudflareClient("account", "key-secret", "@cf/openai/gpt-oss-120b")
    client.client = httpx.Client(transport=httpx.MockTransport(answer))
    return client


def cloudflare_reply(text, finish="stop"):
    choice = {"message": {"content": text}, "finish_reason": finish}
    return {"choices": [choice], "usage": {"prompt_tokens": 10, "completion_tokens": 5}}


def test_cloudflare_gets_the_same_request_as_groq():
    seen, sent = [], {}
    client = cloudflare(body=cloudflare_reply('{"city": "Kyoto"}'), seen=seen)
    reply = client.generate("Where?", system="Be exact.", schema=City)
    assert (reply.parsed.city, reply.provider) == ("Kyoto", "cloudflare")
    assert (reply.input_tokens, reply.output_tokens) == (10, 5)

    completion = Fake(choices=[groq_choice('{"city": "Kyoto"}', "stop")], usage=None)
    spare = GroqClient("key", "@cf/openai/gpt-oss-120b")
    spare._create = lambda **o: sent.update(o) or Fake(headers={}, parse=lambda: completion)
    spare.generate("Where?", system="Be exact.", schema=City)
    assert json.loads(seen[0].content) == sent
    assert "/accounts/account/ai/v1/chat/completions" in str(seen[0].url)
    assert seen[0].headers["authorization"] == "Bearer key-secret"


def test_cloudflares_used_up_day_is_a_limit_and_a_full_data_centre_is_not():
    with pytest.raises(QuotaExceeded) as e:
        cloudflare(429, {"errors": [{"code": 3036, "message": "daily"}]}).generate("x")
    assert e.value.provider == "cloudflare" and 0 < e.value.retry_after_s <= 86_400
    with pytest.raises(Unavailable):
        cloudflare(429, {"errors": [{"code": 3040, "message": "full"}]}).generate("x")
    with pytest.raises(QuotaExceeded):  # an unknown 429 pauses the run
        cloudflare(429, {"errors": []}).generate("x")


def test_cloudflare_failures_never_show_the_key():
    for client, kind in (
        (cloudflare(503, {}), Unavailable),
        (cloudflare(error=httpx.ReadTimeout("key-secret")), Unavailable),
        (cloudflare(error=httpx.ConnectError("key-secret")), Unavailable),
        (cloudflare(403, {"errors": [{"message": "key-secret"}]}), ProviderError),
        (cloudflare(200, {"result": "key-secret"}), ProviderError),
    ):
        with pytest.raises(kind) as e:
            client.generate("x")
        assert "key-secret" not in str(e.value)
    with pytest.raises(BadReply):
        cloudflare(body=cloudflare_reply("The fee is 1", "length")).generate("x")


class Host:
    """One service that gives a reply or an error."""

    model = "gpt-oss-120b"

    def __init__(self, provider, gives):
        self.provider, self.gives, self.calls = provider, gives, 0

    def generate(self, prompt, *, system="", schema=None):
        self.calls += 1
        if isinstance(self.gives, Exception):
            raise self.gives
        return self.gives


@pytest.mark.parametrize("busy", [QuotaExceeded("groq", 7), Unavailable("groq is out")])
def test_the_second_host_answers_when_the_first_is_at_its_limit_or_out(busy):
    first, second = Host("groq", busy), Host("cloudflare", "checked")
    both = TwoHosts(first, second)
    assert both.generate("x") == "checked"
    assert (both.provider, both.model) == ("groq+cloudflare", "gpt-oss-120b")
    first.gives = "checked by groq"
    assert both.generate("x") == "checked by groq" and second.calls == 1


@pytest.mark.parametrize("also", [QuotaExceeded("cloudflare", 60_000), Unavailable("full")])
def test_when_both_hosts_are_out_the_first_one_says_how_long_to_wait(also):
    both = TwoHosts(Host("groq", QuotaExceeded("groq", 7)), Host("cloudflare", also))
    with pytest.raises(QuotaExceeded) as e:
        both.generate("x")
    assert (e.value.provider, e.value.retry_after_s) == ("groq", 7)


def test_other_failures_are_not_hidden_by_the_second_host():
    both = TwoHosts(Host("groq", BadReply("twice")), Host("cloudflare", "checked"))
    with pytest.raises(BadReply):
        both.generate("x")
    assert both.second.calls == 0


def test_two_hosts_always_run_the_same_model():
    other = Host("cloudflare", "checked")
    other.model = "qwen"
    with pytest.raises(ValueError, match="same model"):
        TwoHosts(Host("groq", "checked"), other)
