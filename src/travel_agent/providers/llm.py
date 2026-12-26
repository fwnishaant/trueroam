"""Gemini, Groq and Cloudflare behind one interface."""

import html
import json
import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

import groq
import httpx
import httpx2  # what Google's library uses now
from google import genai
from google.genai import errors as gemini_errors
from google.genai import types as gemini_types
from pydantic import BaseModel, SerializeAsAny


class ProviderError(Exception):
    """An outside service failed. The message never includes keys or raw replies."""


class QuotaExceeded(ProviderError):
    def __init__(self, provider: str, retry_after_s: float | None = None):
        wait = f" Try again in {retry_after_s:.0f} seconds." if retry_after_s else ""
        super().__init__(f"{provider} free limit reached.{wait}")
        self.provider = provider
        self.retry_after_s = retry_after_s


class Unavailable(ProviderError):
    """The service is busy or broken for now, so the same request may work later."""


TEMPORARY = {500, 502, 503, 504}
TIMEOUT_S = 60


class BadReply(ProviderError):
    """The model's reply was empty or did not match the requested format, twice."""

    def __init__(self, message: str, requests: int = 2, tokens: int = 0):
        super().__init__(message)
        self.requests, self.tokens = requests, tokens


class LLMReply(BaseModel):
    text: str
    parsed: SerializeAsAny[BaseModel] | None = None
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    requests: int = 1  # 2 when the first reply was unusable


class LLMClient(Protocol):
    def generate(
        self, prompt: str, *, system: str = "", schema: type[BaseModel] | None = None
    ) -> LLMReply: ...


@dataclass
class RawReply:
    text: str
    input_tokens: int
    output_tokens: int
    complete: bool = True  # False when the model stopped before finishing


class StructuredClient:
    """Shared behaviour: check the reply, and retry once if it is unusable."""

    provider = ""

    def __init__(self, model: str):
        self.model = model

    def _send(self, prompt: str, system: str, schema: type[BaseModel] | None) -> RawReply:
        raise NotImplementedError

    def generate(
        self, prompt: str, *, system: str = "", schema: type[BaseModel] | None = None
    ) -> LLMReply:
        started, tokens_in, tokens_out = time.perf_counter(), 0, 0
        for requests in (1, 2):
            raw = self._send(prompt, system, schema)
            tokens_in += raw.input_tokens
            tokens_out += raw.output_tokens
            try:
                parsed = schema.model_validate(_signs(json.loads(raw.text))) if schema else None
            except ValueError:  # not JSON, not in the schema, or with broken characters
                continue
            if not raw.complete or not raw.text.strip():
                continue
            return LLMReply(
                text=raw.text,
                parsed=parsed,
                provider=self.provider,
                model=self.model,
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                latency_ms=round((time.perf_counter() - started) * 1000),
                requests=requests,
            )
        raise BadReply(
            f"{self.provider} {self.model} gave an unusable reply twice.",
            tokens=tokens_in + tokens_out,
        )


# Gemini can also lose a sign: a control character instead of a dash made "3,0006,000".
_BROKEN = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_PERCENT_CODE = re.compile(r"%u(?!d[89a-f])([0-9a-f]{4})", re.IGNORECASE)  # not half a character


def _signs(value: Any) -> Any:
    """Gemini sometimes writes &pound; for £ and %u00e9 for é, which no rule or search knows."""
    if isinstance(value, str):
        value = _PERCENT_CODE.sub(lambda code: chr(int(code[1], 16)), value)
        if _BROKEN.search(value):
            raise ValueError("It has broken characters.")
        return re.sub(r"&#?\w+;", lambda code: html.unescape(code[0]), value)
    if isinstance(value, list):
        return [_signs(v) for v in value]
    if isinstance(value, dict):
        return {k: _signs(v) for k, v in value.items()}
    return value


class GeminiClient(StructuredClient):
    provider = "gemini"

    def __init__(self, api_key: str, model: str):
        super().__init__(model)
        self.client = genai.Client(
            api_key=api_key, http_options=gemini_types.HttpOptions(timeout=TIMEOUT_S * 1000)
        )
        self._create = self.client.models.generate_content

    def _send(self, prompt: str, system: str, schema: type[BaseModel] | None) -> RawReply:
        config = gemini_types.GenerateContentConfig(
            temperature=0, system_instruction=system or None
        )
        if schema:
            config.response_mime_type = "application/json"
            config.response_json_schema = schema.model_json_schema()
        try:
            response = self._create(model=self.model, contents=prompt, config=config)
            usage = response.usage_metadata or gemini_types.GenerateContentResponseUsageMetadata()
            return RawReply(
                response.text or "",
                usage.prompt_token_count or 0,
                (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0),
                complete=response.candidates[0].finish_reason == gemini_types.FinishReason.STOP,
            )
        except gemini_errors.APIError as error:
            if error.code == 429:
                raise QuotaExceeded(self.provider, _gemini_wait(error.details)) from None
            kind = Unavailable if error.code in TEMPORARY else ProviderError
            raise kind(f"gemini request failed (status {error.code}).") from None
        except (httpx.TimeoutException, httpx2.TimeoutException):
            raise Unavailable("gemini did not answer in time.") from None
        except (httpx.TransportError, httpx2.TransportError) as error:
            raise Unavailable(f"gemini request failed ({type(error).__name__}).") from None
        except Exception as error:
            raise ProviderError(f"gemini request failed ({type(error).__name__}).") from None


def _gemini_wait(details: Any) -> float | None:
    """Find the suggested wait, such as {"retryDelay": "31s"}, inside the error details."""
    items = [details]
    while items:
        item = items.pop()
        if isinstance(item, dict):
            delay = item.get("retryDelay")
            if isinstance(delay, str) and delay.endswith("s"):
                try:
                    return float(delay[:-1])
                except ValueError:
                    return None
            items.extend(item.values())
        elif isinstance(item, list):
            items.extend(item)
    return None


# Groq counts a request as its prompt plus the reply it may give, so the reply is capped.
GROQ_REPLY_TOKENS = 2_000


def _chat(prompt: str, system: str, schema: type[BaseModel] | None) -> dict[str, Any]:
    """The request in the form that Groq and Cloudflare share, so a model is asked the same."""
    options: dict[str, Any] = {"temperature": 0, "max_completion_tokens": GROQ_REPLY_TOKENS}
    if schema:
        rules = json.dumps(schema.model_json_schema())
        system = f"{system}\nReply only with JSON that matches this schema:\n{rules}".strip()
        options["response_format"] = {"type": "json_object"}
    messages = [{"role": "system", "content": system}] if system else []
    return {"messages": [*messages, {"role": "user", "content": prompt}], **options}


class GroqClient(StructuredClient):
    provider = "groq"

    def __init__(self, api_key: str, model: str):
        super().__init__(model)
        self.client = groq.Groq(api_key=api_key, max_retries=0, timeout=TIMEOUT_S)
        self._create = self.client.chat.completions.with_raw_response.create
        self.limits: dict[str, str] = {}

    def _send(self, prompt: str, system: str, schema: type[BaseModel] | None) -> RawReply:
        try:
            raw = self._create(model=self.model, **_chat(prompt, system, schema))
            self.limits = {
                k: v for k, v in raw.headers.items() if k.startswith("x-ratelimit-limit")
            }
            completion = raw.parse()
            choice, usage = completion.choices[0], completion.usage
            return RawReply(
                choice.message.content or "",
                usage.prompt_tokens if usage else 0,
                usage.completion_tokens if usage else 0,
                complete=choice.finish_reason == "stop",
            )
        except groq.RateLimitError as error:
            wait = error.response.headers.get("retry-after")
            seconds = float(wait) if wait and wait.replace(".", "", 1).isdigit() else None
            raise QuotaExceeded(self.provider, seconds) from None
        except groq.APIStatusError as error:
            if "json_validate_failed" in str(error.body):
                return RawReply("", 0, 0)  # unusable reply: the shared retry handles it
            kind = Unavailable if error.status_code in TEMPORARY else ProviderError
            raise kind(f"groq request failed (status {error.status_code}).") from None
        except groq.APITimeoutError:
            raise Unavailable("groq did not answer in time.") from None
        except groq.APIConnectionError:
            raise Unavailable("groq could not be reached.") from None
        except Exception as error:
            raise ProviderError(f"groq request failed ({type(error).__name__}).") from None


DAY_USED_UP, NO_CAPACITY = 3036, 3040  # Cloudflare's own codes, both sent with status 429


class CloudflareClient(StructuredClient):
    """Workers AI. Its free plan stops at the daily limit (00:00 UTC) and never charges."""

    provider = "cloudflare"

    def __init__(self, account_id: str, api_token: str, model: str):
        super().__init__(model)
        self.url = (
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1/chat/completions"
        )
        self.headers = {"Authorization": f"Bearer {api_token}"}
        self.client = httpx.Client(timeout=TIMEOUT_S)

    def _send(self, prompt: str, system: str, schema: type[BaseModel] | None) -> RawReply:
        body = {"model": self.model, **_chat(prompt, system, schema)}
        try:
            response = self.client.post(self.url, headers=self.headers, json=body)
        except httpx.TimeoutException:
            raise Unavailable("cloudflare did not answer in time.") from None
        except httpx.TransportError:
            raise Unavailable("cloudflare could not be reached.") from None
        status = response.status_code
        if status == 429:
            if f'"code":{NO_CAPACITY}' in re.sub(r"\s", "", response.text):
                raise Unavailable("cloudflare is full for now (status 429).")
            raise QuotaExceeded(self.provider, _until_midnight(response.text))
        if status != 200:
            kind = Unavailable if status in TEMPORARY else ProviderError
            raise kind(f"cloudflare request failed (status {status}).")
        try:
            reply = response.json()
            choice, usage = reply["choices"][0], reply.get("usage") or {}
            return RawReply(
                choice["message"]["content"] or "",
                usage.get("prompt_tokens", 0),
                usage.get("completion_tokens", 0),
                complete=choice["finish_reason"] == "stop",
            )
        except Exception as error:
            raise ProviderError(f"cloudflare request failed ({type(error).__name__}).") from None


def _until_midnight(error: str) -> float | None:
    """The seconds until the daily limit starts again, when that is the limit that was reached."""
    if f'"code":{DAY_USED_UP}' not in re.sub(r"\s", "", error):
        return None
    now = datetime.now(UTC)
    return 86_400 - (now.hour * 3600 + now.minute * 60 + now.second)


class TwoHosts:
    """One model on two services. The second is asked while the first is at its limit or out."""

    def __init__(self, first: LLMClient, second: LLMClient):
        # Cloudflare writes "@cf/openai/gpt-oss-120b" for Groq's "openai/gpt-oss-120b".
        if first.model.split("/")[-1] != second.model.split("/")[-1]:
            raise ValueError("Both services must run the same model.")
        self.first, self.second, self.model = first, second, first.model
        self.provider = f"{first.provider}+{second.provider}"

    def generate(
        self, prompt: str, *, system: str = "", schema: type[BaseModel] | None = None
    ) -> LLMReply:
        try:
            return self.first.generate(prompt, system=system, schema=schema)
        except (QuotaExceeded, Unavailable) as busy:
            try:
                return self.second.generate(prompt, system=system, schema=schema)
            except (QuotaExceeded, Unavailable):
                raise busy from None  # so the caller waits or pauses as for the first alone
