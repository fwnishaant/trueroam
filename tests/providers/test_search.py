import pytest
from tavily.errors import ForbiddenError, UsageLimitExceededError

from travel_agent.providers.llm import ProviderError, QuotaExceeded
from travel_agent.providers.search import search_web


class FakeTavily:
    def __init__(self, reply):
        self.reply, self.asked = reply, None

    def search(self, query, **options):
        self.asked = (query, options)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_returns_results_with_the_time_they_were_fetched():
    fake = FakeTavily({"results": [{"url": "https://a.test", "title": "A", "content": "Text"}]})
    [result] = search_web("k", "visa", include_domains=["a.test"], max_results=3, client=fake)
    assert (result.url, result.title, result.content) == ("https://a.test", "A", "Text")
    assert result.fetched_at.tzinfo is not None
    assert fake.asked == ("visa", {"include_domains": ["a.test"], "max_results": 3})


def test_errors_do_not_reveal_the_key():
    with pytest.raises(ProviderError) as e:
        search_web("tvly-secret", "x", client=FakeTavily(RuntimeError("bad key tvly-secret")))
    assert "tvly-secret" not in str(e.value)


@pytest.mark.parametrize("error", [UsageLimitExceededError, ForbiddenError])
def test_tavily_limit_is_a_quota_error(error):
    with pytest.raises(QuotaExceeded) as e:
        search_web("k", "x", client=FakeTavily(error("plan limit")))
    assert e.value.provider == "tavily"
