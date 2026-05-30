import os
from tavily import TavilyClient

_client: TavilyClient | None = None


def _get_client() -> TavilyClient:
    global _client
    if _client is None:
        _client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    return _client


def search_jobs(query: str, max_results: int = 8, score_threshold: float = 0.4) -> list[dict]:
    """Search for job listings via Tavily and return filtered results.

    Each result dict contains: title, url, content, score.
    Results below score_threshold are dropped to reduce noise passed to the LLM.
    """
    client = _get_client()
    response = client.search(
        query=query,
        search_depth="advanced",
        max_results=max_results,
        include_answer=False,
    )

    results = []
    for item in response.get("results", []):
        score = item.get("score", 0)
        if score < score_threshold:
            continue
        results.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", "")[:800],  # cap length per result
                "score": round(score, 3),
            }
        )

    return results
