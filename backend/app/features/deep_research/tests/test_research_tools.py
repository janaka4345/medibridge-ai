"""Hardened tavily_search seam — no live network; fake client injected."""

from app.features.deep_research.agent.research.tools import (
    SEARCH_CONTENT_TOO_LARGE,
    SEARCH_FAILED,
    SEARCH_TIMEOUT,
    ThinkTool,
    build_tavily_search_tool,
)


class FakeTavilyClient:
    def __init__(self, *, response=None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.calls: list[dict] = []

    def search(self, **params):
        self.calls.append(params)
        if self.error is not None:
            raise self.error
        return self.response


def test_tavily_search_returns_sources_with_metadata() -> None:
    client = FakeTavilyClient(
        response={
            "results": [
                {
                    "title": "LFP growth",
                    "url": "https://example.com/lfp",
                    "content": "LFP share rose in Europe.",
                    "score": 0.9,
                }
            ]
        }
    )
    tool = build_tavily_search_tool(client=client, timeout_seconds=5, max_content_chars=500)
    out = tool.invoke({"query": "EU LFP adoption"})

    assert client.calls and client.calls[0]["query"] == "EU LFP adoption"
    assert isinstance(out, dict)
    assert out["results"][0]["url"] == "https://example.com/lfp"
    assert out["results"][0]["title"] == "LFP growth"
    assert "LFP share" in out["results"][0]["content"]


def test_tavily_search_timeout_returns_deterministic_error() -> None:
    client = FakeTavilyClient(error=TimeoutError("slow"))
    tool = build_tavily_search_tool(client=client, timeout_seconds=1, max_content_chars=100)
    out = tool.invoke({"query": "anything"})
    assert out == {"error": SEARCH_TIMEOUT}


def test_tavily_search_generic_failure_returns_deterministic_error() -> None:
    client = FakeTavilyClient(error=RuntimeError("boom"))
    tool = build_tavily_search_tool(client=client, timeout_seconds=1, max_content_chars=100)
    out = tool.invoke({"query": "anything"})
    assert out == {"error": SEARCH_FAILED}


def test_tavily_search_truncates_oversized_content() -> None:
    huge = "x" * 10_000
    client = FakeTavilyClient(
        response={
            "results": [
                {
                    "title": "Big",
                    "url": "https://example.com/big",
                    "content": huge,
                }
            ]
        }
    )
    tool = build_tavily_search_tool(client=client, timeout_seconds=5, max_content_chars=50)
    out = tool.invoke({"query": "big page"})
    assert len(out["results"][0]["content"]) <= 50
    assert out["results"][0].get("truncated") is True
    # Deterministic marker when truncated
    assert SEARCH_CONTENT_TOO_LARGE in out.get("warnings", [])


def test_think_tool_echoes_reflection() -> None:
    tool = ThinkTool
    out = tool.invoke({"reflection": "Need more sources on LFP vs NMC."})
    assert "LFP vs NMC" in out
