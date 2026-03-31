#!/usr/bin/env python3
"""
kiosk.py - Global Intelligence Kiosk Master Controller
Unified entry point for the entire system
"""

import sys
import logging
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))
import logging
import asyncio
from datetime import datetime
from typing import Dict, List, Optional
from config import Settings, OUTPUT_DIR, WORLD_ZONES
from modules.pulse import Pulse
from modules.scout import scout_topic
from modules.specialist import get_specialist_articles
from modules.harvester import harvest_article
from modules.styler import SGNL9Styler

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class GlobalKiosk:
    """
    Master controller for Global Intelligence Kiosk
    Orchestrates: Pulse -> Scout -> Harvester -> Specialist -> Styler
    """
    
    def __init__(self):
        self.data_contract: List[Dict] = []  # All articles in standard format
    
    def _normalize_article(self, 
                           title: str, 
                           content: str, 
                           source: str, 
                           zone: str, 
                           url: str, 
                           pub_date: Optional[str] = None) -> Dict:
        """
        Normalize article to data contract:
        {'title', 'content', 'source', 'zone', 'url', 'pub_date'}
        """
        return {
            'title': title[:200] if title else "Untitled",
            'content': content[:10000] if content else "",
            'source': source,
            'zone': zone,
            'url': url,
            'pub_date': pub_date or datetime.now().strftime('%Y-%m-%d')
        }
    
    def run(self, topic: str = None, interactive: bool = True) -> str:
        """
        Main execution method
        
        Args:
            topic: Optional topic to scout (if None, get from Pulse)
            interactive: Show interactive Pulse menu
            
        Returns:
            Path to generated HTML briefing
        """
        print("\n" + "═" * 70)
        print("   🌍 GLOBAL INTELLIGENCE KIOSK — SGNL-9")
        print("═" * 70 + "\n")
        
        # ============================================================
        # PHASE 1: PULSE - Detect trending topics
        # ============================================================
        if not topic:
            print("📡 PHASE 1: PULSE — Scanning global trends...")
            pulse = Pulse()
            trends = pulse.get_trends()
            
            if not trends:
                print("   ⚠️  No trends detected. Using default topic.")
                topic = "World News"
            elif interactive:
                selected = pulse.get_selection(trends)
                if selected:
                    topic = selected[0]  # Use first selected
                    print(f"\n   🎯 Selected: {topic}")
                else:
                    topic = trends[0]['entity'] if trends else "World News"
                    print(f"\n   🎯 Defaulting to: {topic}")
            else:
                topic = trends[0]['entity'] if trends else "World News"
                print(f"   🎯 Top trend: {topic}")
        
        # ============================================================
        # PHASE 2: SPECIALIST - Curated sources (runs first for dedup)
        # ============================================================
        print(f"\n🎯 PHASE 2: SPECIALIST — Curated voices...")
        specialist_results = get_specialist_articles(fetch_full=True)
        
        specialist_count = 0
        for article in specialist_results.get('articles', []):
            self.data_contract.append(self._normalize_article(
                title=article.get('title', ''),
                content=article.get('full_text', article.get('summary', '')),
                source=f"🎙️ {article['source_name']}",
                zone=article.get('zone', 'Western'),
                url=article.get('link', ''),
                pub_date=article.get('time_raw', 'Recent')
            ))
            specialist_count += 1
        
        print(f"   ✅ Added {specialist_count} specialist articles")
        
        # ============================================================
        # PHASE 3: SCOUT - Topic discovery
        # ============================================================
        print(f"\n🔭 PHASE 3: SCOUT — Discovering '{topic}' across zones...")
        scouted_urls = scout_topic(topic)
        
        print(f"   Found {len(scouted_urls)} URLs to harvest")
        
        # ============================================================
        # PHASE 4: HARVESTER - Extract articles
        # ============================================================
        print(f"\n🚜 PHASE 4: HARVESTER — Extracting content...")
        
        harvested_count = 0
        skipped_count = 0
        
        for i, (url, source, zone) in enumerate(scouted_urls, 1):
            # Deduplicate: skip if already in specialist results
            if any(url == article.get('url') for article in self.data_contract):
                skipped_count += 1
                print(f"   [{i}/{len(scouted_urls)}] Skipping {source} (already in specialist)")
                continue
            
            print(f"   [{i}/{len(scouted_urls)}] Harvesting {source}...", end=' ', flush=True)
            article = harvest_article(url)
            
            if article and article.get('content'):
                self.data_contract.append(self._normalize_article(
                    title=article['title'],
                    content=article['content'],
                    source=source,
                    zone=zone,
                    url=url,
                    pub_date=datetime.now().strftime('%Y-%m-%d')
                ))
                harvested_count += 1
                print("✅")
            else:
                print("❌")
        
        print(f"\n   📊 Summary: {harvested_count} harvested, {skipped_count} skipped (dedup)")
        
        # ============================================================
        # PHASE 5: STYLER - Generate HTML briefing
        # ============================================================
        print(f"\n🎨 PHASE 5: STYLER — Generating briefing...")
        
        if not self.data_contract:
            print("   ❌ No articles to display!")
            return None
        
        styler = SGNL9Styler(output_dir=OUTPUT_DIR)
        output_path = styler.generate(self.data_contract, topic)
        
        # ============================================================
        # FINAL REPORT
        # ============================================================
        print("\n" + "═" * 70)
        print(f"   ✅ BRIEFING COMPLETE")
        print("═" * 70)
        print(f"\n   📁 Output: {output_path}")
        print(f"   📄 Articles: {len(self.data_contract)} total")
        
        # Zone distribution
        zone_counts = {}
        for article in self.data_contract:
            zone = article.get('zone', 'Unknown')
            zone_counts[zone] = zone_counts.get(zone, 0) + 1
        
        print("\n   🌍 Zone Distribution:")
        for zone in WORLD_ZONES.keys():
            count = zone_counts.get(zone, 0)
            bar = '█' * min(count, 20)
            print(f"      {zone:15}: {bar} {count}")
        
        print("\n   🌐 Open in browser to read offline")
        print("═" * 70)
        
        return str(output_path)


def main():
    """CLI entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Global Intelligence Kiosk")
    parser.add_argument("topic", nargs="?", help="Topic to scout (optional, uses Pulse if omitted)")
    parser.add_argument("--no-interactive", action="store_true", help="Skip interactive Pulse menu")
    
    args = parser.parse_args()
    
    kiosk = GlobalKiosk()
    output = kiosk.run(
        topic=args.topic,
        interactive=not args.no_interactive
    )
    
    if output:
        print(f"\n✨ Done! Open: {output}")


if __name__ == "__main__":
    main()
