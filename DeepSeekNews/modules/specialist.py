#!/usr/bin/env python3
"""
specialist.py - Curated journalist and RSS monitoring
"""

import asyncio
import feedparser
import json
import logging
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup

from ..config import Settings, WORLD_ZONES, JOURNALISTS, RSS_SOURCES, CACHE_DIRS

logger = logging.getLogger(__name__)


class SpecialistModule:
    """
    Monitors curated journalists and RSS sources
    Returns articles with zone and perspective metadata
    """
    
    def __init__(self, cache_dir: Path = None, fetch_full: bool = True):
        self.cache_dir = cache_dir or CACHE_DIRS["specialist"]
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / "specialist_cache.json"
        self.fetch_full = fetch_full
        self.max_per_source = Settings.MAX_ARTICLES_PER_SOURCE
        self.days_lookback = Settings.FRESHNESS_HOURS // 24 or 2
        
        self.cache = self._load_cache()
        logger.info(f"Specialist module: {len(JOURNALISTS)} journalists, {len(RSS_SOURCES)} RSS feeds")
    
    def _load_cache(self) -> Dict:
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {'articles': [], 'last_run': None}
    
    def _save_cache(self):
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f, indent=2, default=str)
        except Exception:
            pass
    
    async def _fetch(self, url: str) -> Optional[str]:
        """Async fetch with proper headers"""
        headers = Settings.get_headers()
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=15) as response:
                    if response.status == 200:
                        return await response.text()
        except Exception as e:
            logger.debug(f"Fetch failed for {url}: {e}")
        return None
    
    async def _scrape_rss(self, source: Dict) -> List[Dict]:
        """Scrape RSS feed"""
        articles = []
        cutoff = datetime.now() - timedelta(hours=Settings.FRESHNESS_HOURS)
        
        try:
            loop = asyncio.get_event_loop()
            feed = await loop.run_in_executor(None, feedparser.parse, source['url'])
            
            for entry in feed.entries[:10]:
                pub_date = None
                if hasattr(entry, 'published_parsed'):
                    pub_date = datetime(*entry.published_parsed[:6])
                
                if pub_date and pub_date < cutoff:
                    continue
                
                articles.append({
                    'title': entry.title,
                    'link': entry.link,
                    'source_name': source['name'],
                    'perspective': source['perspective'],
                    'zone': source['zone'],
                    'time_raw': entry.get('published', 'Recent'),
                    'source_type': 'rss'
                })
        except Exception as e:
            logger.debug(f"RSS error for {source['name']}: {e}")
        
        return articles[:self.max_per_source]
    
    async def _scrape_journalist(self, journalist: Dict) -> List[Dict]:
        """Scrape journalist's page (Substack, NYT, etc.)"""
        articles = []
        html = await self._fetch(journalist['url'])
        if not html:
            return []
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Substack pattern
        if 'substack.com' in journalist['url']:
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                if '/p/' in href:
                    title = link.get_text(strip=True)
                    if not title or len(title) < 10:
                        parent = link.find_parent(['h2', 'h3', 'h4'])
                        title = parent.get_text(strip=True) if parent else title
                    
                    if title and len(title) > 10:
                        full_url = href if href.startswith('http') else f"https:{href}" if href.startswith('//') else urljoin(journalist['url'], href)
                        articles.append({
                            'title': title[:200],
                            'link': full_url,
                            'source_name': journalist['name'],
                            'perspective': journalist['perspective'],
                            'zone': journalist['zone'],
                            'counterpart': journalist.get('counterpart'),
                            'time_raw': 'Recent',
                            'source_type': 'journalist'
                        })
        
        # NYT pattern
        elif 'nytimes.com' in journalist['url']:
            for article_elem in soup.find_all(['article', 'div'], class_=re.compile(r'story|article', re.I)):
                link = article_elem.find('a')
                if link and link.get('href'):
                    title_elem = article_elem.find('h2') or article_elem.find('h3')
                    title = title_elem.get_text(strip=True) if title_elem else ''
                    if title and len(title) > 10:
                        href = link.get('href')
                        full_url = href if href.startswith('http') else f"https://www.nytimes.com{href}"
                        articles.append({
                            'title': title[:200],
                            'link': full_url,
                            'source_name': journalist['name'],
                            'perspective': journalist['perspective'],
                            'zone': journalist['zone'],
                            'counterpart': journalist.get('counterpart'),
                            'time_raw': 'Recent',
                            'source_type': 'journalist'
                        })
        
        # General fallback
        else:
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                title = link.get_text(strip=True)
                if title and 20 < len(title) < 200:
                    if href.startswith('/') or href.startswith(journalist['url']):
                        full_url = urljoin(journalist['url'], href)
                        articles.append({
                            'title': title[:200],
                            'link': full_url,
                            'source_name': journalist['name'],
                            'perspective': journalist['perspective'],
                            'zone': journalist['zone'],
                            'counterpart': journalist.get('counterpart'),
                            'time_raw': 'Recent',
                            'source_type': 'journalist'
                        })
        
        # Deduplicate
        seen = set()
        unique = []
        for a in articles:
            if a['link'] not in seen:
                seen.add(a['link'])
                unique.append(a)
        
        return unique[:self.max_per_source]
    
    async def run(self) -> Dict:
        """Run all specialist scrapers"""
        logger.info("Running Specialist module...")
        
        all_articles = []
        
        # Scrape RSS sources
        for source in RSS_SOURCES:
            try:
                articles = await self._scrape_rss(source)
                all_articles.extend(articles)
                logger.debug(f"RSS {source['name']}: {len(articles)} articles")
                await asyncio.sleep(random.uniform(0.5, 1.0))
            except Exception as e:
                logger.error(f"RSS {source['name']} failed: {e}")
        
        # Scrape journalists
        for journalist in JOURNALISTS:
            try:
                articles = await self._scrape_journalist(journalist)
                all_articles.extend(articles)
                logger.debug(f"Journalist {journalist['name']}: {len(articles)} articles")
                await asyncio.sleep(random.uniform(0.5, 1.0))
            except Exception as e:
                logger.error(f"Journalist {journalist['name']} failed: {e}")
        
        output = {
            'module': 'specialist',
            'timestamp': datetime.now().isoformat(),
            'total_articles': len(all_articles),
            'articles': all_articles
        }
        
        # Cache
        self.cache['last_run'] = datetime.now().isoformat()
        self.cache['articles'] = all_articles[:100]
        self._save_cache()
        
        # Log zone distribution
        zone_counts = {}
        for a in all_articles:
            zone = a.get('zone', 'Unknown')
            zone_counts[zone] = zone_counts.get(zone, 0) + 1
        logger.info(f"Specialist zone distribution: {zone_counts}")
        
        return output
    
    def run_sync(self) -> Dict:
        return asyncio.run(self.run())


def get_specialist_articles(fetch_full: bool = True) -> Dict:
    specialist = SpecialistModule(fetch_full=fetch_full)
    return specialist.run_sync()