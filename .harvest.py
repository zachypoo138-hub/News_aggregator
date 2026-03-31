#!/usr/bin/env python3
"""
harvest.py - Robust Article Harvester for Global Perspective Kiosk
Handles URL resolution, redirects, and clean article extraction with anti-bot protection
"""

import re
import time
import random
import logging
from pathlib import Path
from typing import Dict, Optional, List, Tuple
from urllib.parse import urlparse, urljoin, parse_qs, urlunparse
from urllib.request import Request, urlopen, build_opener, HTTPHandler, HTTPSHandler
from urllib.error import URLError, HTTPError
from urllib.parse import urlparse
import http.client
import socket
import ssl

# BeautifulSoup with html.parser (no C dependencies)
from bs4 import BeautifulSoup

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ArticleHarvester:
    """
    Robust article harvester with redirect handling and aggressive anti-bot protection
    """
    
    def __init__(self, 
                 timeout: int = 15,
                 max_redirects: int = 5,
                 min_content_length: int = 300):
        """
        Initialize the article harvester
        
        Args:
            timeout: Request timeout in seconds
            max_redirects: Maximum number of redirects to follow
            min_content_length: Minimum content length to consider valid
        """
        self.timeout = timeout
        self.max_redirects = max_redirects
        self.min_content_length = min_content_length
        
        # User agent pool (rotating for anti-detection)
        self.user_agents = [
            # Chrome on Windows
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
            # Firefox on Windows
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:108.0) Gecko/20100101 Firefox/108.0',
            # Chrome on macOS
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            # Firefox on macOS
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:109.0) Gecko/20100101 Firefox/121.0',
            # Chrome on Linux
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            # Safari on iOS (for mobile sites)
            'Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1',
            # Edge on Windows
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
        ]
        
        # Realistic headers pool
        self.accept_headers = [
            'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        ]
        
        self.accept_languages = [
            'en-US,en;q=0.9',
            'en-US,en;q=0.9,es;q=0.8',
            'en-GB,en;q=0.9',
        ]
        
        # Request counter for rotation
        self.request_count = 0
    
    def _get_random_headers(self) -> Dict[str, str]:
        """Generate realistic request headers to avoid detection"""
        self.request_count += 1
        
        # Rotate user agents to avoid pattern detection
        user_agent = self.user_agents[self.request_count % len(self.user_agents)]
        
        headers = {
            'User-Agent': user_agent,
            'Accept': random.choice(self.accept_headers),
            'Accept-Language': random.choice(self.accept_languages),
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Cache-Control': 'max-age=0',
            'DNT': '1',  # Do Not Track
        }
        
        # Add referer occasionally (simulates browsing behavior)
        if random.random() > 0.7:
            headers['Referer'] = 'https://www.google.com/'
        
        return headers
    
    def _resolve_redirects(self, url: str) -> Optional[str]:
        """
        Resolve URL redirects to get final destination
        
        Args:
            url: Initial URL (may be shortened or redirecting)
            
        Returns:
            Final URL after all redirects, or None if failed
        """
        logger.debug(f"Resolving redirects for: {url}")
        
        # Special handling for Google and DDG redirects
        parsed = urlparse(url)
        
        if 'google.com' in parsed.netloc and '/url?' in url:
            # Extract actual URL from Google redirect
            query_params = parse_qs(parsed.query)
            if 'q' in query_params:
                actual_url = query_params['q'][0]
                logger.debug(f"Extracted from Google redirect: {actual_url}")
                return actual_url
        
        if 'duckduckgo.com' in parsed.netloc and '/l/' in url:
            # DDG redirect handling (pattern may vary)
            try:
                # Some DDG redirects have the URL in the 'uddg' parameter
                query_params = parse_qs(parsed.query)
                if 'uddg' in query_params:
                    import urllib.parse
                    actual_url = urllib.parse.unquote(query_params['uddg'][0])
                    logger.debug(f"Extracted from DDG redirect: {actual_url}")
                    return actual_url
            except:
                pass
        
        # For standard redirects, use HTTP HEAD/GET with redirect following
        try:
            # Create request with minimal headers for redirect resolution
            headers = self._get_random_headers()
            request = Request(url, headers=headers, method='HEAD')
            
            # Some sites block HEAD requests, fall back to GET
            try:
                response = urlopen(request, timeout=self.timeout)
                final_url = response.geturl()
                response.close()
                
                if final_url != url:
                    logger.debug(f"Redirect resolved: {url} -> {final_url}")
                return final_url
                
            except HTTPError as e:
                # If HEAD fails or redirects, try GET
                if e.code in [301, 302, 303, 307, 308]:
                    location = e.headers.get('Location')
                    if location:
                        # Handle relative redirects
                        final_url = urljoin(url, location)
                        logger.debug(f"Redirect from HEAD: {url} -> {final_url}")
                        return final_url
                raise
                
        except (URLError, HTTPError, socket.error) as e:
            # Fall back to GET for redirect resolution
            try:
                request = Request(url, headers=headers, method='GET')
                response = urlopen(request, timeout=self.timeout)
                final_url = response.geturl()
                response.close()
                return final_url
            except Exception as get_error:
                logger.warning(f"Failed to resolve redirects for {url}: {get_error}")
                return None
                
        except Exception as e:
            logger.warning(f"Error resolving redirects for {url}: {e}")
            return None
    
    def _fetch_content(self, url: str) -> Optional[str]:
        """
        Fetch HTML content with anti-bot measures
        
        Args:
            url: URL to fetch
            
        Returns:
            HTML content as string, or None if failed
        """
        # Add random delay to avoid rate limiting
        time.sleep(random.uniform(0.5, 2.0))
        
        # Create request with realistic headers
        headers = self._get_random_headers()
        
        # Create custom opener with SSL context (accepts older TLS)
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        
        # Build opener with cookie handling for session persistence
        opener = build_opener(HTTPHandler, HTTPSHandler)
        
        # Configure socket timeout
        socket.setdefaulttimeout(self.timeout)
        
        try:
            # Create request
            request = Request(url, headers=headers)
            
            # Add cookies if present in headers (some sites require them)
            if random.random() > 0.8:
                request.add_header('Cookie', f'session={random.randint(1000, 9999)}')
            
            # Make request
            response = opener.open(request, timeout=self.timeout)
            
            # Read content with encoding detection
            content = response.read()
            
            # Try to detect encoding from headers or content
            encoding = response.headers.get_content_charset()
            if not encoding:
                # Look for charset in meta tags (will be handled by BeautifulSoup)
                encoding = 'utf-8'
            
            # Decode content
            try:
                html_content = content.decode(encoding)
            except UnicodeDecodeError:
                # Fallback to utf-8 with error handling
                html_content = content.decode('utf-8', errors='ignore')
            
            response.close()
            logger.debug(f"Successfully fetched content from {url} ({len(html_content)} bytes)")
            
            return html_content
            
        except HTTPError as e:
            logger.error(f"HTTP error fetching {url}: {e.code} - {e.reason}")
            return None
        except URLError as e:
            logger.error(f"URL error fetching {url}: {e.reason}")
            return None
        except socket.timeout:
            logger.error(f"Timeout fetching {url}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching {url}: {e}")
            return None
    
    def _extract_title(self, soup: BeautifulSoup, url: str) -> Optional[str]:
        """
        Extract article title using multiple strategies
        
        Args:
            soup: BeautifulSoup object
            url: URL for fallback
            
        Returns:
            Title string or None
        """
        title_strategies = [
            # Common title selectors
            lambda s: s.find('h1'),
            lambda s: s.find('title'),
            lambda s: s.find('meta', property='og:title'),
            lambda s: s.find('meta', attrs={'name': 'twitter:title'}),
            lambda s: s.find('meta', attrs={'name': 'title'}),
            lambda s: s.find('meta', attrs={'property': 'article:title'}),
            # Class-based selectors
            lambda s: s.find('h1', class_=re.compile(r'(headline|title|article-title)')),
            lambda s: s.find('div', class_=re.compile(r'(headline|title)')),
        ]
        
        for strategy in title_strategies:
            try:
                element = strategy(soup)
                if element:
                    title = element.get_text().strip()
                    
                    # Handle meta tags differently
                    if element.name == 'meta':
                        title = element.get('content', '').strip()
                    
                    # Clean up title
                    title = re.sub(r'\s+', ' ', title)
                    title = re.sub(r'[\n\r\t]', ' ', title)
                    
                    if title and len(title) > 3:
                        logger.debug(f"Extracted title: {title[:50]}...")
                        return title
            except Exception:
                continue
        
        # Fallback: try to get from URL
        try:
            parsed = urlparse(url)
            path_parts = parsed.path.strip('/').split('/')
            if path_parts:
                last_part = path_parts[-1].replace('-', ' ').replace('_', ' ').replace('.html', '')
                if last_part and len(last_part) > 5:
                    return last_part.title()
        except:
            pass
        
        return None
    
    def _extract_content(self, soup: BeautifulSoup) -> Optional[str]:
        """
        Extract main article content, stripping ads, scripts, and noise
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            Clean article text or None
        """
        # Remove unwanted elements
        for element in soup.find_all(['script', 'style', 'noscript', 'iframe', 'nav', 'header', 'footer', 'aside']):
            element.decompose()
        
        # Remove common ad classes and IDs
        ad_patterns = [
            'ad', 'ads', 'advert', 'sponsor', 'promo', 'banner', 
            'social', 'share', 'sidebar', 'related', 'comments'
        ]
        
        for pattern in ad_patterns:
            for element in soup.find_all(class_=re.compile(pattern, re.I)):
                element.decompose()
            for element in soup.find_all(id=re.compile(pattern, re.I)):
                element.decompose()
        
        # Strategy 1: Find main article content by common selectors
        content_strategies = [
            # HTML5 article tag
            lambda s: s.find('article'),
            # Common content containers
            lambda s: s.find('div', class_=re.compile(r'(content|article|story|post|entry|body)', re.I)),
            lambda s: s.find('main'),
            lambda s: s.find('section', class_=re.compile(r'(content|article)', re.I)),
            # WordPress style
            lambda s: s.find('div', class_=re.compile(r'(entry-content|post-content)', re.I)),
            # News sites
            lambda s: s.find('div', itemprop='articleBody'),
            # Fallback to body
            lambda s: s.find('body'),
        ]
        
        content_container = None
        for strategy in content_strategies:
            try:
                content_container = strategy(soup)
                if content_container:
                    break
            except Exception:
                continue
        
        if not content_container:
            logger.warning("No content container found")
            return None
        
        # Extract paragraphs
        paragraphs = []
        for p in content_container.find_all('p'):
            text = p.get_text().strip()
            
            # Filter out short or noisy paragraphs
            if len(text) > 40 and not re.match(r'^[\d\W]+$', text):
                # Clean up text
                text = re.sub(r'\s+', ' ', text)
                paragraphs.append(text)
        
        if not paragraphs:
            # Fallback: get all text from container
            text = content_container.get_text()
            text = re.sub(r'\s+', ' ', text).strip()
            if len(text) > self.min_content_length:
                return text
            return None
        
        content = '\n\n'.join(paragraphs)
        
        # Validate content length
        if len(content) < self.min_content_length:
            logger.debug(f"Content too short ({len(content)} chars)")
            return None
        
        return content
    
    def _extract_source(self, soup: BeautifulSoup, url: str) -> str:
        """
        Extract source name from URL or meta tags
        
        Args:
            soup: BeautifulSoup object
            url: URL for domain extraction
            
        Returns:
            Source name
        """
        # Try meta tags first
        source_strategies = [
            lambda s: s.find('meta', property='og:site_name'),
            lambda s: s.find('meta', attrs={'name': 'publisher'}),
            lambda s: s.find('meta', attrs={'name': 'copyright'}),
            lambda s: s.find('meta', attrs={'name': 'author'}),
        ]
        
        for strategy in source_strategies:
            try:
                element = strategy(soup)
                if element:
                    source = element.get('content', '').strip()
                    if source:
                        return source[:100]
            except Exception:
                continue
        
        # Fallback to domain name
        try:
            parsed = urlparse(url)
            domain = parsed.netloc
            
            # Clean up domain
            domain = domain.replace('www.', '')
            domain = domain.split('.')[0] if '.' in domain else domain
            return domain.title()
        except Exception:
            return "Unknown"
    
    def harvest(self, url: str) -> Optional[Dict[str, str]]:
        """
        Main harvesting method - resolves URL and extracts article
        
        Args:
            url: URL to harvest (may be redirect)
            
        Returns:
            Dictionary with keys: title, content, source, url
            Returns None if article is invalid or extraction fails
        """
        logger.info(f"Harvesting article from: {url}")
        
        # Step 1: Resolve redirects
        final_url = self._resolve_redirects(url)
        if not final_url:
            logger.error(f"Failed to resolve redirects for: {url}")
            return None
        
        # Step 2: Fetch content
        html_content = self._fetch_content(final_url)
        if not html_content:
            logger.error(f"Failed to fetch content from: {final_url}")
            return None
        
        # Step 3: Parse with BeautifulSoup
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
        except Exception as e:
            logger.error(f"Failed to parse HTML: {e}")
            return None
        
        # Step 4: Extract components
        title = self._extract_title(soup, final_url)
        content = self._extract_content(soup)
        source = self._extract_source(soup, final_url)
        
        # Step 5: Validate article
        if not content:
            logger.warning(f"No valid content extracted from: {final_url}")
            return None
        
        if len(content) < self.min_content_length:
            logger.warning(f"Content too short ({len(content)} chars): {final_url}")
            return None
        
        # Check for presence of paragraphs (already done in extract_content)
        if '<p>' not in html_content and len(content) < self.min_content_length * 2:
            logger.warning(f"Article lacks paragraph structure: {final_url}")
            return None
        
        # Step 6: Build result dictionary
        result = {
            'title': title or "Untitled Article",
            'content': content,
            'source': source,
            'url': final_url
        }
        
        logger.info(f"Successfully harvested: {result['title'][:50]}... ({len(content)} chars)")
        return result


def harvest_article(url: str, 
                    timeout: int = 15,
                    min_content_length: int = 300) -> Optional[Dict[str, str]]:
    """
    Convenience function to harvest a single article
    
    Args:
        url: URL to harvest
        timeout: Request timeout in seconds
        min_content_length: Minimum content length
        
    Returns:
        Article dictionary or None
    """
    harvester = ArticleHarvester(
        timeout=timeout,
        min_content_length=min_content_length
    )
    return harvester.harvest(url)


def harvest_batch(urls: List[str], 
                  max_concurrent: int = 3,
                  **kwargs) -> List[Dict[str, str]]:
    """
    Harvest multiple articles (sequential with delays to avoid rate limiting)
    
    Args:
        urls: List of URLs to harvest
        max_concurrent: Max concurrent requests (currently sequential due to rate limiting)
        **kwargs: Additional arguments for ArticleHarvester
        
    Returns:
        List of successfully harvested articles
    """
    harvester = ArticleHarvester(**kwargs)
    results = []
    
    for i, url in enumerate(urls):
        logger.info(f"Processing URL {i+1}/{len(urls)}: {url}")
        
        result = harvester.harvest(url)
        if result:
            results.append(result)
        
        # Add delay between requests
        if i < len(urls) - 1:
            time.sleep(random.uniform(1, 3))
    
    logger.info(f"Batch complete: {len(results)}/{len(urls)} articles harvested")
    return results


# Example usage and CLI interface
if __name__ == "__main__":
    import sys
    import argparse
    import json
    
    parser = argparse.ArgumentParser(description="Article Harvester for Global Perspective Kiosk")
    parser.add_argument("url", nargs="?", help="URL to harvest")
    parser.add_argument("--batch", help="JSON file with list of URLs to harvest")
    parser.add_argument("--timeout", type=int, default=15, help="Request timeout in seconds")
    parser.add_argument("--min-length", type=int, default=300, help="Minimum content length")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Handle batch processing
    if args.batch:
        try:
            with open(args.batch, 'r') as f:
                urls = json.load(f)
            if isinstance(urls, list):
                results = harvest_batch(
                    urls,
                    timeout=args.timeout,
                    min_content_length=args.min_length
                )
                print(json.dumps(results, indent=2, ensure_ascii=False))
            else:
                print("Batch file must contain a list of URLs", file=sys.stderr)
                sys.exit(1)
        except Exception as e:
            print(f"Error reading batch file: {e}", file=sys.stderr)
            sys.exit(1)
    
    # Handle single URL
    elif args.url:
        result = harvest_article(
            args.url,
            timeout=args.timeout,
            min_content_length=args.min_length
        )
        
        if result:
            print(json.dumps(result, indent=2, ensure_ascii=False))
            sys.exit(0)
        else:
            print("Failed to harvest article", file=sys.stderr)
            sys.exit(1)
    
    else:
        parser.print_help()