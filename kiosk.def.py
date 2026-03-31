#!/usr/bin/env python3
import sys
import os
from pathlib import Path

# Updated imports to match your lowercase naming scheme
from scout import ScoutModule
from harvest import harvest_article
from specialist import SpecialistModule
from styler import SGNL9Styler

def run_sgnl9_system(topic):
    print(f"📡 SGNL-9 SYSTEM STARTING | TOPIC: {topic.upper()}")
    
    # Initialize Data Contract Storage
    briefing_data = []
    
    # --- PHASE 1: THE SPECIALIST (Curated Analysis) ---
    # We run this first to get your 'Gold Standard' sources
    print("🎯 DEPLOYING SPECIALIST SNIPERS...")
    spec = SpecialistModule(cache_dir=Path('./specialist_cache'), fetch_full=True)
    spec_results = spec.run_sync()
    
    for art in spec_results.get('articles', []):
        briefing_data.append({
            "title": art['title'],
            "content": art.get('full_text', "Manual harvest required..."),
            "source": f"SPEC: {art['source_name']}",
            "zone": art['zone'],
            "link": art['link'],
            "pub_date": art.get('time_raw', "RECENT")
        })

    # --- PHASE 2: THE SCOUT (Trending Intelligence) ---
    print(f"🔭 DEPLOYING SCOUT FOR TOPIC: {topic}...")
    scout = ScoutModule(cache_dir=Path('./scout_cache'))
    scouted_urls = scout.scout_sync(topic) # Returns list of (url, source, zone)
    
    # --- PHASE 3: THE HARVESTER (Deep Extraction) ---
    for url, source, zone in scouted_urls:
        # De-duplicate: Don't harvest if the Specialist already grabbed it
        if any(url == b['link'] for b in briefing_data):
            continue
        
        print(f"🚜 HARVESTING: {source}...")
        raw = harvest_article(url)
        if raw and raw.get('content'):
            briefing_data.append({
                "title": raw['title'],
                "content": raw['content'],
                "source": source,
                "zone": zone,
                "link": url,
                "pub_date": "SIGNAL-9 LIVE"
            })

    # --- PHASE 4: THE STYLER (Paper-Mode UI Generation) ---
    if briefing_data:
        # Create a filename based on the topic
        safe_topic = topic.lower().replace(' ', '_')
        output_name = f"sgnl9_{safe_topic}.html"
        
        styler = SGNL9Styler(output_file=output_name)
        path = styler.generate(briefing_data)
        
        print(f"\n✅ SGNL-9 BRIEFING READY: {path}")
        print(f"   [!] Open in browser: {output_name}")
    else:
        print("❌ CRITICAL: NO SIGNALS CAPTURED. CHECK NETWORK OR SEARCH TERMS.")

if __name__ == "__main__":
    # If no topic is provided, default to 'Global Perspective'
    query = sys.argv[1] if len(sys.argv) > 1 else "Global Perspective"
    run_sgnl9_system(query)
