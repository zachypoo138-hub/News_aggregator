import asyncio
import aiohttp
from bs4 import BeautifulSoup
import logging
from pathlib import Path
from urllib.parse import quote

# Set up logging for the SGNL-9 Scout
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("scout")

class ScoutModule:
    def __init__(self, cache_dir=None):
        self.cache_dir = Path(cache_dir) if cache_dir else Path("./scout_cache")
        self.cache_dir.mkdir(exist_ok=True)
        self.headers = {
    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept-Encoding': 'gzip, deflate, br',
    'Referer': 'https://www.google.com/',
    'DNT': '1', # Do Not Track
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1'
} 
        # SGNL-9 Regional Intelligence Zones
        # Australia is integrated into the Asia zone as requested.
       # SGNL-9 Regional Intelligence Zones (Expanded for High-Authority Diversification)
        self.sources = {
            "Americas": (
                "https://www.google.com/search?q=site:theintercept.com+OR+site:apnews.com+OR+site:latinnews.com+OR+site:buenosairesherald.com+"
            ),
            "Europe": (
                "https://www.google.com/search?q=site:dw.com+OR+site:reuters.com+OR+site:bbc.co.uk+OR+site:eurotopics.net+OR+site:lemonde.fr/en/+"
            ),
            "MidEast": (
                "https://www.google.com/search?q=site:aljazeera.com+OR+site:presstv.ir+OR+site:tehrantimes.com+OR+site:middleeasteye.net+OR+site:haaretz.com+"
            ),
            "Asia": (
                "https://www.google.com/search?q=site:xinhuanet.com+OR+site:scmp.com+OR+site:rt.com+OR+site:straitstimes.com+OR+site:abc.net.au+"
            ),
            "Africa": (
                "https://www.google.com/search?q=site:allafrica.com+OR+site:africanews.com+OR+site:mg.co.za+OR+site:premiumtimesng.com+"
            )
        }
 
    async def _fetch_search_results(self, session, url, zone):
        """Internal worker to fetch and parse search engine results for a zone"""
        results = []
        try:
            async with session.get(url, headers=self.headers, timeout=15) as response:
                if response.status == 200:
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # Target Google's result container
                    for g in soup.find_all('div', class_='tF2Cxc'):
                        anchor = g.find('a')
                        title_tag = g.find('h3')
                        
                        if anchor and title_tag:
                            link = anchor['href']
                            title = title_tag.text
                            # Extract domain for the source label
                            source_name = link.split('//')[-1].split('/')[0].replace('www.', '')
                            results.append((link, source_name, zone))
                            
                return results
        except Exception as e:
            logger.warning(f"Failed to scout {zone} zone: {e}")
            return []

    async def scout_async(self, topic):
        """Asynchronous engine to hunt across all regional zones simultaneously"""
        tasks = []
        async with aiohttp.ClientSession() as session:
            for zone, base_url in self.sources.items():
                # Correctly encode the topic for the URL
                query_url = f"{base_url}{quote(topic)}"
                tasks.append(self._fetch_search_results(session, query_url, zone))
            
            # Execute all regional searches concurrently
            pages = await asyncio.gather(*tasks)
            # Flatten the nested results into a single list
            return [item for sublist in pages for item in sublist]

    def scout_sync(self, topic):
        """Synchronous wrapper for seamless kiosk.py integration"""
        try:
            return asyncio.run(self.scout_async(topic))
        except RuntimeError:
            # Fallback if an event loop is already running (e.g., in some IDEs)
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(self.scout_async(topic))

if __name__ == "__main__":
    # Self-test block for TTY/CLI debugging
    scout = ScoutModule()
    print("🔭 SGNL-9 SCOUT: TESTING REGIONAL SWEEP...")
    test_topic = "semiconductor trade"
    found = scout.scout_sync(test_topic)
    
    if found:
        for link, src, zone in found[:30]:
            print(f"[{zone:8}] {src:20} | {link[:50]}...")
    else:
        print("❌ NO SIGNALS FOUND. CHECK CONNECTION OR SEARCH OPERATORS.")
