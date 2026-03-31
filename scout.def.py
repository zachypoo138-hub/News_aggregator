#!/usr/bin/env python3
"""
scout.py - Global Intelligence Kiosk Search Module (Improved)
Uses multiple fallback search methods and proper URL extraction
"""

import asyncio
import json
import logging
import random
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import quote_plus, urlparse, unquote

import aiohttp
from bs4 import BeautifulSoup

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SearchResult:
    """Container for search results with metadata"""
    
    def __init__(self, url: str, title: str, source: str, zone: str, pub_date: Optional[datetime] = None):
        self.url = url
        self.title = title
        self.source = source
        self.zone = zone
        self.pub_date = pub_date
    
    def to_tuple(self) -> Tuple[str, str, str]:
        return (self.url, self.source, self.zone)
    
    def __repr__(self):
        return f"SearchResult({self.url[:50]}..., {self.source}, {self.zone})"


class ScoutModule:
    """Improved Scout Module with multiple search backends"""
    
    WORLD_ZONES = {
        'Eurasia': {
            'sources': ['RT', 'Xinhua', 'TASS'],
            'search_terms': ['rt.com', 'xinhuanet.com', 'tass.com']
        },
        'Mideast': {
            'sources': ['Al Jazeera', 'Al Mayadeen', 'Middle East Eye'],
            'search_terms': ['aljazeera.com', 'almayadeen.net', 'middleeasteye.net']
        },
        'Western': {
            'sources': ['The Intercept', 'Reuters', 'AP News'],
            'search_terms': ['theintercept.com', 'reuters.com', 'apnews.com']
        }
    }
    
    def __init__(self, 
                 cache_dir: Path,
                 max_results_per_zone: int = 3,
                 freshness_hours: int = 48,
                 search_timeout: int = 15):
        self.cache_dir = Path(cache_dir)
        self.max_results_per_zone = max_results_per_zone
        self.freshness_hours = freshness_hours
        self.search_timeout = search_timeout
        
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / 'search_cache.json'
        
        self.user_agents = [
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        ]
        
        self.cache = self._load_cache()
        logger.info(f"Scout module initialized. Freshness: {freshness_hours}h")
    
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
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")
    
    def _extract_real_url(self, ddg_url: str) -> str:
        """
        Extract actual article URL from DuckDuckGo redirect URL
        DDG URLs look like: //duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com...
        """
        if not ddg_url:
            return None
        
        # Handle DDG redirect format
        if 'duckduckgo.com/l/' in ddg_url or 'duckduckgo.com/y.js' in ddg_url:
            # Try to extract from 'uddg' parameter
            match = re.search(r'uddg=([^&]+)', ddg_url)
            if match:
                encoded_url = match.group(1)
                # URL decode
                decoded = unquote(encoded_url)
                return decoded
            
            # Try to extract from 'u3' parameter (alternative format)
            match = re.search(r'u3=([^&]+)', ddg_url)
            if match:
                encoded_url = match.group(1)
                decoded = unquote(encoded_url)
                # Might be double-encoded
                if '%3A' in decoded:
                    decoded = unquote(decoded)
                return decoded
        
        # Not a DDG redirect, return as-is
        return ddg_url
    
    async def _search_duckduckgo(self, query: str, site_filter: str = None) -> List[Dict]:
        """
        Search DuckDuckGo using the lite HTML version (more reliable)
        """
        # Build search query
        search_query = query
        if site_filter:
            search_query = f"{query} site:{site_filter}"
        
        # Use DuckDuckGo Lite - simpler HTML, more reliable for parsing
        encoded_query = quote_plus(search_query)
        url = f"https://lite.duckduckgo.com/lite/?q={encoded_query}"
        
        headers = {
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml',
        }
        
        results = []
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=self.search_timeout) as response:
                    if response.status != 200:
                        logger.debug(f"Lite search returned {response.status}")
                        return []
                    
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # DuckDuckGo Lite format: tables with results
                    # Look for result links in the table
                    rows = soup.find_all('tr')
                    
                    current_result = {}
                    for row in rows:
                        # Check for result links (class='result-link' or just links)
                        link = row.find('a')
                        if link and link.get('href'):
                            url = link.get('href')
                            title = link.get_text(strip=True)
                            
                            # Skip internal DDG links except search results
                            if url.startswith('/'):
                                continue
                            
                            # Extract real URL from DDG redirect
                            real_url = self._extract_real_url(url)
                            if not real_url or real_url.startswith('//duckduckgo.com'):
                                continue
                            
                            # Look for date in surrounding text (rough estimate)
                            result_text = row.get_text()
                            date_match = re.search(r'(\d+)\s+(hour|day)s?\s+ago', result_text, re.I)
                            pub_date = None
                            if date_match:
                                amount = int(date_match.group(1))
                                unit = date_match.group(2).lower()
                                if unit == 'hour':
                                    pub_date = datetime.now() - timedelta(hours=amount)
                                elif unit == 'day' and amount <= 2:
                                    pub_date = datetime.now() - timedelta(days=amount)
                            
                            results.append({
                                'url': real_url,
                                'title': title[:200],
                                'pub_date': pub_date
                            })
                            
                            if len(results) >= self.max_results_per_zone * 3:
                                break
                    
                    logger.debug(f"Found {len(results)} results for {site_filter or query}")
                    return results
                    
        except asyncio.TimeoutError:
            logger.warning(f"Timeout for {search_query}")
            return []
        except Exception as e:
            logger.debug(f"Search error: {e}")
            return []
    
    async def _search_brave_fallback(self, query: str, site_filter: str = None) -> List[Dict]:
        """
        Fallback: Use Brave Search (no API key, respects robots.txt)
        """
        search_query = f"{query} site:{site_filter}" if site_filter else query
        encoded_query = quote_plus(search_query)
        url = f"https://search.brave.com/search?q={encoded_query}"
        
        headers = {
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html',
        }
        
        results = []
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=self.search_timeout) as response:
                    if response.status != 200:
                        return []
                    
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # Brave search result links
                    for link in soup.find_all('a', href=True):
                        href = link.get('href', '')
                        if href.startswith('https://') and site_filter in href:
                            title = link.get_text(strip=True)
                            if title and len(title) > 10:
                                results.append({
                                    'url': href,
                                    'title': title[:200],
                                    'pub_date': None
                                })
                    
                    return results[:self.max_results_per_zone * 3]
                    
        except Exception as e:
            logger.debug(f"Brave search error: {e}")
            return []
    
    async def _search_topic_for_zone(self, topic: str, zone: str) -> List[SearchResult]:
        """Search for articles in a specific zone"""
        zone_config = self.WORLD_ZONES.get(zone)
        if not zone_config:
            return []
        
        results = []
        
        # Try each source
        for source_name, domain in zip(zone_config['sources'], zone_config['search_terms']):
            try:
                # Try DuckDuckGo Lite first
                search_results = await self._search_duckduckgo(topic, domain)
                
                # If no results, try Brave fallback
                if not search_results:
                    logger.debug(f"No results from DDG for {domain}, trying Brave")
                    search_results = await self._search_brave_fallback(topic, domain)
                
                # Convert to SearchResult objects
                for sr in search_results:
                    # Filter by freshness if we have date info
                    if sr.get('pub_date'):
                        cutoff = datetime.now() - timedelta(hours=self.freshness_hours)
                        if sr['pub_date'] < cutoff:
                            continue
                    
                    # Verify URL is from expected domain
                    if domain not in sr['url']:
                        continue
                    
                    result = SearchResult(
                        url=sr['url'],
                        title=sr['title'],
                        source=source_name,
                        zone=zone,
                        pub_date=sr.get('pub_date')
                    )
                    results.append(result)
                
                # Small delay to be polite
                await asyncio.sleep(random.uniform(0.5, 1.0))
                
            except Exception as e:
                logger.debug(f"Error searching {source_name}: {e}")
                continue
        
        # Deduplicate by URL
        unique = {}
        for r in results:
            if r.url not in unique:
                unique[r.url] = r
        
        results = list(unique.values())
        
        logger.info(f"Found {len(results)} results for {zone}")
        return results[:self.max_results_per_zone * 2]
    
    async def scout(self, topic: str) -> List[Tuple[str, str, str]]:
        """Main scouting method"""
        logger.info(f"Scouting for topic: {topic}")
        
        all_results = []
        
        for zone in self.WORLD_ZONES.keys():
            zone_results = await self._search_topic_for_zone(topic, zone)
            top_results = zone_results[:self.max_results_per_zone]
            all_results.extend(top_results)
            logger.info(f"Selected {len(top_results)} for {zone}")
        
        # Convert to tuple format for harvester
        output = [r.to_tuple() for r in all_results]
        
        # Cache results
        cache_key = f"{topic}_{datetime.now().strftime('%Y%m%d_%H')}"
        self.cache[cache_key] = [
            {'url': url, 'source': src, 'zone': z, 'timestamp': datetime.now().isoformat()}
            for url, src, z in output
        ]
        self._save_cache()
        
        logger.info(f"Scout complete: {len(output)} total articles")
        return output
    
    def scout_sync(self, topic: str) -> List[Tuple[str, str, str]]:
        """Synchronous wrapper"""
        return asyncio.run(self.scout(topic))


def scout_topic(topic: str, cache_dir: Path = Path('./scout_cache')) -> List[Tuple[str, str, str]]:
    """Convenience function"""
    scout = ScoutModule(cache_dir=cache_dir)
    return scout.scout_sync(topic)


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python scout.py <topic>")
        sys.exit(1)
    
    topic = sys.argv[1]
    
    scout = ScoutModule(
        cache_dir=Path('./scout_cache'),
        max_results_per_zone=3,
        freshness_hours=48
    )
    
    results = scout.scout_sync(topic)
    
    if results:
        print(f"\nFound {len(results)} articles:\n")
        for url, source, zone in results:
            print(f"[{zone}] {source}")
            print(f"  {url}\n")
    else:
        print("No results found")