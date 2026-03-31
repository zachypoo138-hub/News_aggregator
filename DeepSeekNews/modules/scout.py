#!/usr/bin/env python3
"""
scout.py - Topic-based article discovery across zones
"""

import asyncio
import json
import logging
import random
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote_plus, unquote

import aiohttp
from bs4 import BeautifulSoup

from ..config import Settings, WORLD_ZONES, CACHE_DIRS

logger = logging.getLogger(__name__)


class SearchResult:
    def __init__(self, url: str, title: str, source: str, zone: str):
        self.url = url
        self.title = title
        self.source = source
        self.zone = zone
    
    def to_tuple(self) -> Tuple[str, str, str]:
        return (self.url, self.source, self.zone)


class ScoutModule:
    """Discovers articles by topic across world zones"""
    
    def __init__(self, cache_dir: Path = None):
        self.cache_dir = cache_dir or CACHE_DIRS["scout"]
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / "search_cache.json"
        self.max_results = Settings.SCOUT_MAX_RESULTS_PER_ZONE
        self.freshness_hours = Settings.FRESHNESS_HOURS
        
        self.cache = self._load_cache()
    
    def _load_cache(self) -> Dict:
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {}
    
    def _save_cache(self):
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f, indent=2, default=str)
        except Exception:
            pass
    
    def _extract_real_url(self, ddg_url: str) -> Optional[str]:
        if not ddg_url:
            return None
        
        if 'duckduckgo.com' in ddg_url:
            match = re.search(r'uddg=([^&]+)', ddg_url)
            if match:
                return unquote(match.group(1))
        return ddg_url
    
    async def _search_ddg_lite(self, query: str, site_filter: str = None) -> List[Dict]:
        """Search DuckDuckGo Lite (reliable HTML interface)"""
        search_query = f"{query} site:{site_filter}" if site_filter else query
        url = f"https://lite.duckduckgo.com/lite/?q={quote_plus(search_query)}"
        
        headers = {
            'User-Agent': random.choice(Settings.USER_AGENTS),
            'Accept': 'text/html',
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=15) as response:
                    if response.status != 200:
                        return []
                    
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    results = []
                    for link in soup.find_all('a', href=True):
                        href = link.get('href', '')
                        if href.startswith('/') or 'duckduckgo.com' in href:
                            continue
                        
                        real_url = self._extract_real_url(href)
                        if real_url and site_filter and site_filter in real_url:
                            title = link.get_text(strip=True)
                            if title and len(title) > 10:
                                results.append({
                                    'url': real_url,
                                    'title': title[:200]
                                })
                            
                            if len(results) >= self.max_results * 2:
                                break
                    
                    return results
        except Exception as e:
            logger.debug(f"DDG search error: {e}")
            return []
    
    async def _search_zone(self, topic: str, zone_name: str) -> List[SearchResult]:
        """Search a specific zone for the topic"""
        zone = WORLD_ZONES.get(zone_name)
        if not zone:
            return []
        
        results = []
        
        for source_name, domain in zip(zone['sources'], zone['search_terms']):
            try:
                search_results = await self._search_ddg_lite(topic, domain)
                
                for sr in search_results[:self.max_results]:
                    results.append(SearchResult(
                        url=sr['url'],
                        title=sr['title'],
                        source=source_name,
                        zone=zone_name
                    ))
                
                await asyncio.sleep(random.uniform(0.5, 1.0))
            except Exception as e:
                logger.debug(f"Zone search error for {source_name}: {e}")
        
        # Deduplicate by URL
        seen = set()
        unique = []
        for r in results:
            if r.url not in seen:
                seen.add(r.url)
                unique.append(r)
        
        return unique[:self.max_results]
    
    async def scout(self, topic: str) -> List[Tuple[str, str, str]]:
        """Main scouting method"""
        logger.info(f"Scouting for topic: {topic}")
        
        all_results = []
        
        for zone_name in WORLD_ZONES.keys():
            zone_results = await self._search_zone(topic, zone_name)
            all_results.extend(zone_results)
            logger.info(f"  {zone_name}: {len(zone_results)} results")
        
        output = [r.to_tuple() for r in all_results]
        
        # Cache
        cache_key = f"{topic}_{datetime.now().strftime('%Y%m%d_%H')}"
        self.cache[cache_key] = [
            {'url': url, 'source': src, 'zone': zone}
            for url, src, zone in output
        ]
        self._save_cache()
        
        logger.info(f"Scout complete: {len(output)} total articles")
        return output
    
    def scout_sync(self, topic: str) -> List[Tuple[str, str, str]]:
        return asyncio.run(self.scout(topic))


def scout_topic(topic: str) -> List[Tuple[str, str, str]]:
    scout = ScoutModule()
    return scout.scout_sync(topic)