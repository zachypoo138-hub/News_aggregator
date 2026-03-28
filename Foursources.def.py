#!/usr/bin/env python3
"""
Offline News Digest - Full Article Extraction
Balanced across all sources: Iranian, US, Russian, Chinese perspectives
Run before commute to download full articles for offline reading
"""

import feedparser
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from datetime import datetime, timedelta
import re
import html
from typing import List, Dict, Optional
from readability import Document
import time

# ============================================================
# ARTICLE FETCHER (Full Content Extractor)
# ============================================================
class ArticleFetcher:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'
        }
    
    def fetch_full_article(self, url: str) -> Optional[Dict]:
        """Fetch and extract full article content"""
        try:
            print(f"      📖 Fetching article...", end='', flush=True)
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
            
            print(f" ✅ ({len(text_content)} chars)")
            
            return {
                'full_html': str(soup),
                'full_text': text_content[:5000],
                'title': title or ''
            }
        except Exception as e:
            print(f" ❌ Error: {e}")
            return None


# ============================================================
# PRESS TV HANDLER (Iranian State Media)
# ============================================================
class PressTVHandler:
    def __init__(self):
        self.base_url = "https://www.presstv.ir"
        self.headers = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'}
        self.perspective = "Iranian State Media"
        self.source_name = "Press TV"
        self.sections = {'Iran': '/Section/101', 'Politics': '/Section/10101'}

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

    def parse_link_text(self, text: str) -> Dict:
        result = {'category': None, 'time_raw': None, 'title': None}
        if not text:
            return result
        category_match = re.match(r'^([A-Z\s]{3,20})\s*(.*)$', text)
        if category_match:
            potential_category = category_match.group(1).strip()
            valid_categories = ['DEFENSE', 'POLITICS', 'ECONOMY', 'ENERGY', 'WORLD',
                                'IRAN', 'CONVERSATIONS', 'CULTURE', 'SPORTS']
            if potential_category in valid_categories:
                result['category'] = potential_category
                text = category_match.group(2)
        time_match = re.search(r'(\d+\s+(?:HOUR|DAY|MINUTE)S?\s+AGO)', text, re.IGNORECASE)
        if time_match:
            result['time_raw'] = time_match.group(1)
            text = text.replace(result['time_raw'], '').strip()
        result['title'] = text.strip()
        return result

    def fetch_section(self, section_name: str, section_path: str) -> List[Dict]:
        articles = []
        url = urljoin(self.base_url, section_path)
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            article_links = soup.find_all('a', href=re.compile(r'/Detail/\d{4}/\d{2}/\d{2}/'))
            for link in article_links:
                href = link.get('href')
                full_url = urljoin(self.base_url, href)
                link_text = link.get_text().strip()
                if len(link_text) < 10:
                    continue
                parsed = self.parse_link_text(link_text)
                if not parsed['title']:
                    continue
                published_dt = self.parse_relative_time(parsed['time_raw']) if parsed['time_raw'] else None
                articles.append({
                    'title': parsed['title'],
                    'link': full_url,
                    'source': self.source_name,
                    'section': section_name,
                    'category': parsed['category'] or section_name.upper(),
                    'time_raw': parsed['time_raw'] or 'Unknown',
                    'published_dt': published_dt,
                    'perspective': self.perspective
                })
            return articles
        except Exception as e:
            print(f"  Press TV {section_name} error: {e}")
            return []

    def get_headlines(self, hours_back: int = 48) -> List[Dict]:
        all_articles = []
        cutoff = datetime.now() - timedelta(hours=hours_back)
        for section_name, section_path in self.sections.items():
            articles = self.fetch_section(section_name, section_path)
            for a in articles:
                if a['published_dt']:
                    if a['published_dt'] >= cutoff:
                        all_articles.append(a)
                else:
                    all_articles.append(a)
        return all_articles


# ============================================================
# AL-MONITOR HANDLER (Regional Independent)
# ============================================================
class AlMonitorHandler:
    def __init__(self):
        self.base_url = "https://www.al-monitor.com"
        self.headers = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'}
        self.perspective = "Regional Independent (US-based)"
        self.source_name = "Al-Monitor"
        self.sections = ['/iran', '/politics', '/originals']

    def parse_date(self, date_str: str) -> Optional[datetime]:
        if not date_str:
            return None
        formats = ['%B %d, %Y', '%b %d, %Y', '%Y-%m-%d']
        for fmt in formats:
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue
        return None

    def fetch_section(self, section_path: str) -> List[Dict]:
        articles = []
        url = urljoin(self.base_url, section_path)
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            article_links = soup.find_all('a', href=re.compile(r'/(originals|iran|politics)/\d{4}/\d{2}/'))
            for link in article_links:
                href = link.get('href')
                full_url = urljoin(self.base_url, href)
                title = link.get_text().strip()
                if not title or len(title) < 15:
                    parent = link.find_parent(['h2', 'h3', 'h4'])
                    if parent:
                        title = parent.get_text().strip()
                if not title or len(title) < 10:
                    continue
                date_elem = None
                for sibling in [link.parent, link.parent.parent if link.parent else None]:
                    if sibling:
                        date_elem = sibling.find('time') or sibling.find(class_=re.compile(r'date|time'))
                        if date_elem:
                            break
                date_str = date_elem.get_text().strip() if date_elem else None
                if date_elem and date_elem.get('datetime'):
                    date_str = date_elem.get('datetime')
                published_dt = self.parse_date(date_str) if date_str else None
                articles.append({
                    'title': title,
                    'link': full_url,
                    'source': self.source_name,
                    'section': section_path.strip('/'),
                    'time_raw': date_str or 'Unknown',
                    'published_dt': published_dt,
                    'perspective': self.perspective
                })
            return articles
        except Exception as e:
            print(f"  Al-Monitor {section_path} error: {e}")
            return []

    def get_headlines(self, hours_back: int = 48) -> List[Dict]:
        all_articles = []
        cutoff = datetime.now() - timedelta(hours=hours_back)
        for section in self.sections:
            articles = self.fetch_section(section)
            for a in articles:
                if a['published_dt']:
                    if a['published_dt'] >= cutoff:
                        all_articles.append(a)
                else:
                    all_articles.append(a)
        return all_articles


# ============================================================
# THE INTERCEPT HANDLER (US Investigative)
# ============================================================
class TheInterceptHandler:
    def __init__(self):
        self.rss_url = "https://theintercept.com/feed/?lang=en"
        self.perspective = "US Independent / Investigative"
        self.source_name = "The Intercept"

    def get_headlines(self, hours_back: int = 48) -> List[Dict]:
        articles = []
        cutoff = datetime.now() - timedelta(hours=hours_back)
        try:
            print(f"  Fetching {self.source_name} RSS...")
            feed = feedparser.parse(self.rss_url)
            for entry in feed.entries:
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
                    'source': self.source_name,
                    'section': entry.get('tags', [{'term': 'News'}])[0]['term'] if entry.get('tags') else 'General',
                    'time_raw': entry.get('published', 'Unknown'),
                    'published_dt': pub_date,
                    'summary': entry.get('summary', '')[:300],
                    'perspective': self.perspective
                })
            print(f"    Found {len(articles)} recent articles")
            return articles
        except Exception as e:
            print(f"  Error fetching {self.source_name}: {e}")
            return []


# ============================================================
# RT HANDLER (Russian State Media)
# ============================================================
class RTHandler:
    def __init__(self):
        self.rss_url = "https://www.rt.com/rss/"
        self.perspective = "Russian State Media"
        self.source_name = "RT (Russia Today)"

    def get_headlines(self, hours_back: int = 48) -> List[Dict]:
        articles = []
        cutoff = datetime.now() - timedelta(hours=hours_back)
        try:
            print(f"  Fetching {self.source_name} RSS...")
            feed = feedparser.parse(self.rss_url)
            for entry in feed.entries:
                pub_date = None
                if hasattr(entry, 'published_parsed'):
                    pub_date = datetime(*entry.published_parsed[:6])
                if pub_date and pub_date < cutoff:
                    continue
                articles.append({
                    'title': entry.title,
                    'link': entry.link,
                    'source': self.source_name,
                    'section': entry.get('tags', [{'term': 'News'}])[0]['term'] if entry.get('tags') else 'General',
                    'time_raw': entry.get('published', 'Unknown'),
                    'published_dt': pub_date,
                    'summary': entry.get('summary', '')[:300],
                    'perspective': self.perspective
                })
            print(f"    Found {len(articles)} recent articles")
            return articles
        except Exception as e:
            print(f"  Error fetching {self.source_name}: {e}")
            return []


# ============================================================
# XINHUA HANDLER (Chinese State Media)
# ============================================================
class XinhuaHandler:
    def __init__(self):
        self.rss_url = "http://www.xinhuanet.com/english/rss.xml"
        self.perspective = "Chinese State Media"
        self.source_name = "Xinhua"

    def get_headlines(self, hours_back: int = 48) -> List[Dict]:
        articles = []
        cutoff = datetime.now() - timedelta(hours=hours_back)
        try:
            print(f"  Fetching {self.source_name} RSS...")
            feed = feedparser.parse(self.rss_url)
            if feed.bozo:
                print(f"    ⚠️  Parse warning (continuing anyway)")
            for entry in feed.entries:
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
                    'source': self.source_name,
                    'section': 'World',
                    'time_raw': entry.get('published', entry.get('updated', 'Unknown')),
                    'published_dt': pub_date,
                    'summary': entry.get('summary', '')[:300],
                    'perspective': self.perspective
                })
            print(f"    Found {len(articles)} recent articles")
            return articles
        except Exception as e:
            print(f"  Error fetching {self.source_name}: {e}")
            return []


# ============================================================
# MAIN AGGREGATOR (with Balanced Article Fetching)
# ============================================================
class NewsAggregator:
    def __init__(self, fetch_full_articles: bool = True):
        self.handlers = [
            PressTVHandler(),      # Iranian state
            AlMonitorHandler(),    # Regional independent
            TheInterceptHandler(), # US investigative
            RTHandler(),           # Russian state
            XinhuaHandler(),       # Chinese state
        ]
        self.fetch_full_articles = fetch_full_articles
        self.article_fetcher = ArticleFetcher() if fetch_full_articles else None

    def collect_all(self, hours_back: int = 48, articles_per_source: int = 8) -> List[Dict]:
        """Collect articles from all sources, fetch full content balanced across sources"""
        all_articles = []

        print(f"\n{'='*60}")
        print(f"📡 Fetching news from {len(self.handlers)} sources...")
        print(f"⏱️  Filtering to last {hours_back} hours")
        if self.fetch_full_articles:
            print(f"📖 Full article extraction: {articles_per_source} articles per source")
        print('='*60)

        # First pass: collect headlines from all sources
        for handler in self.handlers:
            try:
                articles = handler.get_headlines(hours_back=hours_back)
                all_articles.extend(articles)
            except Exception as e:
                print(f"  ❌ Handler error: {e}")

        # Sort all articles by date (newest first) for the main view
        def get_sort_key(article):
            pub_dt = article.get('published_dt')
            if pub_dt is None:
                return datetime.min
            return pub_dt

        all_articles.sort(key=get_sort_key, reverse=True)

        # For full content: take top N articles from EACH source
        if self.fetch_full_articles and all_articles:
            print(f"\n📖 Selecting articles for full content...")
            
            # Group articles by source
            articles_by_source = {}
            for article in all_articles:
                source = article['source']
                if source not in articles_by_source:
                    articles_by_source[source] = []
                articles_by_source[source].append(article)
            
            # Take top N from each source (sorted by date within each source)
            articles_to_fetch = []
            for source, source_articles in articles_by_source.items():
                # Sort within source (newest first)
                source_articles.sort(key=get_sort_key, reverse=True)
                # Take top articles_per_source
                take = min(articles_per_source, len(source_articles))
                articles_to_fetch.extend(source_articles[:take])
                print(f"   {source}: fetching {take}/{len(source_articles)} articles")
            
            print(f"\n📖 Fetching full article content for {len(articles_to_fetch)} articles...")
            
            for i, article in enumerate(articles_to_fetch, 1):
                print(f"   [{i}/{len(articles_to_fetch)}] {article['source']}: {article['title'][:55]}...")
                full_content = self.article_fetcher.fetch_full_article(article['link'])
                if full_content:
                    article['full_html'] = full_content['full_html']
                    article['full_text'] = full_content['full_text']
                time.sleep(0.5)  # Be nice to servers

        print(f"\n{'='*60}")
        print(f"✅ Total headlines collected: {len(all_articles)}")
        if self.fetch_full_articles:
            with_full = sum(1 for a in all_articles if 'full_html' in a)
            print(f"📖 Full content fetched: {with_full} articles")
        print('='*60)

        return all_articles

    def generate_html(self, articles: List[Dict], output_file: str = 'offline_digest.html'):
        """Generate HTML dashboard with full articles for offline reading"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Count by source
        source_counts = {}
        for a in articles:
            source = a['source'].split(' - ')[0]
            source_counts[source] = source_counts.get(source, 0) + 1

        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Offline News Digest - {datetime.now().strftime('%Y-%m-%d')}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Georgia, serif;
            max-width: 1000px;
            margin: 0 auto;
            padding: 20px;
            background: #fafafa;
        }}
        .header {{
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
            color: white;
            padding: 30px;
            border-radius: 12px;
            margin-bottom: 30px;
            position: sticky;
            top: 0;
            z-index: 100;
        }}
        .header h1 {{ font-size: 2em; margin-bottom: 10px; }}
        .offline-badge {{
            background: #ff9800;
            color: #333;
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 0.8em;
            font-weight: bold;
            margin-top: 10px;
        }}
        .stats {{
            display: flex;
            gap: 20px;
            margin-top: 15px;
            flex-wrap: wrap;
        }}
        .stat-badge {{
            background: rgba(255,255,255,0.2);
            padding: 8px 16px;
            border-radius: 20px;
            font-size: 0.9em;
        }}
        .source-bar {{
            display: flex;
            gap: 15px;
            margin-bottom: 25px;
            flex-wrap: wrap;
            background: white;
            padding: 15px 20px;
            border-radius: 10px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            position: sticky;
            top: 140px;
            z-index: 99;
        }}
        .source-tag {{
            background: #e0e7ff;
            padding: 6px 14px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: 500;
            color: #1e3c72;
            cursor: pointer;
            transition: all 0.2s;
        }}
        .source-tag:hover {{ background: #c7d2fe; }}
        .source-tag.active {{ background: #2a5298; color: white; }}
        .article {{
            background: white;
            margin: 20px 0;
            padding: 25px;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.08);
            transition: transform 0.2s, box-shadow 0.2s;
            border-left: 4px solid #2a5298;
        }}
        .article:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(0,0,0,0.12);
        }}
        .perspective {{
            display: inline-block;
            background: #f0f0f0;
            padding: 3px 10px;
            border-radius: 15px;
            font-size: 0.7em;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-right: 10px;
        }}
        .title {{
            font-size: 1.5em;
            margin: 10px 0 12px 0;
        }}
        .title a {{
            color: #1a0dab;
            text-decoration: none;
        }}
        .title a:hover {{ text-decoration: underline; }}
        .meta {{
            color: #666;
            font-size: 0.85em;
            margin-bottom: 15px;
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            align-items: center;
        }}
        .source {{
            font-weight: bold;
            color: #2a5298;
        }}
        .article-content {{
            color: #333;
            line-height: 1.7;
            font-size: 1.05em;
            margin-top: 20px;
        }}
        .article-content img {{
            max-width: 100%;
            height: auto;
            border-radius: 8px;
            margin: 15px 0;
        }}
        .article-content p {{
            margin-bottom: 1em;
        }}
        .read-original {{
            margin-top: 20px;
            padding-top: 15px;
            border-top: 1px solid #eee;
            font-size: 0.9em;
        }}
        .no-content {{
            color: #999;
            font-style: italic;
            margin-top: 15px;
            padding: 15px;
            background: #f9f9f9;
            border-radius: 8px;
            text-align: center;
        }}
        @media (max-width: 768px) {{
            body {{ padding: 10px; }}
            .article {{ padding: 15px; }}
            .title {{ font-size: 1.3em; }}
            .source-bar {{ top: 120px; }}
        }}
    </style>
    <script>
        function filterBySource(source) {{
            const articles = document.querySelectorAll('.article');
            const tags = document.querySelectorAll('.source-tag');
            
            tags.forEach(tag => tag.classList.remove('active'));
            event.target.classList.add('active');
            
            articles.forEach(article => {{
                const articleSource = article.getAttribute('data-source');
                if (source === 'all' || articleSource === source) {{
                    article.style.display = 'block';
                }} else {{
                    article.style.display = 'none';
                }}
            }});
        }}
    </script>
</head>
<body>
    <div class="header">
        <h1>🌍 Full Spectrum News Digest</h1>
        <p>Iran · US Military · Regional Perspectives</p>
        <div class="offline-badge">📴 OFFLINE READY</div>
        <div class="stats">
            <div class="stat-badge">📅 Generated: {timestamp}</div>
            <div class="stat-badge">📄 {len(articles)} articles</div>
            <div class="stat-badge">🌍 {len(self.handlers)} sources</div>
        </div>
    </div>

    <div class="source-bar">
        <span class="source-tag active" onclick="filterBySource('all')">All Sources</span>
"""
        for source, count in sorted(source_counts.items()):
            html_content += f'<span class="source-tag" onclick="filterBySource(\'{source}\')">{source}: {count}</span>\n'

        html_content += """
    </div>
"""
        for article in articles:
            source_clean = article['source'].split(' - ')[0]
            has_full = 'full_html' in article
            html_content += f"""
    <div class="article" data-source="{source_clean}">
        <div class="meta">
            <span class="source">{html.escape(article['source'])}</span>
            <span class="perspective">{html.escape(article.get('perspective', 'General'))}</span>
            <span>📅 {article.get('time_raw', 'Unknown')}</span>
        </div>
        <div class="title">
            <a href="{article['link']}" target="_blank">{html.escape(article['title'])}</a>
        </div>
"""
            if has_full and article.get('full_html'):
                html_content += f"""
        <div class="article-content">
            {article['full_html']}
        </div>
        <div class="read-original">
            🔗 <a href="{article['link']}" target="_blank">Read original on {article['source']}</a>
        </div>
"""
            else:
                html_content += f"""
        <div class="no-content">
            📡 Full article not available offline.<br>
            <a href="{article['link']}" target="_blank">Click here to read online</a>
        </div>
"""
            html_content += """
    </div>
"""
        html_content += """
</body>
</html>
"""
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)

        print(f"\n✨ Generated {output_file}")
        return output_file


# ============================================================
# RUN
# ============================================================
def main():
    aggregator = NewsAggregator(fetch_full_articles=True)
    articles = aggregator.collect_all(hours_back=48, articles_per_source=8)  # 8 per source = ~40 total
    output_file = aggregator.generate_html(articles)

    print(f"\n🚀 Done! Open {output_file} in your browser.")
    print(f"   This file contains full articles — you can read it offline.")
    print(f"\n📁 File location: {output_file}")

    print("\n📊 Summary by source:")
    source_counts = {}
    with_full_counts = {}
    for a in articles:
        src = a['source'].split(' - ')[0]
        source_counts[src] = source_counts.get(src, 0) + 1
        if 'full_html' in a:
            with_full_counts[src] = with_full_counts.get(src, 0) + 1
    for src, count in sorted(source_counts.items()):
        with_full = with_full_counts.get(src, 0)
        print(f"   {src}: {count} headlines ({with_full} with full content)")

if __name__ == "__main__":
    main()