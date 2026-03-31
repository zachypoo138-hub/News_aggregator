#!/usr/bin/env python3
"""
harvest.py - Robust Article Harvester with Enhanced Fallback Extraction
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

from bs4 import BeautifulSoup

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ArticleHarvester:
    """Robust article harvester with multiple extraction strategies"""
    
    def __init__(self, 
                 timeout: int = 15,
                 min_content_length: int = 300):
        self.timeout = timeout
        self.min_content_length = min_content_length
        self.request_count = 0
        
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0',
        ]
        
        self.accept_headers = [
            'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        ]
    
    def _get_headers(self) -> Dict[str, str]:
        """Generate realistic headers"""
        self.request_count += 1
        return {
            'User-Agent': self.user_agents[self.request_count % len(self.user_agents)],
            'Accept': random.choice(self.accept_headers),
            'Accept-Language': 'en-US,en;q=0.9',
            'Connection': 'keep-alive',
            'DNT': '1',
        }
    
    def _resolve_redirects(self, url: str) -> Optional[str]:
        """Resolve URL redirects"""
        logger.debug(f"Resolving redirects for: {url}")
        
        parsed = urlparse(url)
        if 'google.com' in parsed.netloc and '/url?' in url:
            query_params = parse_qs(parsed.query)
            if 'q' in query_params:
                actual_url = query_params['q'][0]
                logger.debug(f"Extracted from Google redirect: {actual_url}")
                return actual_url
        
        try:
            headers = self._get_headers()
            request = Request(url, headers=headers, method='HEAD')
            
            try:
                response = urlopen(request, timeout=self.timeout)
                final_url = response.geturl()
                response.close()
                return final_url
            except HTTPError as e:
                if e.code in [301, 302, 303, 307, 308]:
                    location = e.headers.get('Location')
                    if location:
                        return urljoin(url, location)
                raise
        except Exception as e:
            logger.warning(f"Redirect resolution failed: {e}")
            return url
    
    def _fetch_content(self, url: str) -> Optional[str]:
        """Fetch HTML content"""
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
            logger.error(f"Fetch error: {e}")
            return None
    
    def _extract_title(self, soup: BeautifulSoup, url: str) -> Optional[str]:
        """Extract title with multiple strategies"""
        # Try standard title first
        if soup.title and soup.title.string:
            title = soup.title.string.strip()
            if title and len(title) > 3:
                return title
        
        # Try meta tags
        meta_selectors = [
            ('meta', 'property', 'og:title'),
            ('meta', 'name', 'twitter:title'),
            ('meta', 'name', 'title'),
        ]
        
        for tag, attr, value in meta_selectors:
            elem = soup.find(tag, attrs={attr: value})
            if elem and elem.get('content'):
                title = elem['content'].strip()
                if title:
                    return title
        
        # Try H1
        h1 = soup.find('h1')
        if h1:
            title = h1.get_text().strip()
            if title:
                return title
        
        # Fallback: use URL
        try:
            parsed = urlparse(url)
            path = parsed.path.strip('/')
            if path:
                last_part = path.split('/')[-1].replace('-', ' ').replace('_', ' ').replace('.html', '')
                if last_part and len(last_part) > 5:
                    return last_part.title()
        except:
            pass
        
        return "Untitled Article"
    
    def _extract_content_enhanced(self, soup: BeautifulSoup) -> Optional[str]:
        """
        Enhanced content extraction with multiple fallback strategies
        """
        # Remove unwanted elements - be less aggressive
        for element in soup.find_all(['script', 'style', 'noscript', 'iframe']):
            element.decompose()
        
        # More selective ad removal - only remove if explicitly ad containers
        ad_patterns = ['ad-container', 'ad-wrapper', 'advertisement', 'sponsored-content']
        for pattern in ad_patterns:
            for elem in soup.find_all(class_=re.compile(pattern, re.I)):
                elem.decompose()
            for elem in soup.find_all(id=re.compile(pattern, re.I)):
                elem.decompose()
        
        # Strategy 1: Standard article containers
        content_selectors = [
            'article',
            '[role="main"]',
            'main',
            '.article-body',
            '.story-body',
            '.post-content',
            '.entry-content',
            '.content',
            '#content',
            '.main-content',
        ]
        
        content_container = None
        for selector in content_selectors:
            try:
                if selector.startswith('.'):
                    container = soup.find(class_=selector[1:])
                elif selector.startswith('#'):
                    container = soup.find(id=selector[1:])
                else:
                    container = soup.find(selector)
                
                if container and container.get_text(strip=True):
                    content_container = container
                    logger.debug(f"Found content with selector: {selector}")
                    break
            except Exception:
                continue
        
        # Strategy 2: If no container found, try to find all content sections
        if not content_container:
            logger.debug("No standard container found, looking for all content sections")
            
            # Look for multiple content blocks
            content_blocks = []
            for elem in soup.find_all(['div', 'section', 'main', 'article']):
                text = elem.get_text(strip=True)
                if len(text) > 200:  # Lower threshold
                    p_count = len(elem.find_all('p'))
                    if p_count > 0:  # Must have at least one paragraph
                        content_blocks.append((len(text), p_count, elem))
            
            if content_blocks:
                # Sort by paragraph count
                content_blocks.sort(key=lambda x: x[1], reverse=True)
                # Take the largest block as container
                content_container = content_blocks[0][2]
                logger.debug(f"Found candidate with {content_blocks[0][1]} paragraphs")
        
        # Strategy 3: Find the largest text block (for dynamic pages)
        if not content_container:
            logger.debug("Looking for largest text block")
            
            # Find all divs with substantial text
            candidates = []
            for elem in soup.find_all(['div', 'section', 'main']):
                text = elem.get_text(strip=True)
                if len(text) > 500:
                    p_count = len(elem.find_all('p'))
                    candidates.append((len(text), p_count, elem))
            
            if candidates:
                candidates.sort(key=lambda x: (x[1], x[0]), reverse=True)
                content_container = candidates[0][2]
                logger.debug(f"Found candidate with {candidates[0][1]} paragraphs")
        
        # Strategy 4: Extract all paragraphs from body (last resort)
        if not content_container:
            logger.debug("Using body fallback")
            content_container = soup.find('body')
        
        if not content_container:
            logger.warning("No content container found")
            return None
        
        # Extract ALL paragraphs from the container and children
        paragraphs = []
        for p in content_container.find_all('p'):
            text = p.get_text(strip=True)
            # More lenient filtering - only filter out obviously non-content
            if len(text) > 5:  # Lowered from 10
                # Don't filter out by regex - keep all text
                text = re.sub(r'\s+', ' ', text)
                paragraphs.append(text)
        
        # Also check for other text-containing elements if paragraphs are few
        if len(paragraphs) < 3:
            # Look for divs with substantial text
            for div in content_container.find_all(['div', 'section']):
                text = div.get_text(strip=True)
                if len(text) > 100 and not any(p in text for p in paragraphs):
                    paragraphs.append(text)
        
        # If no paragraphs, try getting all text
        if not paragraphs:
            text = content_container.get_text(strip=True)
            text = re.sub(r'\s+', ' ', text)
            if len(text) > self.min_content_length:
                return text
            return None
        
        content = '\n\n'.join(paragraphs)
        
        # More lenient validation - only check length
        if len(content) < self.min_content_length:
            logger.debug(f"Content too short ({len(content)} chars)")
            return None
        
        return content
    
    def _extract_source(self, soup: BeautifulSoup, url: str) -> str:
        """Extract source name"""
        # Meta tags
        meta_source = soup.find('meta', property='og:site_name')
        if meta_source and meta_source.get('content'):
            return meta_source['content'].strip()
        
        meta_pub = soup.find('meta', attrs={'name': 'publisher'})
        if meta_pub and meta_pub.get('content'):
            return meta_pub['content'].strip()
        
        # Domain fallback
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.replace('www.', '')
            return domain.split('.')[0].title()
        except:
            return "Unknown"
    
    def harvest(self, url: str) -> Optional[Dict[str, str]]:
        """
        Main harvest method with enhanced extraction
        """
        logger.info(f"Harvesting article from: {url}")
        
        # Resolve redirects
        final_url = self._resolve_redirects(url)
        if not final_url:
            logger.error("Failed to resolve URL")
            return None
        
        # Fetch content
        html_content = self._fetch_content(final_url)
        if not html_content:
            logger.error("Failed to fetch content")
            return None
        
        # Parse
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
        except Exception as e:
            logger.error(f"Parse error: {e}")
            return None
        
        # Extract
        title = self._extract_title(soup, final_url)
        content = self._extract_content_enhanced(soup)
        source = self._extract_source(soup, final_url)
        
        # Validate
        if not content:
            logger.warning("No valid content extracted")
            return None
        
        if len(content) < self.min_content_length:
            logger.warning(f"Content too short: {len(content)} chars")
            return None
        
        result = {
            'title': title,
            'content': content,
            'source': source,
            'url': final_url
        }
        
        logger.info(f"Success! Title: {title[:50]}... ({len(content)} chars, {content.count(chr(10)) + 1} lines)")
        return result


def harvest_article(url: str, timeout: int = 15, min_length: int = 300) -> Optional[Dict[str, str]]:
    """Convenience function"""
    harvester = ArticleHarvester(timeout=timeout, min_content_length=min_length)
    return harvester.harvest(url)


if __name__ == "__main__":
    import sys
    import json
    
    if len(sys.argv) > 1:
        url = sys.argv[1]
        result = harvest_article(url)
        
        if result:
            print(json.dumps(result, indent=2, ensure_ascii=False))
            
            # Print preview for debugging
            print("\n" + "="*50)
            print(f"Preview: {result['content'][:500]}...")
            print("="*50)
            sys.exit(0)
        else:
            print("Failed to harvest article", file=sys.stderr)
            sys.exit(1)
    else:
        print("Usage: python harvest.py <url>")
        sys.exit(1)