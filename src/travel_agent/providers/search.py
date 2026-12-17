"""Web search through Tavily."""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from tavily import TavilyClient
from tavily.errors import ForbiddenError, UsageLimitExceededError

from travel_agent.providers.llm import ProviderError, QuotaExceeded


class WebResult(BaseModel):
    url: str
    title: str
    content: str
    fetched_at: datetime


def search_web(
    api_key: str,
    query: str,
    *,
    include_domains: Sequence[str] = (),
    max_results: int = 5,
    client: Any = None,
) -> list[WebResult]:
    client = client or TavilyClient(api_key=api_key)
    options: dict[str, Any] = {"max_results": max_results}
    if include_domains:
        options["include_domains"] = list(include_domains)
    try:
        reply = client.search(query, **options)
    except (UsageLimitExceededError, ForbiddenError):  # a spent plan is sent as "forbidden"
        raise QuotaExceeded("tavily") from None
    except Exception as error:
        raise ProviderError(f"tavily search failed ({type(error).__name__}).") from None
    now = datetime.now(UTC)
    return [
        WebResult(
            url=item["url"],
            title=item.get("title") or "",
            content=item.get("content") or "",
            fetched_at=now,
        )
        for item in reply.get("results", [])
    ]
