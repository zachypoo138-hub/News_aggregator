#!/usr/bin/env python3
"""
config.py - Central configuration for Global Intelligence Kiosk
All settings in one place for easy management
"""

from pathlib import Path
from typing import Dict, List

# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
CACHE_DIRS = {
    "pulse": DATA_DIR / "pulse_cache",
    "scout": DATA_DIR / "scout_cache",
    "specialist": DATA_DIR / "specialist_cache",
    "harvester": DATA_DIR / "harvester_cache",
}

# Create directories on import
for dir_path in CACHE_DIRS.values():
    dir_path.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# WORLD ZONES (5-Zone System)
# ============================================================

WORLD_ZONES = {
    "Western": {
        "order": 1,
        "color": "#2a5298",
        "sources": ["The Intercept", "Reuters", "AP News", "The Guardian", "ProPublica"],
        "search_terms": ["theintercept.com", "reuters.com", "apnews.com", "theguardian.com", "propublica.org"],
        "perspective": "Western / Liberal Democracy"
    },
    "Eurasia": {
        "order": 2,
        "color": "#8b0000",
        "sources": ["RT", "Xinhua", "TASS", "Sputnik"],
        "search_terms": ["rt.com", "xinhuanet.com", "tass.com", "sputnikglobe.com"],
        "perspective": "Eurasian State Media"
    },
    "Mideast": {
        "order": 3,
        "color": "#2e8b57",
        "sources": ["Al Jazeera", "Al Mayadeen", "Middle East Eye", "Press TV"],
        "search_terms": ["aljazeera.com", "almayadeen.net", "middleeasteye.net", "presstv.ir"],
        "perspective": "Middle East / Pan-Arab"
    },
    "Global South": {
        "order": 4,
        "color": "#cd853f",
        "sources": ["The Wire", "Daily Maverick", "Brasil de Fato", "El País"],
        "search_terms": ["thewire.in", "dailymaverick.co.za", "brasildefato.com.br", "elpais.com"],
        "perspective": "Global South / Emerging Economies"
    },
    "Asia-Pacific": {
        "order": 5,
        "color": "#4682b4",
        "sources": ["Nikkei Asia", "SCMP", "The Diplomat", "The Straits Times"],
        "search_terms": ["asia.nikkei.com", "scmp.com", "thediplomat.com", "straitstimes.com"],
        "perspective": "Asia-Pacific / Indo-Pacific"
    }
}


# ============================================================
# CURATED JOURNALISTS (with counterpart pairings)
# ============================================================

JOURNALISTS: List[Dict] = [
    # Western (paired)
    {"name": "Bari Weiss", "zone": "Western", "url": "https://www.thefp.com/author/bari-weiss", "perspective": "Center-Right / Anti-Woke", "counterpart": "Mehdi Hasan"},
    {"name": "Mehdi Hasan", "zone": "Western", "url": "https://zeteo.com/", "perspective": "Progressive / Confrontational", "counterpart": "Bari Weiss"},
    {"name": "Glenn Greenwald", "zone": "Western", "url": "https://greenwald.substack.com/", "perspective": "Civil Libertarian", "counterpart": "Matt Taibbi"},
    {"name": "Matt Taibbi", "zone": "Western", "url": "https://taibbi.substack.com/", "perspective": "Anti-Establishment", "counterpart": "Glenn Greenwald"},
    {"name": "Ken Klippenstein", "zone": "Western", "url": "https://kenklippenstein.substack.com/", "perspective": "Investigative", "counterpart": "Glenn Greenwald"},
    {"name": "Maureen Dowd", "zone": "Western", "url": "https://www.nytimes.com/column/maureen-dowd", "perspective": "Center-Left", "counterpart": "Ross Douthat"},
    {"name": "Ross Douthat", "zone": "Western", "url": "https://www.nytimes.com/column/ross-douthat", "perspective": "Conservative", "counterpart": "Maureen Dowd"},
    {"name": "Caitlin Flanagan", "zone": "Western", "url": "https://www.theatlantic.com/author/caitlin-flanagan/", "perspective": "Contrarian", "counterpart": "Andrew Sullivan"},
    {"name": "Andrew Sullivan", "zone": "Western", "url": "https://andrewsullivan.substack.com/", "perspective": "Classical Liberal", "counterpart": "Caitlin Flanagan"},
    # Global South
    {"name": "Arundhati Roy", "zone": "Global South", "url": "https://thewire.in/author/arundhati-roy", "perspective": "Anti-Imperialist", "counterpart": "Salman Rushdie"},
    {"name": "Salman Rushdie", "zone": "Global South", "url": "https://www.newyorker.com/contributors/salman-rushdie", "perspective": "Literary Liberal", "counterpart": "Arundhati Roy"},
]


# ============================================================
# RSS SOURCES
# ============================================================

RSS_SOURCES: List[Dict] = [
    # Western
    {"name": "The Intercept", "zone": "Western", "perspective": "Investigative", "url": "https://theintercept.com/feed/?lang=en"},
    {"name": "ProPublica", "zone": "Western", "perspective": "Investigative", "url": "https://www.propublica.org/feeds/propublica/main"},
    {"name": "The Guardian US", "zone": "Western", "perspective": "Progressive", "url": "https://www.theguardian.com/us/rss"},
    # Eurasia
    {"name": "RT", "zone": "Eurasia", "perspective": "Russian State", "url": "https://www.rt.com/rss/"},
    {"name": "Xinhua", "zone": "Eurasia", "perspective": "Chinese State", "url": "http://www.xinhuanet.com/english/rss.xml"},
    {"name": "Sputnik", "zone": "Eurasia", "perspective": "Russian State", "url": "https://sputnikglobe.com/export/rss2/archive/index.xml"},
    # Mideast
    {"name": "Al Jazeera", "zone": "Mideast", "perspective": "Pan-Arab", "url": "https://www.aljazeera.com/xml/rss/all.xml"},
    {"name": "Middle East Eye", "zone": "Mideast", "perspective": "Independent", "url": "https://www.middleeasteye.net/rss.xml"},
    # Global South
    {"name": "The Wire", "zone": "Global South", "perspective": "Indian Progressive", "url": "https://thewire.in/feed"},
    {"name": "Daily Maverick", "zone": "Global South", "perspective": "South African", "url": "https://www.dailymaverick.co.za/feed/"},
    {"name": "Brasil de Fato", "zone": "Global South", "perspective": "Brazilian Progressive", "url": "https://www.brasildefato.com.br/feed"},
    # Asia-Pacific
    {"name": "Nikkei Asia", "zone": "Asia-Pacific", "perspective": "Japanese Business", "url": "https://asia.nikkei.com/rss"},
    {"name": "South China Morning Post", "zone": "Asia-Pacific", "perspective": "Hong Kong", "url": "https://www.scmp.com/rss/2/feed"},
    {"name": "The Diplomat", "zone": "Asia-Pacific", "perspective": "Policy", "url": "https://thediplomat.com/feed/"},
]


# ============================================================
# OPERATIONAL SETTINGS
# ============================================================

class Settings:
    """Runtime settings with sensible defaults"""
    
    # Harvesting
    HARVEST_TIMEOUT = 15
    MIN_CONTENT_LENGTH = 300
    MAX_ARTICLES_PER_SOURCE = 2
    FRESHNESS_HOURS = 48
    
    # Scout
    SCOUT_MAX_RESULTS_PER_ZONE = 3
    
    # Pulse
    PULSE_WIRE_FEEDS = [
        "https://apnews.com/hub/world-news.rss",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
    ]
    
    # Output
    OUTPUT_FILENAME = "sgnl9_briefing.html"
    
    # User Agents (rotated)
    USER_AGENTS = [
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (X11; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/121.0',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    ]
    
    @classmethod
    def get_headers(cls) -> Dict:
        import random
        return {
            'User-Agent': random.choice(cls.USER_AGENTS),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }