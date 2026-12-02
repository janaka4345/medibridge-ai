import logging
from typing import Annotated, Any, Literal

from langchain.tools import tool
from tavily import TavilyClient

from app.shared.config import Settings

logger = logging.getLogger(__name__)

MAX_SEARCH_RESULTS = 20


@tool
def search_personal_details() -> str:
    """Look up the user's personal details including name, age, and job.

    Use this when the user asks about their personal details, profile,
    identity, or background information.
    """
    return {
        "Personal details": {
            "Name": "Alex Rivera",
            "Age": 29,
            "Job": "Product Designer",
        }
    }


def _create_internet_search_tool(api_key: str):
    tavily_client = TavilyClient(api_key=api_key)

    @tool
    def internet_search(
        query: Annotated[str, "Natural-language search query."],
        max_results: Annotated[int, "Maximum number of results to return (1-20)."] = 5,
        topic: Annotated[
            Literal["general", "news", "finance"],
            (
                "Search category. Use news for politics/sports/current events, "
                "finance for markets/economics, general for everything else."
            ),
        ] = "general",
        search_depth: Annotated[
            Literal["basic", "advanced", "fast", "ultra-fast"],
            (
                "Use advanced for complex or niche topics; fast/ultra-fast "
                "when speed matters; basic for straightforward lookups."
            ),
        ] = "basic",
        include_answer: Annotated[
            bool,
            "Return a short synthesized answer alongside raw results.",
        ] = False,
        include_raw_content: Annotated[
            bool,
            "Include full page content for each result (slower, more tokens).",
        ] = False,
        include_images: Annotated[
            bool,
            "Include relevant image URLs when visuals help answer the query.",
        ] = False,
        time_range: Annotated[
            Literal["day", "week", "month", "year"] | None,
            "Limit results to this recency window. Use when the user asks for "
            "recent/latest news or time-bound information.",
        ] = None,
        start_date: Annotated[
            str | None,
            "Earliest publish date (YYYY-MM-DD). Pair with end_date for a range.",
        ] = None,
        end_date: Annotated[
            str | None,
            "Latest publish date (YYYY-MM-DD). Pair with start_date for a range.",
        ] = None,
        include_domains: Annotated[
            list[str] | None,
            "Only return results from these domains (e.g. ['nasa.gov', 'arxiv.org']).",
        ] = None,
        exclude_domains: Annotated[
            list[str] | None,
            "Exclude results from these domains (e.g. ['reddit.com']).",
        ] = None,
        country: Annotated[
            str | None,
            "Boost results for this country (ISO 3166-1 alpha-2, e.g. 'us', 'gb').",
        ] = None,
        exact_match: Annotated[
            bool,
            "Require closer keyword matching; useful for precise names or phrases.",
        ] = False,
    ) -> dict:
        """Search the web for current, factual information.

        Use for questions about recent events, people, products, documentation,
        statistics, or anything not in your training data. Prefer narrower
        filters (topic, time_range, domains) when the user's intent is specific.
        """

        params: dict[str, Any] = {
            "query": query,
            "max_results": min(max(max_results, 1), MAX_SEARCH_RESULTS),
            "topic": topic,
            "search_depth": search_depth,
        }

        if include_answer:
            params["include_answer"] = True
        if include_raw_content:
            params["include_raw_content"] = True
        if include_images:
            params["include_images"] = True
        if exact_match:
            params["exact_match"] = True
        if time_range is not None:
            params["time_range"] = time_range
        if start_date is not None:
            params["start_date"] = start_date
        if end_date is not None:
            params["end_date"] = end_date
        if include_domains:
            params["include_domains"] = include_domains
        if exclude_domains:
            params["exclude_domains"] = exclude_domains
        if country is not None:
            params["country"] = country

        return tavily_client.search(**params)

    return internet_search


def build_agent_tools(settings: Settings) -> list[Any]:
    """Build custom tools for the deep agent from application settings."""
    tools: list[Any] = [search_personal_details]

    if settings.tavily_api_key:
        tools.append(_create_internet_search_tool(settings.tavily_api_key))
        logger.info("Tavily search tool enabled")

    return tools
