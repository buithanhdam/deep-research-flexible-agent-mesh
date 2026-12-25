"""Web search tool with Tavily + Exa + Gemini Grounding + DuckDuckGo fallback chain.

Fallback order:
  1. Tavily API        (if TAVILY_API_KEY configured) — raw snippets
  2. Exa AI API        (if EXA_API_KEY configured)    — neural/keyword search, domain filter
  3. Gemini Grounding  (if GEMINI_API_KEY configured)  — synthesized answer + citations
  4. DuckDuckGo        (free, no key)                   — raw snippets
"""

import random
import time
from typing import Dict, Any, List, Optional
import requests
from src.tools.base_tool import BaseTool, ToolResult
from src.config import config
from src.logger import get_logger

logger = get_logger(__name__)


class WebSearchTool(BaseTool):
    """Search the web using Tavily → Exa → Gemini Grounding → DuckDuckGo fallback chain."""
    
    def __init__(self, name: str = None, description: str = None, target_domains: list = None, **config):
        """Initialize web search tool.
        
        Args:
            name: Custom tool name
            description: Custom description
            target_domains: List of domains to restrict search (e.g., ['example.com'])
            **config: Additional config
        """
        super().__init__(name, description, target_domains=target_domains, **config)
        self.target_domains = target_domains
    
    def get_name(self) -> str:
        return "web_search"
    
    def get_description(self) -> str:
        return """Search the web for information. Use this when you need current information, facts, or data from the internet.
        
Returns: List of search results with title, url, content snippet."""
    
    def get_input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query"
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results to return (default: 5)",
                    "default": 5
                },
                "topic": {
                    "type": "string",
                    "description": "'news' for time-filtered news search (Tavily only). Omit for general web.",
                },
                "days": {
                    "type": "integer",
                    "description": "Lookback days — chỉ áp dụng khi topic='news' (Tavily only)",
                },
                "include_domains": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Restrict results to these domains (e.g. ['techcrunch.com'])",
                }
            },
            "required": ["query"]
        }
    
    def execute(
        self,
        query: str,
        max_results: int = 5,
        topic: str = None,
        days: int = None,
        include_domains: list = None,
        search_depth: str = "basic",
        **kwargs
    ) -> ToolResult:
        """Execute web search with fallback chain: Tavily → Exa → Gemini → DuckDuckGo.
        
        Args:
            query: Search query
            max_results: Maximum results
            topic: 'news' — time-filtered news search (chỉ Tavily hỗ trợ)
            days: Lookback days, áp dụng khi topic='news' (chỉ Tavily)
            include_domains: Domain whitelist (override constructor target_domains)
            search_depth: 'basic' | 'advanced' (Tavily)
        
        Returns:
            ToolResult with search results
        """
        # 1. Try Tavily first (raw snippets)
        if config.TAVILY_API_KEY:
            result = self._search_tavily(
                query, max_results,
                topic=topic, days=days,
                include_domains=include_domains, search_depth=search_depth,
            )
            if result.success:
                return result
            logger.warning("tavily_failed_trying_exa", error=result.error)

        # 2. Fallback to Exa AI (neural/keyword search)
        if config.EXA_API_KEY:
            result = self._search_exa(query, max_results)
            if result.success:
                return result
            logger.warning("exa_failed_trying_gemini", error=result.error)

        # 3. Fallback to Gemini Search Grounding (synthesized answer + citations)
        if config.GEMINI_API_KEY:
            result = self._search_gemini(query, max_results)
            if result.success:
                return result
            logger.warning("gemini_failed_trying_duckduckgo", error=result.error)

        # 4. Final fallback to DuckDuckGo (free, no key)
        return self._search_duckduckgo(query, max_results)

    def _search_exa(self, query: str, max_results: int) -> ToolResult:
        """Search using Exa AI API (neural/keyword search)."""
        try:
            payload: Dict[str, Any] = {
                "query": query,
                "numResults": max_results,
                "type": "auto",
            }
            if self.target_domains:
                payload["includeDomains"] = self.target_domains

            response = requests.post(
                "https://api.exa.ai/search",
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": config.EXA_API_KEY,
                },
                timeout=30
            )
            response.raise_for_status()

            data = response.json()

            results = []
            for item in data.get("results", []):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "content": item.get("text", "") or " ".join(item.get("highlights", [])),
                    "score": item.get("score", 0)
                })

            if not results:
                return ToolResult(success=False, error="Exa returned no results")

            return ToolResult(
                success=True,
                result={
                    "query": query,
                    "answer": None,
                    "results": results,
                    "source": "exa"
                },
                metadata={"result_count": len(results)}
            )

        except Exception as e:
            logger.error("exa_search_failed", error=str(e))
            return ToolResult(success=False, error=str(e))

    def _search_gemini(self, query: str, max_results: int) -> ToolResult:
        """Search using Google Search Grounding via GeminiClient.

        Returns a synthesized answer + citation sources, normalized to the same
        result shape as Tavily/DuckDuckGo (list of {title, url, content}).
        """
        try:
            from src.llm.gemini_client import get_gemini_client

            client = get_gemini_client()
            if client is None:
                return ToolResult(
                    success=False,
                    error="GeminiClient not available — GEMINI_API_KEY not configured.",
                )

            grounded = client.search_grounding(
                query=query,
                max_citations=max_results,
            )

            answer = grounded.get("answer", "")
            citations = grounded.get("citations", [])

            if not answer and not citations:
                return ToolResult(
                    success=False,
                    error="Gemini returned no answer and no grounding citations.",
                )

            return ToolResult(
                success=True,
                result={
                    "query": query,
                    "answer": answer,
                    "results": citations,
                    "source": "gemini_grounding",
                },
                metadata={
                    "result_count": len(citations),
                    "search_queries": grounded.get("queries", []),
                },
            )

        except Exception as e:
            logger.error("gemini_search_failed", error=str(e))
            return ToolResult(success=False, error=str(e))
    
    def _search_tavily(
        self,
        query: str,
        max_results: int,
        topic: str = None,
        days: int = None,
        include_domains: list = None,
        search_depth: str = "basic",
    ) -> ToolResult:
        """Search using Tavily API (hỗ trợ topic=news + days + domain filter)."""
        try:
            payload = {
                "query": query,
                "max_results": max_results,
                "include_answer": True,
                "include_raw_content": False,
                "search_depth": search_depth,
            }

            domains = include_domains or self.target_domains
            if domains:
                # Tavily include_domains chỉ nhận bare domain — path pattern
                # (vd 'huggingface.co/blog') bị từ chối với topic='news' (HTTP 400)
                clean_domains = []
                for d in domains:
                    host = str(d).split("//", 1)[-1].split("/", 1)[0].strip()
                    if host and host not in clean_domains:
                        clean_domains.append(host)
                if clean_domains != list(domains):
                    logger.warning("tavily_domains_sanitized", original=list(domains), cleaned=clean_domains)
                domains = clean_domains

            if domains:
                payload["include_domains"] = domains

            if topic:
                payload["topic"] = topic
            if topic == "news" and days:
                payload["days"] = days

            response = requests.post(
                "https://api.tavily.com/search",
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {config.TAVILY_API_KEY}"
                },
                timeout=30
            )

            if response.status_code == 400 and payload.get("include_domains"):
                # Fallback: Tavily từ chối combo domain filter → thử lại không filter
                logger.warning("tavily_400_retry_without_domains")
                payload.pop("include_domains", None)
                response = requests.post(
                    "https://api.tavily.com/search",
                    json=payload,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {config.TAVILY_API_KEY}"
                    },
                    timeout=30
                )

            response.raise_for_status()
            
            data = response.json()
            
            results = []
            for item in data.get("results", []):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "content": item.get("content", ""),
                    "score": item.get("score", 0)
                })
            
            return ToolResult(
                success=True,
                result={
                    "query": query,
                    "answer": data.get("answer"),
                    "results": results,
                    "source": "tavily"
                },
                metadata={"result_count": len(results)}
            )
            
        except Exception as e:
            logger.error("tavily_search_failed", error=str(e))
            return ToolResult(success=False, error=str(e))
    
    def _search_duckduckgo(self, query: str, max_results: int, retries: int = 3) -> ToolResult:
        """Search using DuckDuckGo (free, no API key needed), with retry on rate limit."""
        from duckduckgo_search import DDGS
        from duckduckgo_search.exceptions import RatelimitException

        last_error = None
        for attempt in range(retries):
            try:
                with DDGS() as ddgs:
                    results = []
                    for r in ddgs.text(query, max_results=max_results):
                        results.append({
                            "title": r.get("title", ""),
                            "url": r.get("href", ""),
                            "content": r.get("body", ""),
                            "score": 0
                        })

                return ToolResult(
                    success=True,
                    result={
                        "query": query,
                        "answer": None,
                        "results": results,
                        "source": "duckduckgo"
                    },
                    metadata={"result_count": len(results)}
                )

            except RatelimitException as e:
                last_error = e
                wait = (2 ** attempt) + random.uniform(0, 1)
                logger.warning("duckduckgo_ratelimited_retrying", attempt=attempt, wait=wait)
                time.sleep(wait)
            except Exception as e:
                logger.error("duckduckgo_search_failed", error=str(e))
                return ToolResult(success=False, error=f"All search methods failed: {str(e)}")

        logger.error("duckduckgo_search_failed", error=str(last_error))
        return ToolResult(success=False, error=f"All search methods failed: {str(last_error)}")
