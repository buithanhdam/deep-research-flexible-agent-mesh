#!/usr/bin/env python3
"""
arXiv Paper Search Tool — Official arXiv API, no API key needed.

Dùng export.arxiv.org/api/query (Atom) thay cho RSS — arXiv đã chặn/deprecate
RSS endpoint (HTTP 403). Gộp nhiều category thành 1 request (OR query) để
tôn trọng rate limit của arXiv (khuyến nghị: không gọi dồn dập, delay >= 3s).

Dual-mode:
  • As a BaseTool subclass (ArxivSearchTool) for the agent pipeline.
  • As a standalone CLI script: python3 arxiv_papers_tool.py [--days 1] [--keyword agent]
"""
import sys
import json
import re
import argparse
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional

from src.tools.base_tool import BaseTool, ToolResult
from src.logger import get_logger

logger = get_logger(__name__)

ARXIV_CATEGORIES = ["cs.AI", "cs.CL", "cs.LG"]
ARXIV_API = "https://export.arxiv.org/api/query"
# arXiv yêu cầu User-Agent định danh (không giả trình duyệt) kèm thông tin liên hệ
HEADERS = {"User-Agent": "research-bot/1.0 (github.com/buithanhdam/deep-research-flexible-agent-mesh)"}

ATOM = "{http://www.w3.org/2005/Atom}"

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


def _urlopen_retry(url: str, timeout: int = 30, retries: int = 2, backoff: int = 3) -> bytes:
    """GET with retry + backoff (arXiv occasionally timeouts / throttles)."""
    last_exc: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as e:
            last_exc = e
            logger.warning("arxiv_fetch_retry", attempt=attempt, error=str(e))
            if attempt < retries:
                time.sleep(backoff * attempt)
    raise last_exc


def _normalize(text: Optional[str]) -> str:
    """Collapse whitespace/newlines from Atom fields."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _fetch_papers(
    categories: List[str],
    since: datetime,
    keyword: Optional[str] = None,
    max_results: int = 100,
) -> List[Dict[str, Any]]:
    """Fetch recent papers from the official arXiv API (internal helper).

    1 request duy nhất cho mọi categories (OR query), sort theo submittedDate desc,
    lọc theo `since` (break sớm vì kết quả đã sort desc) và `keyword`.
    """
    papers: List[Dict[str, Any]] = []
    query = " OR ".join(f"cat:{c}" for c in categories if c.strip())
    params = urllib.parse.urlencode({
        "search_query": query,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "start": 0,
        "max_results": max(10, min(int(max_results), 100)),
    })
    url = f"{ARXIV_API}?{params}"

    try:
        data = _urlopen_retry(url)
        root = ET.fromstring(data)

        for entry in root.findall(f"{ATOM}entry"):
            title = _normalize(entry.findtext(f"{ATOM}title"))
            link = _normalize(entry.findtext(f"{ATOM}id"))
            abstract = re.sub(r"<[^>]+>", "", _normalize(entry.findtext(f"{ATOM}summary")))[:500]

            authors = []
            for a in entry.findall(f"{ATOM}author"):
                name = _normalize(a.findtext(f"{ATOM}name"))
                if name:
                    authors.append(name)

            pub_raw = _normalize(entry.findtext(f"{ATOM}published"))
            pub_dt = None
            if pub_raw:
                try:
                    pub_dt = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
                except Exception:
                    pass

            # Kết quả sort desc theo submittedDate — gặp paper cũ hơn `since` thì dừng
            if pub_dt and pub_dt < since:
                break

            cats = [c.get("term") for c in entry.findall(f"{ATOM}category") if c.get("term")]

            if keyword:
                # Hỗ trợ cú pháp "term1 OR term2" — match ANY term (case-insensitive)
                # Pipeline truyền "AI OR LLM OR agent OR machine learning" — filter
                # theo substring nguyên chuỗi sẽ luôn trả 0 kết quả.
                terms = [t.strip().lower() for t in re.split(r"\s+OR\s+", keyword, flags=re.IGNORECASE) if t.strip()]
                combined = (title + " " + abstract).lower()
                if terms:
                    if not any(t in combined for t in terms):
                        continue
                elif keyword.lower() not in combined:
                    continue

            papers.append({
                "title": title,
                "url": link,
                "authors": authors[:5],
                "abstract": abstract,
                "category": cats[0] if cats else "unknown",
                "published": pub_dt.isoformat() if pub_dt else "unknown",
            })
    except Exception as e:
        logger.warning("arxiv_fetch_failed", categories=",".join(categories), error=str(e))
    return papers


class ArxivSearchTool(BaseTool):
    """Search recent arXiv papers by category and keyword (free, no API key)."""

    def get_name(self) -> str:
        return "arxiv_search"

    def get_description(self) -> str:
        return (
            "Search recent academic papers on arXiv (cs.AI, cs.CL, cs.LG by default). "
            "Official arXiv API — no API key needed. "
            "Use for AI/ML/NLP research topics. Returns title, authors, abstract, URL, published date."
        )

    def get_input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "keyword": {
                    "type": "string",
                    "description": "Keyword to filter papers (e.g. 'agent', 'rag', 'transformer')",
                },
                "categories": {
                    "type": "string",
                    "description": "Comma-separated arXiv categories (default: 'cs.AI,cs.CL,cs.LG')",
                    "default": "cs.AI,cs.CL,cs.LG",
                },
                "days": {
                    "type": "integer",
                    "description": "Look back N days (default: 7)",
                    "default": 7,
                },
                "limit": {
                    "type": "integer",
                    "description": "Max papers to return (default: 10)",
                    "default": 10,
                },
            },
            "required": ["keyword"],
        }

    def execute(
        self,
        keyword: str,
        categories: str = "cs.AI,cs.CL,cs.LG",
        days: int = 7,
        limit: int = 10,
        **kwargs,
    ) -> ToolResult:
        """Execute arXiv search.

        Args:
            keyword: Keyword to filter papers.
            categories: Comma-separated arXiv categories.
            days: Look-back window in days.
            limit: Maximum number of papers to return.

        Returns:
            ToolResult with list of paper dicts.
        """
        try:
            since = datetime.now(timezone.utc) - timedelta(days=days)
            cats = [c.strip() for c in categories.split(",") if c.strip()] or ARXIV_CATEGORIES

            # 1 request duy nhất cho mọi categories — không spam API
            all_papers = _fetch_papers(cats, since, keyword=keyword)

            all_papers.sort(key=lambda x: x["published"], reverse=True)
            all_papers = all_papers[:limit]

            logger.info("arxiv_search_done", keyword=keyword, found=len(all_papers))

            if not all_papers:
                return ToolResult(
                    success=True,
                    result={"papers": [], "message": f"No arXiv papers found for '{keyword}' in last {days} days."},
                    metadata={"keyword": keyword, "categories": cats, "days": days},
                )

            return ToolResult(
                success=True,
                result={"papers": all_papers, "count": len(all_papers)},
                metadata={"keyword": keyword, "categories": cats, "days": days},
            )
        except Exception as e:
            logger.error("arxiv_search_failed", error=str(e))
            return ToolResult(success=False, error=str(e))


# ─────────────────────────────────────────────
# Standalone CLI mode (kept for backward compat)
# ─────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=1)
    parser.add_argument("--topics", default=",".join(ARXIV_CATEGORIES))
    parser.add_argument("--keyword", default=None)
    parser.add_argument("--output", default="-")
    args = parser.parse_args()

    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    categories = [c.strip() for c in args.topics.split(",")]

    all_papers = _fetch_papers(categories, since, keyword=args.keyword)

    by_cat: Dict[str, int] = {}
    for p in all_papers:
        by_cat[p["category"]] = by_cat.get(p["category"], 0) + 1
    for cat, count in by_cat.items():
        print(f"[INFO] {cat}: {count} papers", file=sys.stderr)
    print(f"[INFO] total: {len(all_papers)} papers", file=sys.stderr)

    all_papers.sort(key=lambda x: x["published"], reverse=True)

    result = json.dumps({"papers": all_papers, "count": len(all_papers)}, ensure_ascii=False, indent=2)
    if args.output == "-":
        print(result)
    else:
        with open(args.output, "w") as f:
            f.write(result)


if __name__ == "__main__":
    main()
