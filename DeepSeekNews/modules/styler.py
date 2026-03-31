#!/usr/bin/env python3
"""
styler.py - HTML briefing generator
"""

from pathlib import Path
from datetime import datetime
from typing import List, Dict
import html

from ..config import WORLD_ZONES, OUTPUT_DIR


class SGNL9Styler:
    """Generates clean HTML briefing from articles"""
    
    def __init__(self, output_dir: Path = None):
        self.output_dir = output_dir or OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Design variables
        self.bg_color = "#fdfbf7"
        self.accent = "#a32a2a"
        self.text_color = "#1a1a1a"
    
    def generate(self, articles: List[Dict], topic: str = None) -> Path:
        """Generate HTML briefing"""
        
        # Sort zones by configured order
        sorted_zones = sorted(WORLD_ZONES.keys(), key=lambda z: WORLD_ZONES[z]["order"])
        
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M')
        filename = f"sgnl9_{datetime.now().strftime('%Y%m%d_%H%M')}.html"
        filepath = self.output_dir / filename
        
        html_content = self._build_header(timestamp, topic)
        html_content += self._build_nav(sorted_zones)
        html_content += '<div class="content-wrapper">'
        
        for zone in sorted_zones:
            zone_articles = [a for a in articles if a.get('zone') == zone]
            html_content += self._build_zone(zone, zone_articles, zone == sorted_zones[0])
        
        html_content += '</div>'
        html_content += self._build_footer()
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return filepath
    
    def _build_header(self, timestamp: str, topic: str = None) -> str:
        topic_display = f" — {topic.upper()}" if topic else ""
        return f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>SGNL-9{html.escape(topic_display)} // {datetime.now().strftime('%d %b %Y')}</title>
            <style>
                :root {{
                    --bg: {self.bg_color};
                    --text: {self.text_color};
                    --accent: {self.accent};
                    --dim: #666;
                }}
                * {{ margin: 0; padding: 0; box-sizing: border-box; }}
                body {{
                    font-family: 'Georgia', serif;
                    background: var(--bg);
                    color: var(--text);
                    line-height: 1.6;
                }}
                .header {{
                    padding: 40px 20px;
                    text-align: center;
                    border-bottom: 2px solid var(--text);
                    background: #fff;
                }}
                .logo {{
                    font-size: 2.5rem;
                    font-weight: 900;
                    letter-spacing: -1px;
                    margin: 10px 0;
                }}
                .tagline {{
                    letter-spacing: 3px;
                    font-size: 0.7rem;
                    text-transform: uppercase;
                    color: var(--dim);
                }}
                .nav-bar {{
                    display: flex;
                    justify-content: center;
                    background: var(--text);
                    position: sticky;
                    top: 0;
                    z-index: 100;
                    flex-wrap: wrap;
                }}
                .nav-btn {{
                    padding: 12px 20px;
                    color: #fff;
                    text-decoration: none;
                    font-size: 0.8rem;
                    text-transform: uppercase;
                    cursor: pointer;
                    border: none;
                    background: none;
                    font-family: inherit;
                }}
                .nav-btn.active {{
                    background: var(--accent);
                }}
                .content-wrapper {{ max-width: 800px; margin: 0 auto; padding: 20px; }}
                .zone-content {{ display: none; }}
                .zone-content.active {{ display: block; }}
                .entry {{
                    margin-bottom: 40px;
                    padding-bottom: 20px;
                    border-bottom: 1px solid #ddd;
                }}
                .entry-meta {{
                    font-size: 0.75rem;
                    color: var(--dim);
                    text-transform: uppercase;
                    letter-spacing: 0.5px;
                    margin-bottom: 8px;
                }}
                .entry-title {{
                    font-size: 1.5rem;
                    font-weight: bold;
                    margin: 10px 0;
                    line-height: 1.3;
                }}
                .entry-body {{ 
                    font-size: 1rem; 
                    background: #fff; 
                    padding: 25px; 
                    border-left: 4px solid var(--accent);
                    margin: 20px 0;
                    white-space: pre-wrap;
                    line-height: 1.7;
                }}
                .entry-body p {{ margin-bottom: 1em; }}
                .entry-link {{ margin-top: 15px; }}
                .entry-link a {{
                    color: var(--accent);
                    text-decoration: none;
                    font-weight: 500;
                }}
                .entry-link a:hover {{ text-decoration: underline; }}
                .footer {{
                    text-align: center;
                    padding: 30px;
                    color: var(--dim);
                    font-size: 0.8rem;
                    border-top: 1px solid #ddd;
                    margin-top: 20px;
                }}
                @media (max-width: 600px) {{
                    .content-wrapper {{ padding: 15px; }}
                    .entry-title {{ font-size: 1.3rem; }}
                    .entry-body {{ padding: 15px; }}
                    .nav-btn {{ padding: 10px 12px; font-size: 0.7rem; }}
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <div class="tagline">OFFLINE INTELLIGENCE SYSTEM</div>
                <div class="logo">SGNL-9</div>
                <div class="tagline">{timestamp}</div>
            </div>
        """
    
    def _build_nav(self, zones: List[str]) -> str:
        nav = '<div class="nav-bar">'
        for i, zone in enumerate(zones):
            active = 'active' if i == 0 else ''
            nav += f'<button class="nav-btn {active}" onclick="showZone(\'{zone}\')">{zone}</button>'
        nav += '</div>'
        return nav
    
    def _build_zone(self, zone: str, articles: List[Dict], active: bool) -> str:
        active_class = 'active' if active else ''
        zone_color = WORLD_ZONES.get(zone, {}).get('color', self.accent)
        
        content = f'<div id="zone-{zone}" class="zone-content {active_class}">'
        
        if not articles:
            content += f'<div style="text-align:center; padding:60px; color:var(--dim);">📡 No signals detected in {zone}</div>'
        else:
            for article in articles:
                article_id = f"art_{hash(article['url'])}"
                title = html.escape(article.get('title', 'Untitled'))
                source = html.escape(article.get('source', 'Unknown'))
                pub_date = html.escape(article.get('pub_date', 'Recent'))
                url = article.get('url', '#')
                content_text = article.get('content', '')
                
                content += f"""
                <div class="entry">
                    <div class="entry-meta">
                        {source} / {zone} / {pub_date}
                    </div>
                    <div class="entry-title">{title}</div>
                    <div id="body-{article_id}" class="entry-body" style="display:none;">
                        {content_text[:8000]}
                        <div class="entry-link" style="margin-top:20px;">
                            <a href="javascript:toggleArticle('{article_id}')">[ CLOSE ]</a>
                        </div>
                    </div>
                    <div id="link-{article_id}" class="entry-link">
                        <a href="javascript:toggleArticle('{article_id}')">📖 READ FULL ARTICLE</a>
                        <span style="margin-left:15px;">↗ <a href="{url}" target="_blank">Original Source</a></span>
                    </div>
                </div>
                """
        
        content += '</div>'
        return content
    
    def _build_footer(self) -> str:
        return """
            <div class="footer">
                SGNL-9 • Generated for offline reading • Global Intelligence Kiosk
            </div>
            <script>
                function showZone(zoneId) {
                    document.querySelectorAll('.zone-content').forEach(z => z.classList.remove('active'));
                    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
                    document.getElementById('zone-' + zoneId).classList.add('active');
                    event.target.classList.add('active');
                    window.scrollTo(0, 0);
                }
                function toggleArticle(id) {
                    var body = document.getElementById('body-' + id);
                    var link = document.getElementById('link-' + id);
                    if (body.style.display === 'none') {
                        body.style.display = 'block';
                        link.style.display = 'none';
                    } else {
                        body.style.display = 'none';
                        link.style.display = 'block';
                    }
                }
            </script>
        </body>
        </html>
        """