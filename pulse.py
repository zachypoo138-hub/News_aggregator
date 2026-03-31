import feedparser
import re
import urllib.request
import json
from collections import Counter

class Pulse:
    def __init__(self):
        self.wires = [
            "https://apnews.com/hub/world-news.rss",
            "https://www.reutersagency.com/feed/?best-topics=world&post_type=best",
            "https://feeds.bbci.co.uk/news/world/rss.xml"
        ]
        # These are usually part of the UI, not the news
        self.blacklist = {'video', 'watch', 'photo', 'images', 'back', 'latest', 'march'}

    def _get_clean_headlines(self):
        """Returns a list of (headline, source) tuples."""
        results = []
        for url in self.wires:
            try:
                feed = feedparser.parse(url)
                source = url.split('.')[1].upper()
                for entry in feed.entries:
                    results.append((entry.title, source))
            except: continue
        return results

    def get_trends_with_context(self):
        headlines = self._get_clean_headlines()
        
        # 1. Extract proper nouns (Entities) from all headlines
        all_words = []
        for h, s in headlines:
            # Look for Capitalized words 4+ letters long
            found = re.findall(r'\b[A-Z][a-z]{3,}\b', h)
            all_words.extend([w for w in found if w.lower() not in self.blacklist])

        # 2. Count the most frequent entities
        top_entities = [item[0] for item in Counter(all_words).most_common(15)]
        
        # 3. Associate each entity with its FIRST headline for context
        contextual_menu = []
        seen_headlines = set()

        for entity in top_entities:
            for h, s in headlines:
                if entity in h and h not in seen_headlines:
                    contextual_menu.append({
                        "entity": entity,
                        "headline": h,
                        "source": s
                    })
                    seen_headlines.add(h)
                    break # Move to the next entity
        
        return contextual_menu[:10]

    def user_selection(self, menu):
        print("\n" + "═"*60 + "\n   THE PULSE: GLOBAL CONTEXT\n" + "═"*60)
        for i, item in enumerate(menu, 1):
            print(f" {i:2}. [{item['entity'].upper()}] - {item['headline']} ({item['source']})")
        
        print("\n" + "─"*60)
        choice = input("Select numbers to SCOUT (e.g. 1,5): ").strip()
        try:
            indices = [int(x.strip()) for x in choice.split(',') if x.strip().isdigit()]
            return [menu[i-1]['entity'] for i in indices if 1 <= i <= len(menu)]
        except: return []

if __name__ == "__main__":
    p = Pulse()
    menu = p.get_trends_with_context()
    selected = p.user_selection(menu)
    if selected:
        print(f"\n🚀 TARGETS LOCKED: {selected}")
