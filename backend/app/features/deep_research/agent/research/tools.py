"""Hardened research tools: tavily_search + think_tool (no interrupt_on)."""

from __future__ import annotations

from typing import Annotated, Any, Callable

from langchain.tools import tool

SEARCH_TIMEOUT = "search_timeout"
SEARCH_FAILED = "search_failed"
SEARCH_CONTENT_TOO_LARGE = "content_truncated_to_max_size"

DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_MAX_CONTENT_CHARS = 4000
DEFAULT_MAX_RESULTS = 5


@tool
def think_tool(
    reflection: Annotated[
        str,
        "Short reflection on progress, gaps, or next search steps.",
    ],
) -> str:
    """Record a brief reflection while researching. Does not call the network."""
    return f"Reflection recorded: {reflection}"


# Public alias matching product naming in the issue.
ThinkTool = think_tool


def build_tavily_search_tool(
    *,
    client: Any | None = None,
    api_key: str | None = None,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    max_content_chars: int = DEFAULT_MAX_CONTENT_CHARS,
) -> Any:
    """Build hardened ``tavily_search`` tool with injectable client for tests."""
    search_client = client
    if search_client is None:
        if not api_key:
            raise ValueError("api_key is required when client is not injected")
        from tavily import TavilyClient

        search_client = TavilyClient(api_key=api_key)

    @tool
    def tavily_search(
        query: Annotated[str, "Natural-language web search query."],
        max_results: Annotated[int, "Maximum results (1-10)."] = DEFAULT_MAX_RESULTS,
    ) -> dict:
        """Search the web via Tavily. Prefer specific queries; inspect sources."""
        try:
            raw = _call_with_timeout(
                lambda: search_client.search(
                    query=query,
                    max_results=min(max(max_results, 1), 10),
                ),
                timeout_seconds=timeout_seconds,
            )
        except TimeoutError:
            return {"error": SEARCH_TIMEOUT}
        except (OSError, ConnectionError, ValueError, RuntimeError):
            return {"error": SEARCH_FAILED}

        results = []
        warnings: list[str] = []
        for item in raw.get("results") or []:
            content = str(item.get("content") or "")
            truncated = False
            if len(content) > max_content_chars:
                content = content[:max_content_chars]
                truncated = True
                if SEARCH_CONTENT_TOO_LARGE not in warnings:
                    warnings.append(SEARCH_CONTENT_TOO_LARGE)
            entry = {
                "title": str(item.get("title") or ""),
                "url": str(item.get("url") or ""),
                "content": content,
            }
            if truncated:
                entry["truncated"] = True
            if "score" in item:
                entry["score"] = item["score"]
            results.append(entry)

        payload: dict[str, Any] = {"results": results}
        if warnings:
            payload["warnings"] = warnings
        return payload

    return tavily_search


def _call_with_timeout(fn: Callable[[], Any], *, timeout_seconds: int) -> Any:
    """Run ``fn`` with a soft timeout.

    Unit tests inject clients that raise ``TimeoutError`` directly. Production
    uses a thread + join so a hung Tavily call cannot block the worker forever.
    """
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fn)
        try:
            return future.result(timeout=timeout_seconds)
        except concurrent.futures.TimeoutError as exc:
            raise TimeoutError(SEARCH_TIMEOUT) from exc
