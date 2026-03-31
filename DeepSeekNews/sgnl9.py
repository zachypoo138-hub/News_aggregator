#!/usr/bin/env python3
"""
SGNL-9 Global Intelligence Kiosk
Complete single-file version - runs immediately with no import errors
"""

import sys
import os
import re
import json
import time
import random
import asyncio
import logging
import socket
import ssl
from collections import Counter
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse, quote_plus, unquote, urljoin, parse_qs
from urllib.request import Request, urlopen, build_opener, HTTPHandler, HTTPSHandler
from urllib.error import URLError, HTTPError

import aiohttp
import requests
import feedparser
from bs4 import BeautifulSoup

# Try to import readability (optional, falls back to BeautifulSoup)
try:
    from readability import Document
    HAS_READABILITY = True
except ImportError:
    HAS_READABILITY = False

# ============================================================
# CONFIGURATION
# ============================================================

# Create data and output directories
DATA_DIR = Path("./data")
OUTPUT_DIR = Path("./output")
DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# World Zones - 5-Zone System
WORLD_ZONES = {
    "Western": {
        "order": 1,
        "color": "#2a5298",
        "sources": ["The Intercept", "Reuters", "AP News", "The Guardian"],
        "search_terms": ["theintercept.com", "reuters.com", "apnews.com", "theguardian.com"],
    },
    "Eurasia": {
        "order": 2,
        "color": "#8b0000",
        "sources": ["RT", "Xinhua", "TASS"],
        "search_terms": ["rt.com", "xinhuanet.com", "tass.com"],
    },
    "Mideast": {
        "order": 3,
        "color": "#2e8b57",
        "sources": ["Al Jazeera", "Middle East Eye"],
        "search_terms": ["aljazeera.com", "middleeasteye.net"],
    },
    "Global South": {
        "order": 4,
        "color": "#cd853f",
        "sources": ["The Wire", "Daily Maverick"],
        "search_terms": ["thewire.in", "dailymaverick.co.za"],
    },
    "Asia-Pacific": {
        "order": 5,
        "color": "#4682b4",
        "sources": ["Nikkei Asia", "SCMP"],
        "search_terms": ["asia.nikkei.com", "scmp.com"],
    },
}

# Curated journalists
JOURNALISTS = [
    {"name": "Bari Weiss", "zone": "Western", "url": "https://www.thefp.com/author/bari-weiss", "perspective": "Center-Right", "counterpart": "Mehdi Hasan"},
    {"name": "Mehdi Hasan", "zone": "Western", "url": "https://zeteo.com/", "perspective": "Progressive", "counterpart": "Bari Weiss"},
    {"name": "Glenn Greenwald", "zone": "Western", "url": "https://greenwald.substack.com/", "perspective": "Civil Libertarian", "counterpart": "Matt Taibbi"},
    {"name": "Matt Taibbi", "zone": "Western", "url": "https://taibbi.substack.com/", "perspective": "Anti-Establishment", "counterpart": "Glenn Greenwald"},
    {"name": "Ken Klippenstein", "zone": "Western", "url": "https://kenklippenstein.substack.com/", "perspective": "Investigative", "counterpart": "Glenn Greenwald"},
    {"name": "Maureen Dowd", "zone": "Western", "url": "https://www.nytimes.com/column/maureen-dowd", "perspective": "Center-Left", "counterpart": "Ross Douthat"},
    {"name": "Ross Douthat", "zone": "Western", "url": "https://www.nytimes.com/column/ross-douthat", "perspective": "Conservative", "counterpart": "Maureen Dowd"},
    {"name": "Arundhati Roy", "zone": "Global South", "url": "https://thewire.in/author/arundhati-roy", "perspective": "Anti-Imperialist", "counterpart": "Salman Rushdie"},
]

# RSS Sources
RSS_SOURCES = [
    {"name": "The Intercept", "zone": "Western", "perspective": "Investigative", "url": "https://theintercept.com/feed/?lang=en"},
    {"name": "ProPublica", "zone": "Western", "perspective": "Investigative", "url": "https://www.propublica.org/feeds/propublica/main"},
    {"name": "RT", "zone": "Eurasia", "perspective": "Russian State", "url": "https://www.rt.com/rss/"},
    {"name": "Xinhua", "zone": "Eurasia", "perspective": "Chinese State", "url": "http://www.xinhuanet.com/english/rss.xml"},
    {"name": "Al Jazeera", "zone": "Mideast", "perspective": "Pan-Arab", "url": "https://www.aljazeera.com/xml/rss/all.xml"},
    {"name": "The Wire", "zone": "Global South", "perspective": "Indian Progressive", "url": "https://thewire.in/feed"},
    {"name": "Nikkei Asia", "zone": "Asia-Pacific", "perspective": "Japanese Business", "url": "https://asia.nikkei.com/rss"},
]

# Wire feeds for Pulse
PULSE_WIRE_FEEDS = [
    "https://apnews.com/hub/world-news.rss",
    "https://feeds.bbci.co.uk/news/world/rss.xml",
]

# Settings
class Settings:
    HARVEST_TIMEOUT = 15
    MIN_CONTENT_LENGTH = 300
    MAX_ARTICLES_PER_SOURCE = 2
    FRESHNESS_HOURS = 48
    SCOUT_MAX_RESULTS_PER_ZONE = 3
    USER_AGENTS = [
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (X11; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/121.0',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    ]
    
    @classmethod
    def get_headers(cls):
        return {
            'User-Agent': random.choice(cls.USER_AGENTS),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================
# PULSE MODULE
# ============================================================

class Pulse:
    def __init__(self):
        self.blacklist = {'video', 'watch', 'photo', 'images', 'back', 'latest', 
                          'march', 'april', 'may', 'june', 'july', 'august',
                          'today', 'yesterday', 'week', 'month'}
    
    def get_trends(self):
        headlines = []
        for feed_url in PULSE_WIRE_FEEDS:
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:30]:
                    headlines.append(entry.title)
            except:
                continue
        
        all_words = []
        for h in headlines:
            found = re.findall(r'\b[A-Z][a-z]{3,}\b', h)
            all_words.extend([w for w in found if w.lower() not in self.blacklist])
        
        top = Counter(all_words).most_common(10)
        
        results = []
        for entity, _ in top:
            for h in headlines:
                if entity in h:
                    results.append({"entity": entity, "headline": h[:80]})
                    break
        
        return results[:8]
    
    def display_menu(self, menu):
        print("\n" + "═" * 60)
        print("   🌍 THE PULSE: GLOBAL TRENDS")
        print("═" * 60)
        for i, item in enumerate(menu, 1):
            print(f" {i:2}. {item['entity']} — {item['headline']}")
        print("\n" + "─" * 60)
    
    def get_selection(self, menu):
        self.display_menu(menu)
        choice = input("Select topic (number): ").strip()
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(menu):
                return menu[idx]['entity']
        except:
            pass
        return menu[0]['entity'] if menu else "World News"


# ============================================================
# HARVESTER MODULE
# ============================================================

class ArticleHarvester:
    def __init__(self):
        self.timeout = Settings.HARVEST_TIMEOUT
        self.min_length = Settings.MIN_CONTENT_LENGTH
        self.request_count = 0
    
    def _get_headers(self):
        self.request_count += 1
        return {
            'User-Agent': Settings.USER_AGENTS[self.request_count % len(Settings.USER_AGENTS)],
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }
    
    def _resolve_redirects(self, url):
        parsed = urlparse(url)
        if 'google.com' in parsed.netloc and '/url?' in url:
            params = parse_qs(parsed.query)
            if 'q' in params:
                return params['q'][0]
        return url
    
    def _fetch_content(self, url):
        time.sleep(random.uniform(0.5, 1.0))
        headers = self._get_headers()
        try:
            req = Request(url, headers=headers)
            response = urlopen(req, timeout=self.timeout)
            content = response.read()
            response.close()
            try:
                return content.decode('utf-8')
            except:
                return content.decode('utf-8', errors='ignore')
        except Exception as e:
            logger.debug(f"Fetch error: {e}")
            return None
    
    def _extract_content(self, html):
        soup = BeautifulSoup(html, 'html.parser')
        
        for tag in soup.find_all(['script', 'style', 'iframe', 'noscript', 'nav', 'header', 'footer']):
            tag.decompose()
        
        container = None
        for selector in ['article', 'main', '.content', '.article-body', '.post-content', '#content']:
            if selector.startswith('.'):
                container = soup.find(class_=selector[1:])
            elif selector.startswith('#'):
                container = soup.find(id=selector[1:])
            else:
                container = soup.find(selector)
            if container:
                break
        
        if not container:
            container = soup.find('body')
        
        if not container:
            return None
        
        paragraphs = []
        for p in container.find_all('p'):
            text = p.get_text().strip()
            if len(text) > 40:
                paragraphs.append(re.sub(r'\s+', ' ', text))
        
        content = '\n\n'.join(paragraphs) if paragraphs else container.get_text()
        content = re.sub(r'\n\s*\n', '\n\n', content).strip()
        
        return content if len(content) > self.min_length else None
    
    def harvest(self, url):
        final_url = self._resolve_redirects(url)
        html = self._fetch_content(final_url)
        if not html:
            return None
        
        soup = BeautifulSoup(html, 'html.parser')
        
        title = None
        if soup.title and soup.title.string:
            title = soup.title.string.strip()
        if not title:
            h1 = soup.find('h1')
            title = h1.get_text().strip() if h1 else "Untitled"
        
        content = self._extract_content(html)
        if not content:
            return None
        
        try:
            parsed = urlparse(final_url)
            source = parsed.netloc.replace('www.', '').split('.')[0].title()
        except:
            source = "Unknown"
        
        return {
            'title': title[:200],
            'content': content[:10000],
            'source': source,
            'url': final_url
        }


# ============================================================
# SCOUT MODULE
# ============================================================

class ScoutModule:
    def __init__(self):
        self.max_results = Settings.SCOUT_MAX_RESULTS_PER_ZONE
    
    def _extract_real_url(self, ddg_url):
        if not ddg_url:
            return None
        if 'duckduckgo.com' in ddg_url:
            match = re.search(r'uddg=([^&]+)', ddg_url)
            if match:
                return unquote(match.group(1))
        return ddg_url
    
    async def _search_ddg(self, query, site_filter):
        search_query = f"{query} site:{site_filter}"
        url = f"https://lite.duckduckgo.com/lite/?q={quote_plus(search_query)}"
        
        headers = {'User-Agent': random.choice(Settings.USER_AGENTS)}
        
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
                        if href.startswith('/'):
                            continue
                        real_url = self._extract_real_url(href)
                        if real_url and site_filter in real_url:
                            title = link.get_text(strip=True)
                            if title and len(title) > 10:
                                results.append((real_url, title[:200]))
                                if len(results) >= self.max_results:
                                    break
                    return results
        except Exception as e:
            logger.debug(f"DDG search error: {e}")
            return []
    
    async def scout(self, topic):
        all_results = []
        
        for zone_name, zone in WORLD_ZONES.items():
            zone_results = []
            for source_name, domain in zip(zone['sources'], zone['search_terms']):
                try:
                    results = await self._search_ddg(topic, domain)
                    for url, title in results[:self.max_results]:
                        zone_results.append((url, source_name, zone_name))
                    await asyncio.sleep(0.5)
                except Exception as e:
                    logger.debug(f"Search error for {domain}: {e}")
                    continue
            all_results.extend(zone_results[:self.max_results])
            print(f"   {zone_name}: {len(zone_results[:self.max_results])} results")
        
        return all_results
    
    def scout_sync(self, topic):
        return asyncio.run(self.scout(topic))


# ============================================================
# SPECIALIST MODULE
# ============================================================

class SpecialistModule:
    def __init__(self):
        self.max_per_source = Settings.MAX_ARTICLES_PER_SOURCE
    
    async def _fetch(self, url):
        headers = Settings.get_headers()
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=15) as response:
                    if response.status == 200:
                        return await response.text()
        except Exception as e:
            logger.debug(f"Fetch error for {url}: {e}")
        return None
    
    async def _scrape_rss(self, source):
        articles = []
        try:
            loop = asyncio.get_event_loop()
            feed = await loop.run_in_executor(None, feedparser.parse, source['url'])
            for entry in feed.entries[:10]:
                articles.append({
                    'title': entry.title,
                    'link': entry.link,
                    'source_name': source['name'],
                    'perspective': source['perspective'],
                    'zone': source['zone'],
                    'time_raw': entry.get('published', 'Recent'),
                    'full_text': entry.get('summary', '')[:500],
                })
        except Exception as e:
            logger.debug(f"RSS error for {source['name']}: {e}")
        return articles[:self.max_per_source]
    
    async def _scrape_journalist(self, journo):
        articles = []
        html = await self._fetch(journo['url'])
        if not html:
            return []
        
        soup = BeautifulSoup(html, 'html.parser')
        
        if 'substack.com' in journo['url']:
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                if '/p/' in href:
                    title = link.get_text(strip=True)
                    if not title or len(title) < 10:
                        parent = link.find_parent(['h2', 'h3'])
                        title = parent.get_text(strip=True) if parent else title
                    if title and len(title) > 10:
                        full_url = href if href.startswith('http') else f"https:{href}" if href.startswith('//') else urljoin(journo['url'], href)
                        articles.append({
                            'title': title[:200],
                            'link': full_url,
                            'source_name': journo['name'],
                            'perspective': journo['perspective'],
                            'zone': journo['zone'],
                            'counterpart': journo.get('counterpart'),
                            'time_raw': 'Recent',
                            'full_text': '',
                        })
        elif 'nytimes.com' in journo['url']:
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
                            'source_name': journo['name'],
                            'perspective': journo['perspective'],
                            'zone': journo['zone'],
                            'counterpart': journo.get('counterpart'),
                            'time_raw': 'Recent',
                            'full_text': '',
                        })
        
        return articles[:self.max_per_source]
    
    async def run(self):
        all_articles = []
        
        for source in RSS_SOURCES:
            articles = await self._scrape_rss(source)
            all_articles.extend(articles)
            await asyncio.sleep(0.5)
        
        for journo in JOURNALISTS:
            articles = await self._scrape_journalist(journo)
            all_articles.extend(articles)
            await asyncio.sleep(0.5)
        
        return {'articles': all_articles}
    
    def run_sync(self):
        return asyncio.run(self.run())


# ============================================================
# STYLER MODULE
# ============================================================

class SGNL9Styler:
    def __init__(self):
        self.bg_color = "#fdfbf7"
        self.accent = "#a32a2a"
    
    def generate(self, articles, topic=None):
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M')
        sorted_zones = sorted(WORLD_ZONES.keys(), key=lambda z: WORLD_ZONES[z]["order"])
        
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>SGNL-9{': ' + topic if topic else ''}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Georgia', serif;
            background: {self.bg_color};
            color: #1a1a1a;
            line-height: 1.6;
        }}
        .header {{
            padding: 40px 20px;
            text-align: center;
            border-bottom: 2px solid #1a1a1a;
            background: white;
        }}
        .logo {{
            font-size: 2.5rem;
            font-weight: 900;
            letter-spacing: -1px;
        }}
        .nav-bar {{
            display: flex;
            justify-content: center;
            background: #1a1a1a;
            position: sticky;
            top: 0;
            flex-wrap: wrap;
        }}
        .nav-btn {{
            padding: 12px 20px;
            color: white;
            cursor: pointer;
            border: none;
            background: none;
            font-family: inherit;
        }}
        .nav-btn.active {{
            background: {self.accent};
        }}
        .content-wrapper {{ max-width: 800px; margin: 0 auto; padding: 20px; }}
        .zone-content {{ display: none; }}
        .zone-content.active {{ display: block; }}
        .entry {{
            margin-bottom: 40px;
            padding-bottom: 20px;
            border-bottom: 1px solid #ddd;
        }}
        .entry-meta {{
            font-size: 0.75rem;
            color: #666;
            text-transform: uppercase;
        }}
        .entry-title {{
            font-size: 1.5rem;
            font-weight: bold;
            margin: 10px 0;
        }}
        .entry-body {{
            background: white;
            padding: 25px;
            border-left: 4px solid {self.accent};
            margin: 20px 0;
            white-space: pre-wrap;
        }}
        .entry-link a {{
            color: {self.accent};
            text-decoration: none;
        }}
        .footer {{
            text-align: center;
            padding: 30px;
            color: #666;
            border-top: 1px solid #ddd;
        }}
        @media (max-width: 600px) {{
            .entry-title {{ font-size: 1.3rem; }}
            .entry-body {{ padding: 15px; }}
            .nav-btn {{ padding: 10px 12px; font-size: 0.7rem; }}
        }}
    </style>
</head>
<body>
    <div class="header">
        <div class="logo">SGNL-9</div>
        <div style="margin-top: 10px; font-size: 0.8rem;">{timestamp}</div>
    </div>
    <div class="nav-bar">
"""
        for i, zone in enumerate(sorted_zones):
            active = 'active' if i == 0 else ''
            html += f'<button class="nav-btn {active}" onclick="showZone(\'{zone}\')">{zone}</button>'
        
        html += """
    </div>
    <div class="content-wrapper">
"""
        for zone in sorted_zones:
            zone_articles = [a for a in articles if a.get('zone') == zone]
            active = 'active' if zone == sorted_zones[0] else ''
            html += f'<div id="zone-{zone}" class="zone-content {active}">'
            
            if not zone_articles:
                html += '<div style="text-align:center; padding:60px; color:#666;">📡 No signals detected</div>'
            else:
                for art in zone_articles:
                    art_id = str(hash(art.get('url', '')))[:8]
                    title = art.get('title', 'Untitled')
                    source = art.get('source', 'Unknown')
                    zone_name = art.get('zone', '')
                    pub_date = art.get('pub_date', 'Recent')
                    url_link = art.get('url', '#')
                    content = art.get('content', '')
                    
                    # Escape HTML special characters
                    title = title.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                    source = source.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                    
                    html += f"""
                <div class="entry">
                    <div class="entry-meta">{source} / {zone_name} / {pub_date}</div>
                    <div class="entry-title">{title}</div>
                    <div id="body-{art_id}" class="entry-body" style="display:none;">{content[:5000]}</div>
                    <div id="link-{art_id}" class="entry-link">
                        <a href="javascript:toggle('{art_id}')">📖 READ FULL ARTICLE</a>
                        <span style="margin-left:15px;">↗ <a href="{url_link}" target="_blank">Source</a></span>
                    </div>
                </div>
"""
            html += '</div>'
        
        html += f"""
    </div>
    <div class="footer">SGNL-9 • Global Intelligence Kiosk</div>
    <script>
        function showZone(zoneId) {{
            document.querySelectorAll('.zone-content').forEach(z => z.classList.remove('active'));
            document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
            document.getElementById('zone-' + zoneId).classList.add('active');
            event.target.classList.add('active');
        }}
        function toggle(id) {{
            var body = document.getElementById('body-' + id);
            var link = document.getElementById('link-' + id);
            if (body.style.display === 'none') {{
                body.style.display = 'block';
                link.style.display = 'none';
            }} else {{
                body.style.display = 'none';
                link.style.display = 'block';
            }}
        }}
    </script>
</body>
</html>
"""
        output_file = OUTPUT_DIR / f"sgnl9_{datetime.now().strftime('%Y%m%d_%H%M')}.html"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)
        
        return output_file


# ============================================================
# MAIN KIOSK CONTROLLER
# ============================================================

class GlobalKiosk:
    def __init__(self):
        self.articles = []
    
    def run(self, topic=None, interactive=True):
        print("\n" + "═" * 70)
        print("   🌍 GLOBAL INTELLIGENCE KIOSK — SGNL-9")
        print("═" * 70 + "\n")
        
        # Phase 1: Pulse
        if not topic:
            print("📡 PHASE 1: PULSE — Scanning trends...")
            pulse = Pulse()
            trends = pulse.get_trends()
            if trends and interactive:
                topic = pulse.get_selection(trends)
                print(f"\n   🎯 Selected: {topic}")
            elif trends:
                topic = trends[0]['entity']
                print(f"\n   🎯 Top trend: {topic}")
            else:
                topic = "World News"
                print(f"\n   🎯 Using default: {topic}")
        
        # Phase 2: Specialist
        print(f"\n🎯 PHASE 2: SPECIALIST — Curated voices...")
        specialist = SpecialistModule()
        spec_results = specialist.run_sync()
        
        for art in spec_results.get('articles', []):
            self.articles.append({
                'title': art.get('title', 'Untitled'),
                'content': art.get('full_text', art.get('summary', '')),
                'source': f"🎙️ {art['source_name']}",
                'zone': art.get('zone', 'Western'),
                'url': art.get('link', ''),
                'pub_date': art.get('time_raw', 'Recent')
            })
        print(f"   ✅ Added {len(spec_results.get('articles', []))} specialist articles")
        
        # Phase 3: Scout
        print(f"\n🔭 PHASE 3: SCOUT — Discovering '{topic}'...")
        scout = ScoutModule()
        scouted = scout.scout_sync(topic)
        print(f"   Found {len(scouted)} URLs to harvest")
        
        # Phase 4: Harvester
        print(f"\n🚜 PHASE 4: HARVESTER — Extracting content...")
        harvester = ArticleHarvester()
        harvested = 0
        skipped = 0
        
        for i, (url, source, zone) in enumerate(scouted, 1):
            if any(url == a.get('url') for a in self.articles):
                skipped += 1
                print(f"   [{i}/{len(scouted)}] {source} — ⏭️  skipped (already in specialist)")
                continue
            
            print(f"   [{i}/{len(scouted)}] {source}...", end=' ', flush=True)
            article = harvester.harvest(url)
            if article and article.get('content'):
                self.articles.append({
                    'title': article['title'],
                    'content': article['content'],
                    'source': source,
                    'zone': zone,
                    'url': url,
                    'pub_date': datetime.now().strftime('%Y-%m-%d')
                })
                harvested += 1
                print("✅")
            else:
                print("❌")
        
        print(f"\n   📊 Summary: {harvested} harvested, {skipped} skipped")
        
        # Phase 5: Styler
        print(f"\n🎨 PHASE 5: STYLER — Generating briefing...")
        if self.articles:
            styler = SGNL9Styler()
            output_path = styler.generate(self.articles, topic)
            
            print("\n" + "═" * 70)
            print(f"   ✅ BRIEFING COMPLETE")
            print(f"   📁 Output: {output_path}")
            
            # Zone distribution
            zone_counts = {}
            for a in self.articles:
                z = a.get('zone', 'Unknown')
                zone_counts[z] = zone_counts.get(z, 0) + 1
            print("\n   🌍 Zone Distribution:")
            for zone in WORLD_ZONES.keys():
                count = zone_counts.get(zone, 0)
                bar = '█' * min(count, 20)
                print(f"      {zone:15}: {bar} {count}")
            print("═" * 70)
            return output_path
        else:
            print("   ❌ No articles found!")
            return None


# ============================================================
# ENTRY POINT
# ============================================================

def main():
    import argparse
    parser = argparse.ArgumentParser(description="SGNL-9 Global Intelligence Kiosk")
    parser.add_argument("topic", nargs="?", help="Topic to scout (optional, uses Pulse if omitted)")
    parser.add_argument("--no-interactive", action="store_true", help="Skip interactive Pulse menu")
    
    args = parser.parse_args()
    
    kiosk = GlobalKiosk()
    result = kiosk.run(
        topic=args.topic,
        interactive=not args.no_interactive
    )
    
    if result:
        print(f"\n✨ Done! Open: {result}")


if __name__ == "__main__":
    main()