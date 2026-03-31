#!/usr/bin/env python3
"""
harvester.py - Full article extraction with readability
"""

import re
import time
import random
import logging
from typing import Dict, Optional, List
from urllib.parse import urlparse, parse_qs, urljoin
from urllib.request import Request, urlopen, build_opener, HTTPHandler, HTTPSHandler
from urllib.error import URLError, HTTPError
import socket
import ssl
from pathlib import Path

import requests
from bs4 import BeautifulSoup

try:
    from readability import Document
    HAS_READABILITY = True
except ImportError:
    HAS_READABILITY = False

from ..config import Settings

logger = logging.getLogger(__name__)


class ArticleHarvester:
    """
    Robust article harvester with readability extraction
    """
    
    def __init__(self, 
                 timeout: int = None,
                 min_content_length: int = None):
        self.timeout = timeout or Settings.HARVEST_TIMEOUT
        self.min_content_length = min_content_length or Settings.MIN_CONTENT_LENGTH
        self.request_count = 0
    
    def _get_headers(self) -> Dict[str, str]:
        """Generate realistic headers with rotation"""
        self.request_count += 1
        idx = self.request_count % len(Settings.USER_AGENTS)
        return {
            'User-Agent': Settings.USER_AGENTS[idx],
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Connection': 'keep-alive',
            'DNT': '1',
        }
    
    def _resolve_redirects(self, url: str) -> Optional[str]:
        """Resolve URL redirects (Google, DDG, etc.)"""
        parsed = urlparse(url)
        
        # Google redirect
        if 'google.com' in parsed.netloc and '/url?' in url:
            query_params = parse_qs(parsed.query)
            if 'q' in query_params:
                return query_params['q'][0]
        
        # DuckDuckGo redirect
        if 'duckduckgo.com' in parsed.netloc:
            import re
            match = re.search(r'uddg=([^&]+)', url)
            if match:
                from urllib.parse import unquote
                return unquote(match.group(1))
        
        # Try HEAD request to follow redirects
        try:
            headers = self._get_headers()
            request = Request(url, headers=headers, method='HEAD')
            response = urlopen(request, timeout=self.timeout)
            final_url = response.geturl()
            response.close()
            return final_url
        except HTTPError as e:
            if e.code in [301, 302, 303, 307, 308]:
                location = e.headers.get('Location')
                if location:
                    return urljoin(url, location)
        except:
            pass
        
        return url
    
    def _fetch_content(self, url: str) -> Optional[str]:
        """Fetch HTML content with anti-bot measures"""
        time.sleep(random.uniform(0.5, 1.5))
        
        headers = self._get_headers()
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        
        opener = build_opener(HTTPHandler, HTTPSHandler)
        socket.setdefaulttimeout(self.timeout)
        
        try:
            request = Request(url, headers=headers)
            response = opener.open(request, timeout=self.timeout)
            content = response.read()
            
            encoding = response.headers.get_content_charset()
            if not encoding:
                encoding = 'utf-8'
            
            try:
                html_content = content.decode(encoding)
            except UnicodeDecodeError:
                html_content = content.decode('utf-8', errors='ignore')
            
            response.close()
            return html_content
            
        except Exception as e:
            logger.debug(f"Fetch error for {url}: {e}")
            return None
    
    def _extract_with_readability(self, html: str, url: str) -> Optional[Dict]:
        """Extract using readability-lxml (best quality)"""
        if not HAS_READABILITY:
            return None
        
        try:
            doc = Document(html)
            title = doc.title()
            content = doc.summary()
            
            soup = BeautifulSoup(content, 'html.parser')
            for tag in soup.find_all(['script', 'style', 'iframe', 'noscript']):
                tag.decompose()
            
            text = soup.get_text()
            text = re.sub(r'\n\s*\n', '\n\n', text).strip()
            
            if len(text) < self.min_content_length:
                return None
            
            return {
                'title': title or "Untitled",
                'content': text[:10000],
                'full_html': str(soup)
            }
        except Exception as e:
            logger.debug(f"Readability extraction failed: {e}")
            return None
    
    def _extract_fallback(self, html: str, url: str) -> Optional[Dict]:
        """Fallback extraction using BeautifulSoup"""
        soup = BeautifulSoup(html, 'html.parser')
        
        # Remove unwanted elements
        for tag in soup.find_all(['script', 'style', 'iframe', 'noscript', 'nav', 'header', 'footer']):
            tag.decompose()
        
        # Remove ads
        ad_patterns = ['ad', 'ads', 'advert', 'sponsor', 'promo', 'banner']
        for pattern in ad_patterns:
            for elem in soup.find_all(class_=re.compile(pattern, re.I)):
                elem.decompose()
        
        # Find content container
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
        
        # Extract title
        title = None
        if soup.title and soup.title.string:
            title = soup.title.string.strip()
        if not title:
            h1 = soup.find('h1')
            title = h1.get_text().strip() if h1 else "Untitled"
        
        # Extract paragraphs
        paragraphs = []
        for p in content_div.find_all('p'):
            text = p.get_text().strip()
            if len(text) > 40 and not re.match(r'^[\d\W]+$', text):
                paragraphs.append(re.sub(r'\s+', ' ', text))
        
        content = '\n\n'.join(paragraphs) if paragraphs else content_div.get_text()
        content = re.sub(r'\n\s*\n', '\n\n', content).strip()
        
        if len(content) < self.min_content_length:
            return None
        
        return {
            'title': title,
            'content': content[:10000],
            'full_html': str(content_div)
        }
    
    def harvest(self, url: str) -> Optional[Dict[str, str]]:
        """
        Main harvest method - extracts full article
        Returns: {'title': str, 'content': str, 'source': str, 'url': str}
        """
        logger.debug(f"Harvesting: {url}")
        
        # Resolve redirects
        final_url = self._resolve_redirects(url)
        if not final_url:
            return None
        
        # Fetch content
        html = self._fetch_content(final_url)
        if not html:
            return None
        
        # Extract with readability (preferred) or fallback
        article = self._extract_with_readability(html, final_url)
        if not article:
            article = self._extract_fallback(html, final_url)
        
        if not article:
            return None
        
        # Extract source from URL
        try:
            parsed = urlparse(final_url)
            domain = parsed.netloc.replace('www.', '')
            source = domain.split('.')[0].title()
        except:
            source = "Unknown"
        
        return {
            'title': article['title'],
            'content': article['content'],
            'source': source,
            'url': final_url
        }


def harvest_article(url: str) -> Optional[Dict]:
    """Convenience function"""
    harvester = ArticleHarvester()
    return harvester.harvest(url)