#!/usr/bin/env python3
import sys
import os
from pathlib import Path

from scout import ScoutModule
from harvest import harvest_article
from specialist import SpecialistModule
from styler import SGNL9Styler

def run_sgnl9_system(topic):
    print(f"📡 SGNL-9 DEPLOYED | SEARCHING: {topic.upper()}")
    
    briefing_data = []
    seen_links = set()

    # --- PHASE 1: THE SCOUT (Priority Topic Intelligence) ---
    # We run the Scout first to ensure your specific request leads the report.
    print(f"🔭 SCOUTING REGIONS FOR: {topic}...")
    scout = ScoutModule()
    scouted_links = scout.scout_sync(topic)
    
    for link, source, zone in scouted_links:
        if link not in seen_links:
            print(f"🚜 HARVESTING TOPIC: {source}...")
            raw = harvest_article(link)
            if raw and raw.get('content'):
                briefing_data.append({
                    "title": raw['title'],
                    "content": raw['content'],
                    "source": f"SCOUT: {source}",
                    "zone": zone,
                    "link": link,
                    "pub_date": "TOPIC MATCH"
                })
                seen_links.add(link)

    # --- PHASE 2: THE SPECIALIST (Global Background Signal) ---
    # Now we fill the rest of the "novel" with your high-authority sources.
    print("🎯 ENGAGING SPECIALISTS FOR GLOBAL CONTEXT...")
    spec = SpecialistModule(cache_dir="./spec_cache", fetch_full=True) 
    spec_results = spec.run_sync()
    
    for art in spec_results.get('articles', []):
        link = art['link']
        if link not in seen_links:
            briefing_data.append({
                "title": art['title'],
                "content": art.get('full_text', "Manual harvest required..."),
                "source": f"SPEC: {art['source_name']}",
                "zone": art['zone'],
                "link": link,
                "pub_date": art.get('time_raw', "SIGNAL")
            })
            seen_links.add(link)

    # --- PHASE 3: THE BAKE (Styler) ---
    if briefing_data:
        # Sort so 'SCOUT' (topic) results stay at the top of their respective zones
        briefing_data.sort(key=lambda x: x['source'].startswith('SCOUT'), reverse=True)
        
        safe_topic = topic.lower().replace(' ', '_')
        output_name = f"sgnl9_{safe_topic}.html"
        
        styler = SGNL9Styler(output_file=output_name)
        path = styler.generate(briefing_data)
        
        print(f"\n✅ BRIEFING BAKE COMPLETE: {output_name}")
        print(f"📈 TOTAL SIGNALS: {len(briefing_data)}")
    else:
        print("❌ NO SIGNALS CAPTURED.")

if __name__ == "__main__":
    query = sys.argv[1] if len(sys.argv) > 1 else "Global Trends"
    run_sgnl9_system(query)
