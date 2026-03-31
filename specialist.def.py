#!/usr/bin/env python3
"""
specialist.py - Enhanced High-Reliability Source Module
Expanded with more global voices and diverse perspectives
"""

import asyncio
import feedparser
import json
import logging
import random
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import aiohttp
import requests
from bs4 import BeautifulSoup

# readability-lxml for better extraction
try:
    from readability import Document
except ImportError:
    print("⚠️  readability-lxml not installed. Run: pip install readability-lxml")
    Document = None

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class BaseHandler:
    """Base class for source handlers"""
    
    def __init__(self, name: str, perspective: str, zone: str):
        self.name = name
        self.perspective = perspective
        self.zone = zone
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }
    
    def parse_relative_time(self, time_str: str) -> Optional[datetime]:
        if not time_str:
            return None
        time_str = time_str.lower().strip()
        match = re.search(r'(\d+)\s*(hour|day|minute)s?\s*ago', time_str)
        if match:
            number = int(match.group(1))
            unit = match.group(2)
            now = datetime.now()
            if unit == 'hour':
                return now - timedelta(hours=number)
            elif unit == 'day':
                return now - timedelta(days=number)
            elif unit == 'minute':
                return now - timedelta(minutes=number)
        return None
    
    def parse_absolute_date(self, date_str: str) -> Optional[datetime]:
        if not date_str:
            return None
        formats = ['%B %d, %Y', '%b %d, %Y', '%Y-%m-%d', '%Y/%m/%d', '%d %B %Y']
        for fmt in formats:
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue
        return None
    
    def fetch_full_article(self, url: str) -> Optional[Dict]:
        if Document is None:
            return self._fetch_full_article_fallback(url)
        
        try:
            response = requests.get(url, headers=self.headers, timeout=15)
            response.raise_for_status()
            
            doc = Document(response.text)
            title = doc.title()
            content = doc.summary()
            
            soup = BeautifulSoup(content, 'html.parser')
            for tag in soup.find_all(['script', 'style', 'iframe', 'noscript']):
                tag.decompose()
            
            text_content = soup.get_text()
            text_content = re.sub(r'\n\s*\n', '\n\n', text_content).strip()
            
            return {
                'full_html': str(soup),
                'full_text': text_content[:5000],
                'title': title or ''
            }
        except Exception as e:
            logger.debug(f"Full article fetch failed for {url}: {e}")
            return None
    
    def _fetch_full_article_fallback(self, url: str) -> Optional[Dict]:
        try:
            response = requests.get(url, headers=self.headers, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            for tag in soup.find_all(['script', 'style', 'iframe', 'noscript', 'nav', 'header', 'footer']):
                tag.decompose()
            
            content_selectors = ['article', 'main', '.content', '.article-body', '.post-content', '#content']
            content_div = None
            for selector in content_selectors:
                if selector.startswith('.'):
                    content_div = soup.find(class_=selector[1:])
                elif selector.startswith('#'):
                    content_div = soup.find(id=selector[1:])
                else:
                    content_div = soup.find(selector)
                if content_div:
                    break
            
            if not content_div:
                content_div = soup.find('body')
            if not content_div:
                return None
            
            title = soup.title.string if soup.title else ''
            if not title:
                h1 = soup.find('h1')
                title = h1.get_text() if h1 else ''
            
            paragraphs = []
            for p in content_div.find_all('p'):
                text = p.get_text().strip()
                if len(text) > 40:
                    paragraphs.append(text)
            
            content = '\n\n'.join(paragraphs) if paragraphs else content_div.get_text()
            content = re.sub(r'\n\s*\n', '\n\n', content).strip()
            
            return {
                'full_html': str(content_div),
                'full_text': content[:5000],
                'title': title.strip()
            }
        except Exception as e:
            logger.debug(f"Fallback fetch failed for {url}: {e}")
            return None
    
    async def fetch_async(self, url: str) -> Optional[str]:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self.headers, timeout=15) as response:
                    if response.status == 200:
                        return await response.text()
        except Exception as e:
            logger.debug(f"Async fetch failed for {url}: {e}")
        return None


class RSSHandler(BaseHandler):
    def __init__(self, name: str, perspective: str, zone: str, rss_url: str):
        super().__init__(name, perspective, zone)
        self.rss_url = rss_url
    
    async def get_headlines(self, hours_back: int = 48) -> List[Dict]:
        articles = []
        cutoff = datetime.now() - timedelta(hours=hours_back)
        
        try:
            loop = asyncio.get_event_loop()
            feed = await loop.run_in_executor(None, feedparser.parse, self.rss_url)
            
            for entry in feed.entries[:20]:
                pub_date = None
                if hasattr(entry, 'published_parsed'):
                    pub_date = datetime(*entry.published_parsed[:6])
                elif hasattr(entry, 'updated_parsed'):
                    pub_date = datetime(*entry.updated_parsed[:6])
                
                if pub_date and pub_date < cutoff:
                    continue
                
                articles.append({
                    'title': entry.title,
                    'link': entry.link,
                    'source_name': self.name,
                    'perspective': self.perspective,
                    'zone': self.zone,
                    'published_dt': pub_date.isoformat() if pub_date else None,
                    'time_raw': entry.get('published', entry.get('updated', 'Unknown')),
                    'summary': entry.get('summary', '')[:300],
                    'source_type': 'rss'
                })
            
            logger.info(f"RSSHandler {self.name}: found {len(articles)} articles")
            return articles[:10]
        except Exception as e:
            logger.error(f"RSSHandler {self.name} error: {e}")
            return []


class HTMLScraperHandler(BaseHandler):
    def __init__(self, name: str, perspective: str, zone: str, 
                 base_url: str, section_paths: List[str], 
                 url_pattern: str, title_selector: str = None):
        super().__init__(name, perspective, zone)
        self.base_url = base_url
        self.section_paths = section_paths
        self.url_pattern = url_pattern
        self.title_selector = title_selector
    
    async def fetch_section(self, section_path: str) -> List[Dict]:
        articles = []
        url = urljoin(self.base_url, section_path)
        
        html = await self.fetch_async(url)
        if not html:
            return []
        
        soup = BeautifulSoup(html, 'html.parser')
        article_links = soup.find_all('a', href=re.compile(self.url_pattern))
        
        for link in article_links[:15]:
            href = link.get('href')
            full_url = urljoin(self.base_url, href)
            
            if self.title_selector:
                title_elem = link.find_parent(self.title_selector) or link
                title = title_elem.get_text().strip()
            else:
                title = link.get_text().strip()
            
            if not title or len(title) < 10:
                continue
            
            date_elem = None
            for sibling in [link.parent, link.parent.parent if link.parent else None]:
                if sibling:
                    date_elem = sibling.find('time') or sibling.find(class_=re.compile(r'date|time'))
                    if date_elem:
                        break
            
            date_str = None
            if date_elem:
                date_str = date_elem.get_text().strip()
                if date_elem.get('datetime'):
                    date_str = date_elem.get('datetime')
            
            pub_date = self.parse_absolute_date(date_str) or self.parse_relative_time(date_str)
            
            articles.append({
                'title': title,
                'link': full_url,
                'source_name': self.name,
                'perspective': self.perspective,
                'zone': self.zone,
                'published_dt': pub_date.isoformat() if pub_date else None,
                'time_raw': date_str or 'Unknown',
                'source_type': 'html_scrape'
            })
        
        return articles
    
    async def get_headlines(self, hours_back: int = 48) -> List[Dict]:
        all_articles = []
        cutoff = datetime.now() - timedelta(hours=hours_back)
        
        for section in self.section_paths:
            articles = await self.fetch_section(section)
            for a in articles:
                if a['published_dt']:
                    pub_dt = datetime.fromisoformat(a['published_dt'])
                    if pub_dt >= cutoff:
                        all_articles.append(a)
                else:
                    all_articles.append(a)
        
        logger.info(f"HTMLScraperHandler {self.name}: found {len(all_articles)} articles")
        return all_articles[:10]


class JournalistHandler(BaseHandler):
    def __init__(self, name: str, perspective: str, zone: str, 
                 url: str, counterpart: str = None):
        super().__init__(name, perspective, zone)
        self.url = url
        self.counterpart = counterpart
    
    async def get_headlines(self, hours_back: int = 48) -> List[Dict]:
        articles = []
        html = await self.fetch_async(self.url)
        if not html:
            return []
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Substack pattern
        if 'substack.com' in self.url:
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                if '/p/' in href:
                    title = link.get_text(strip=True)
                    if not title or len(title) < 10:
                        parent = link.find_parent(['h2', 'h3', 'h4'])
                        if parent:
                            title = parent.get_text(strip=True)
                    
                    if title and len(title) > 10:
                        full_url = href if href.startswith('http') else f"https:{href}" if href.startswith('//') else urljoin(self.url, href)
                        articles.append({
                            'title': title[:200],
                            'link': full_url,
                            'source_name': self.name,
                            'perspective': self.perspective,
                            'zone': self.zone,
                            'counterpart': self.counterpart,
                            'published_dt': None,
                            'time_raw': 'Recent',
                            'source_type': 'journalist'
                        })
        
        # NYT pattern
        elif 'nytimes.com' in self.url:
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
                            'source_name': self.name,
                            'perspective': self.perspective,
                            'zone': self.zone,
                            'counterpart': self.counterpart,
                            'published_dt': None,
                            'time_raw': 'Recent',
                            'source_type': 'journalist'
                        })
        
        # The Atlantic pattern
        elif 'theatlantic.com' in self.url:
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                if '/202' in href or '/2026' in href:
                    title = link.get_text(strip=True)
                    if title and len(title) > 20:
                        full_url = href if href.startswith('http') else urljoin(self.url, href)
                        articles.append({
                            'title': title[:200],
                            'link': full_url,
                            'source_name': self.name,
                            'perspective': self.perspective,
                            'zone': self.zone,
                            'counterpart': self.counterpart,
                            'published_dt': None,
                            'time_raw': 'Recent',
                            'source_type': 'journalist'
                        })
        
        # General fallback
        else:
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                title = link.get_text(strip=True)
                if title and len(title) > 20 and len(title) < 200:
                    if href.startswith('/') or href.startswith(self.url):
                        full_url = urljoin(self.url, href)
                        articles.append({
                            'title': title[:200],
                            'link': full_url,
                            'source_name': self.name,
                            'perspective': self.perspective,
                            'zone': self.zone,
                            'counterpart': self.counterpart,
                            'published_dt': None,
                            'time_raw': 'Recent',
                            'source_type': 'journalist'
                        })
        
        seen = set()
        unique_articles = []
        for a in articles:
            if a['link'] not in seen:
                seen.add(a['link'])
                unique_articles.append(a)
        
        logger.info(f"JournalistHandler {self.name}: found {len(unique_articles)} articles")
        return unique_articles[:5]


class SpecialistModule:
    """Enhanced Specialist Module with expanded global sources"""
    
    def __init__(self, cache_dir: Path, days_to_look_back: int = 7, 
                 max_articles_per_source: int = 2, fetch_full: bool = True):
        self.cache_dir = Path(cache_dir)
        self.days_to_look_back = days_to_look_back
        self.max_articles_per_source = max_articles_per_source
        self.fetch_full = fetch_full
        
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / 'specialist_cache.json'
        
        self.handlers = self._build_handlers()
        self.cache = self._load_cache()
        
        logger.info(f"Specialist module initialized with {len(self.handlers)} handlers")
    
    def _build_handlers(self) -> List[BaseHandler]:
        """Build all handlers with EXPANDED sources"""
        handlers = []
        
        # ===== EXPANDED RSS-based sources =====
        
        # Western (Expanded)
        handlers.append(RSSHandler(
            name="The Intercept", 
            perspective="US Independent / Investigative",
            zone="Western",
            rss_url="https://theintercept.com/feed/?lang=en"
        ))
        
        handlers.append(RSSHandler(
            name="ProPublica", 
            perspective="US Investigative / Nonprofit",
            zone="Western",
            rss_url="https://www.propublica.org/feeds/propublica/main"
        ))
        
        handlers.append(RSSHandler(
            name="The Guardian US", 
            perspective="Progressive / Liberal",
            zone="Western",
            rss_url="https://www.theguardian.com/us/rss"
        ))
        
        handlers.append(RSSHandler(
            name="The Hill", 
            perspective="Centrist / Political",
            zone="Western",
            rss_url="https://thehill.com/feed/"
        ))
        
        # Eurasian (Expanded)
        handlers.append(RSSHandler(
            name="RT", 
            perspective="Russian State Media",
            zone="Eurasia",
            rss_url="https://www.rt.com/rss/"
        ))
        
        handlers.append(RSSHandler(
            name="Xinhua", 
            perspective="Chinese State Media",
            zone="Eurasia",
            rss_url="http://www.xinhuanet.com/english/rss.xml"
        ))
        
        handlers.append(RSSHandler(
            name="Sputnik", 
            perspective="Russian State Media",
            zone="Eurasia",
            rss_url="https://sputnikglobe.com/export/rss2/archive/index.xml"
        ))
        
        handlers.append(RSSHandler(
            name="CGTN", 
            perspective="Chinese State Media",
            zone="Eurasia",
            rss_url="https://news.cgtn.com/news/rss/index.html"
        ))
        
        # Mideast (Expanded)
        handlers.append(RSSHandler(
            name="Al Jazeera", 
            perspective="Qatari State-Funded / Pan-Arab",
            zone="Mideast",
            rss_url="https://www.aljazeera.com/xml/rss/all.xml"
        ))
        
        handlers.append(RSSHandler(
            name="Middle East Eye", 
            perspective="Independent / Pan-Arab",
            zone="Mideast",
            rss_url="https://www.middleeasteye.net/rss.xml"
        ))
        
        # NEW ZONE: Global South
        handlers.append(RSSHandler(
            name="The Wire", 
            perspective="Indian Independent / Progressive",
            zone="Global South",
            rss_url="https://thewire.in/feed"
        ))
        
        handlers.append(RSSHandler(
            name="The Daily Maverick", 
            perspective="South African Independent",
            zone="Global South",
            rss_url="https://www.dailymaverick.co.za/feed/"
        ))
        
        handlers.append(RSSHandler(
            name="Brasil de Fato", 
            perspective="Brazilian Progressive",
            zone="Global South",
            rss_url="https://www.brasildefato.com.br/feed"
        ))
        
        handlers.append(RSSHandler(
            name="The Star", 
            perspective="Kenyan / East African",
            zone="Global South",
            rss_url="https://www.the-star.co.ke/feed"
        ))
        
        # NEW ZONE: Asia-Pacific
        handlers.append(RSSHandler(
            name="Nikkei Asia", 
            perspective="Japanese / Business",
            zone="Asia-Pacific",
            rss_url="https://asia.nikkei.com/rss"
        ))
        
        handlers.append(RSSHandler(
            name="South China Morning Post", 
            perspective="Hong Kong / Independent",
            zone="Asia-Pacific",
            rss_url="https://www.scmp.com/rss/2/feed"
        ))
        
        handlers.append(RSSHandler(
            name="The Diplomat", 
            perspective="Asia-Pacific / Policy",
            zone="Asia-Pacific",
            rss_url="https://thediplomat.com/feed/"
        ))
        
        handlers.append(RSSHandler(
            name="The Australian", 
            perspective="Australian / Conservative",
            zone="Asia-Pacific",
            rss_url="https://www.theaustralian.com.au/feed"
        ))
        
        # ===== HTML-scraped sources =====
        handlers.append(HTMLScraperHandler(
            name="Press TV",
            perspective="Iranian State Media",
            zone="Mideast",
            base_url="https://www.presstv.ir",
            section_paths=['/Section/101', '/Section/10101'],
            url_pattern=r'/Detail/\d{4}/\d{2}/\d{2}/'
        ))
        
        handlers.append(HTMLScraperHandler(
            name="Al-Monitor",
            perspective="Regional Independent",
            zone="Mideast",
            base_url="https://www.al-monitor.com",
            section_paths=['/iran', '/politics', '/originals'],
            url_pattern=r'/(originals|iran|politics)/\d{4}/\d{2}/'
        ))
        
        # NEW: Latin American sources
        handlers.append(HTMLScraperHandler(
            name="El País",
            perspective="Spanish / Liberal",
            zone="Global South",
            base_url="https://elpais.com",
            section_paths=['/america', '/internacional'],
            url_pattern=r'/\d{4}/\d{2}/\d{2}/'
        ))
        
        # ===== EXPANDED Journalist handlers =====
        
        # Western (Expanded)
        handlers.append(JournalistHandler(
            name="Bari Weiss",
            perspective="Center-Right / Anti-Woke",
            zone="Western",
            url="https://www.thefp.com/author/bari-weiss",
            counterpart="Mehdi Hasan"
        ))
        
        handlers.append(JournalistHandler(
            name="Mehdi Hasan",
            perspective="Progressive / Confrontational",
            zone="Western",
            url="https://zeteo.com/",
            counterpart="Bari Weiss"
        ))
        
        handlers.append(JournalistHandler(
            name="Glenn Greenwald",
            perspective="Civil Libertarian",
            zone="Western",
            url="https://greenwald.substack.com/",
            counterpart="Matt Taibbi"
        ))
        
        handlers.append(JournalistHandler(
            name="Matt Taibbi",
            perspective="Anti-Establishment",
            zone="Western",
            url="https://taibbi.substack.com/",
            counterpart="Glenn Greenwald"
        ))
        
        handlers.append(JournalistHandler(
            name="Ken Klippenstein",
            perspective="Investigative / National Security",
            zone="Western",
            url="https://kenklippenstein.substack.com/",
            counterpart="Glenn Greenwald"
        ))
        
        handlers.append(JournalistHandler(
            name="Maureen Dowd",
            perspective="Center-Left / Witty",
            zone="Western",
            url="https://www.nytimes.com/column/maureen-dowd",
            counterpart="Ross Douthat"
        ))
        
        handlers.append(JournalistHandler(
            name="Ross Douthat",
            perspective="Conservative / Intellectual",
            zone="Western",
            url="https://www.nytimes.com/column/ross-douthat",
            counterpart="Maureen Dowd"
        ))
        
        handlers.append(JournalistHandler(
            name="Caitlin Flanagan",
            perspective="Contrarian / Culture Critic",
            zone="Western",
            url="https://www.theatlantic.com/author/caitlin-flanagan/",
            counterpart="Andrew Sullivan"
        ))
        
        handlers.append(JournalistHandler(
            name="Andrew Sullivan",
            perspective="Classical Liberal",
            zone="Western",
            url="https://andrewsullivan.substack.com/",
            counterpart="Caitlin Flanagan"
        ))
        
        # NEW: Global South journalists
        handlers.append(JournalistHandler(
            name="Arundhati Roy",
            perspective="Indian / Anti-Imperialist",
            zone="Global South",
            url="https://thewire.in/author/arundhati-roy",
            counterpart="Salman Rushdie"
        ))
        
        handlers.append(JournalistHandler(
            name="Salman Rushdie",
            perspective="Indian / Literary / Liberal",
            zone="Global South",
            url="https://www.newyorker.com/contributors/salman-rushdie",
            counterpart="Arundhati Roy"
        ))
        
        # NEW: Asia-Pacific journalists
        handlers.append(JournalistHandler(
            name="Richard McGregor",
            perspective="China Expert / Investigative",
            zone="Asia-Pacific",
            url="https://www.lowyinstitute.org/the-interpreter/contributors/richard-mcgregor",
            counterpart="John Garnaut"
        ))
        
        handlers.append(JournalistHandler(
            name="John Garnaut",
            perspective="China Critic / Investigative",
            zone="Asia-Pacific",
            url="https://www.themonthly.com.au/contributor/john-garnaut",
            counterpart="Richard McGregor"
        ))
        
        return handlers
    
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
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")
    
    async def _fetch_full_articles(self, articles: List[Dict]) -> List[Dict]:
        if not self.fetch_full:
            return articles
        
        base_handler = BaseHandler("", "", "")
        
        for i, article in enumerate(articles):
            logger.debug(f"Fetching full article {i+1}/{len(articles)}: {article['title'][:50]}...")
            full = base_handler.fetch_full_article(article['link'])
            if full:
                article['full_html'] = full['full_html']
                article['full_text'] = full['full_text']
            await asyncio.sleep(0.5)
        
        return articles
    
    async def run(self) -> Dict:
        logger.info("Running Specialist module with expanded sources...")
        
        all_articles = []
        
        for handler in self.handlers:
            try:
                articles = await handler.get_headlines(hours_back=self.days_to_look_back * 24)
                articles = articles[:self.max_articles_per_source]
                all_articles.extend(articles)
                logger.info(f"Handler {handler.name}: added {len(articles)} articles")
                await asyncio.sleep(random.uniform(0.5, 1.0))
            except Exception as e:
                logger.error(f"Handler {handler.name} failed: {e}")
        
        if self.fetch_full:
            logger.info("Fetching full article content...")
            all_articles = await self._fetch_full_articles(all_articles)
        
        output = {
            'module': 'specialist',
            'timestamp': datetime.now().isoformat(),
            'total_articles': len(all_articles),
            'articles': all_articles,
            'handlers_used': len(self.handlers)
        }
        
        self.cache['last_run'] = datetime.now().isoformat()
        self.cache['articles'] = all_articles[:100]
        self._save_cache()
        
        logger.info(f"Specialist complete: {len(all_articles)} articles from {len(self.handlers)} sources")
        return output
    
    def run_sync(self) -> Dict:
        return asyncio.run(self.run())


def get_specialist_articles(cache_dir: Path = Path('./specialist_cache'),
                            days_lookback: int = 7,
                            max_per_source: int = 2,
                            fetch_full: bool = True) -> Dict:
    specialist = SpecialistModule(
        cache_dir=cache_dir,
        days_to_look_back=days_lookback,
        max_articles_per_source=max_per_source,
        fetch_full=fetch_full
    )
    return specialist.run_sync()


if __name__ == "__main__":
    print("Specialist Module - Expanded Global Sources")
    print("=" * 50)
    print()
    
    if Document is None:
        print("⚠️  readability-lxml not installed. Using fallback extractor.")
        print("   For better extraction, run: pip install readability-lxml")
        print()
    
    results = get_specialist_articles(
        cache_dir=Path('./specialist_cache'),
        days_lookback=7,
        max_per_source=2,
        fetch_full=True
    )
    
    print(f"\n✅ Found {results['total_articles']} articles from {results['handlers_used']} sources\n")
    
    zone_counts = {}
    for article in results['articles']:
        zone = article.get('zone', 'Unknown')
        zone_counts[zone] = zone_counts.get(zone, 0) + 1
    
    print("📊 By Zone:")
    for zone, count in sorted(zone_counts.items()):
        print(f"   {zone}: {count} articles")
    
    print("\n📰 Sample Articles by Zone:")
    zones_displayed = set()
    for article in results['articles'][:20]:
        zone = article.get('zone', 'Unknown')
        if zone not in zones_displayed:
            print(f"\n   [{zone}]")
            zones_displayed.add(zone)
        print(f"      - {article['source_name']}: {article['title'][:70]}...")