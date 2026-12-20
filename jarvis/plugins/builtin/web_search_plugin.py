"""Web search plugin - search the web via various engines."""
from __future__ import annotations
import asyncio
import aiohttp
import logging
import json
import urllib.parse
from typing import Any, Dict, List, Optional

from core.plugin import BasePlugin, PluginManifest
from core.config import get_settings

logger = logging.getLogger(__name__)


class WebSearchPlugin(BasePlugin):
    """Web search via multiple engines."""
    
    def _create_manifest(self) -> PluginManifest:
        return PluginManifest(
            name="web_search",
            version="1.0.0",
            description="Search the web via SearXNG, DuckDuckGo, or Brave",
            author="JARVIS",
            provides=[
                "web.search", "web.search_news", "web.get_page", "web.summarize"
            ],
            config_schema={
                "engine": {"type": "string", "enum": ["searxng", "duckduckgo", "brave", "google"]},
                "url": {"type": "string", "description": "SearXNG instance URL"},
                "api_key": {"type": "string", "description": "API key for Brave/Google"}
            },
            tags=["web", "research"]
        )
    
    async def initialize(self) -> bool:
        self.config = get_settings().web_search
        self.engine = self.config.engine
        self.base_url = self.config.url
        self.api_key = self.config.api_key
        self.session: Optional[aiohttp.ClientSession] = None
        
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            headers={"User-Agent": "Mozilla/5.0 JARVIS/1.0"}
        )
        
        logger.info(f"Web search initialized: {self.engine}")
        return True
    
    async def shutdown(self):
        if self.session:
            await self.session.close()
    
    @BasePlugin.provides("web.search", "Search the web")
    async def search(self, query: str, max_results: int = 10, category: str = "general") -> List[Dict]:
        """Search the web."""
        if self.engine == "searxng":
            return await self._search_searxng(query, max_results, category)
        elif self.engine == "duckduckgo":
            return await self._search_duckduckgo(query, max_results)
        elif self.engine == "brave":
            return await self._search_brave(query, max_results)
        else:
            return [{"error": f"Engine {self.engine} not implemented"}]
    
    async def _search_searxng(self, query: str, max_results: int, category: str) -> List[Dict]:
        """Search via SearXNG."""
        if not self.base_url:
            return [{"error": "SearXNG URL not configured"}]
        
        params = {
            "q": query,
            "format": "json",
            "categories": category,
            "safesearch": 1,
            "language": "en"
        }
        
        try:
            async with self.session.get(f"{self.base_url}/search", params=params) as resp:
                if resp.status != 200:
                    return [{"error": f"Search failed: {resp.status}"}]
                
                data = await resp.json()
                results = data.get("results", [])[:max_results]
                
                return [{
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("content", "")[:300],
                    "engine": r.get("engine", ""),
                    "category": r.get("category", "")
                } for r in results]
        except Exception as e:
            logger.error(f"SearXNG search failed: {e}")
            return [{"error": str(e)}]
    
    async def _search_duckduckgo(self, query: str, max_results: int) -> List[Dict]:
        """Search via DuckDuckGo HTML scraping."""
        params = {"q": query, "kl": "us-en"}
        url = "https://html.duckduckgo.com/html/"
        
        try:
            async with self.session.post(url, data=params) as resp:
                html = await resp.text()
            
            # Parse HTML
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, "html.parser")
            results = []
            
            for result in soup.select(".result")[:max_results]:
                title_elem = result.select_one(".result__title")
                snippet_elem = result.select_one(".result__snippet")
                url_elem = result.select_one(".result__url")
                
                if title_elem:
                    results.append({
                        "title": title_elem.get_text(strip=True),
                        "url": title_elem.get("href", ""),
                        "snippet": snippet_elem.get_text(strip=True)[:300] if snippet_elem else "",
                        "source": "duckduckgo"
                    })
            
            return results
        except Exception as e:
            logger.error(f"DuckDuckGo search failed: {e}")
            return [{"error": str(e)}]
    
    async def _search_brave(self, query: str, max_results: int) -> List[Dict]:
        """Search via Brave Search API."""
        if not self.api_key:
            return [{"error": "Brave API key not configured"}]
        
        headers = {"X-Subscription-Token": self.api_key}
        params = {"q": query, "count": max_results}
        
        try:
            async with self.session.get(
                "https://api.search.brave.com/res/v1/web/search",
                headers=headers,
                params=params
            ) as resp:
                if resp.status != 200:
                    return [{"error": f"Brave search failed: {resp.status}"}]
                
                data = await resp.json()
                results = data.get("web", {}).get("results", [])
                
                return [{
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("description", "")[:300],
                    "source": "brave"
                } for r in results]
        except Exception as e:
            logger.error(f"Brave search failed: {e}")
            return [{"error": str(e)}]
    
    @BasePlugin.provides("web.search_news", "Search news")
    async def search_news(self, query: str, max_results: int = 10) -> List[Dict]:
        """Search news."""
        if self.engine == "searxng":
            return await self._search_searxng(query, max_results, "news")
        # Add other engines' news search
        return await self.search(f"{query} news", max_results)
    
    @BasePlugin.provides("web.get_page", "Fetch and extract page content")
    async def get_page(self, url: str, extract_text: bool = True) -> Dict:
        """Fetch web page."""
        try:
            async with self.session.get(url) as resp:
                if resp.status != 200:
                    return {"error": f"Failed to fetch: {resp.status}"}
                
                html = await resp.text()
                
                if extract_text:
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(html, "html.parser")
                    
                    # Remove scripts and styles
                    for elem in soup(["script", "style", "nav", "footer", "aside"]):
                        elem.decompose()
                    
                    # Get main content
                    main = soup.find("main") or soup.find("article") or soup.body
                    text = main.get_text(separator="\n", strip=True) if main else soup.get_text(separator="\n", strip=True)
                    
                    # Get title
                    title = soup.title.string if soup.title else ""
                    
                    return {
                        "url": url,
                        "title": title.strip(),
                        "content": text[:10000],  # Limit size
                        "length": len(text)
                    }
                else:
                    return {"url": url, "html": html[:50000]}
        except Exception as e:
            logger.error(f"Get page failed: {e}")
            return {"error": str(e)}
    
    @BasePlugin.provides("web.summarize", "Summarize a web page (uses LLM)")
    async def summarize(self, url: str, max_length: int = 500) -> Dict:
        """Summarize a web page."""
        page = await self.get_page(url)
        if "error" in page:
            return page
        
        # This would use the LLM to summarize
        # For now, return first N chars as pseudo-summary
        content = page.get("content", "")
        return {
            "url": url,
            "title": page.get("title", ""),
            "summary": content[:max_length] + ("..." if len(content) > max_length else ""),
            "note": "Full LLM summarization requires integration with LLM agent"
        }