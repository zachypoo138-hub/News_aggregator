#!/usr/bin/env python3
"""
pulse.py - Trend detection module
Extracts trending topics from global wire services
"""

import re
import feedparser
from collections import Counter
from typing import List, Dict, Optional
from pathlib import Path
import json
import logging

from ..config import Settings, CACHE_DIRS

logger = logging.getLogger(__name__)


class Pulse:
    """
    Pulse module - detects trending topics from wire feeds
    Returns ranked entities with sample headlines
    """
    
    def __init__(self, cache_dir: Path = None):
        self.cache_dir = cache_dir or CACHE_DIRS["pulse"]
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / "trends_cache.json"
        
        # Words to filter out (not real topics)
        self.blacklist = {
            'video', 'watch', 'photo', 'images', 'back', 'latest', 
            'march', 'april', 'may', 'june', 'july', 'august',
            'today', 'yesterday', 'tomorrow', 'week', 'month',
            'news', 'update', 'breaking', 'live'
        }
    
    def _fetch_headlines(self) -> List[tuple]:
        """Fetch headlines from configured wire feeds"""
        headlines = []
        
        for feed_url in Settings.PULSE_WIRE_FEEDS:
            try:
                feed = feedparser.parse(feed_url)
                source = feed_url.split('.')[1].upper() if '.' in feed_url else "WIRE"
                
                for entry in feed.entries[:30]:
                    headlines.append((entry.title, source))
                    
            except Exception as e:
                logger.debug(f"Failed to fetch {feed_url}: {e}")
                continue
        
        return headlines
    
    def _extract_entities(self, headlines: List[tuple]) -> List[str]:
        """Extract capitalized entities from headlines"""
        all_words = []
        
        for headline, _ in headlines:
            # Look for capitalized words (proper nouns) with 4+ letters
            found = re.findall(r'\b[A-Z][a-z]{3,}\b', headline)
            # Also catch multi-word phrases in quotes
            phrases = re.findall(r'"([^"]+)"', headline)
            for phrase in phrases:
                if len(phrase.split()) >= 2:
                    all_words.append(phrase)
            all_words.extend([w for w in found if w.lower() not in self.blacklist])
        
        return all_words
    
    def _build_contextual_menu(self, entities: List[str], headlines: List[tuple]) -> List[Dict]:
        """Build contextual menu with entity + sample headline"""
        menu = []
        seen_headlines = set()
        
        for entity in entities[:15]:  # Top 15 entities
            for headline, source in headlines:
                if entity in headline and headline not in seen_headlines:
                    menu.append({
                        "entity": entity,
                        "headline": headline,
                        "source": source
                    })
                    seen_headlines.add(headline)
                    break
        
        return menu
    
    def get_trends(self) -> List[Dict]:
        """
        Get trending topics with context
        Returns: List of {"entity": str, "headline": str, "source": str}
        """
        # Try cache first
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r') as f:
                    cached = json.load(f)
                    # Return cached if less than 6 hours old
                    import time
                    if time.time() - cached.get('timestamp', 0) < 21600:
                        logger.info("Using cached pulse trends")
                        return cached.get('trends', [])
            except:
                pass
        
        # Fetch fresh
        headlines = self._fetch_headlines()
        if not headlines:
            return []
        
        entities = self._extract_entities(headlines)
        entity_counts = Counter(entities)
        top_entities = [item[0] for item in entity_counts.most_common(15)]
        
        menu = self._build_contextual_menu(top_entities, headlines)
        
        # Cache results
        try:
            import time
            with open(self.cache_file, 'w') as f:
                json.dump({
                    'timestamp': time.time(),
                    'trends': menu
                }, f)
        except:
            pass
        
        return menu[:10]  # Return top 10
    
    def display_menu(self, menu: List[Dict]) -> None:
        """Display interactive menu for user selection"""
        print("\n" + "═" * 60)
        print("   🌍 THE PULSE: GLOBAL CONTEXT")
        print("═" * 60)
        
        for i, item in enumerate(menu, 1):
            print(f" {i:2}. [{item['entity'].upper()}] - {item['headline'][:70]} ({item['source']})")
        
        print("\n" + "─" * 60)
    
    def get_selection(self, menu: List[Dict], prompt: str = "Select numbers to SCOUT (e.g. 1,5): ") -> List[str]:
        """Get user selection and return selected entities"""
        self.display_menu(menu)
        
        choice = input(prompt).strip()
        if not choice:
            return []
        
        try:
            indices = [int(x.strip()) for x in choice.split(',') if x.strip().isdigit()]
            return [menu[i-1]['entity'] for i in indices if 1 <= i <= len(menu)]
        except:
            return []