import os
from datetime import datetime

class SGNL9Styler:
    def __init__(self, output_file="sgnl9_briefing.html"):
        self.output_file = output_file
        self.zones = ['Western', 'Europe', 'Asia', 'Mideast']
        self.bg_color = "#fdfbf7"
        self.accent = "#a32a2a"
        self.text_color = "#1a1a1a"

    def generate(self, articles):
        """The Master Bake: Assembles all components into the HTML file"""
        total = len(articles)
        counts = {z: len([a for a in articles if a['zone'].title() == z]) for z in self.zones}
        
        html = self._build_header(total)
        html += self._build_nav()
        
        html += '<div class="content-wrapper">'
        html += self._build_exec_summary(articles, counts)
        
        for zone in self.zones:
            zone_articles = [a for a in articles if a['zone'].title() == zone]
            html += self._build_zone(zone, zone_articles, zone == 'Western')
        html += '</div>'
        
        html += self._build_footer()
        
        with open(self.output_file, 'w', encoding='utf-8') as f:
            f.write(html)
        return os.path.abspath(self.output_file)

    def _build_header(self, total):
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>SGNL-9 // {datetime.now().strftime('%d %b %Y')}</title>
            <style>
                :root {{ --bg: {self.bg_color}; --text: {self.text_color}; --accent: {self.accent}; --dim: #666; }}
                body {{ font-family: 'Georgia', serif; background: var(--bg); color: var(--text); line-height: 1.6; margin: 0; }}
                .header {{ padding: 40px 20px; text-align: center; border-bottom: 2px solid var(--text); background: #fff; }}
                .nav-bar {{ display: flex; justify-content: center; background: var(--text); position: sticky; top: 0; z-index: 100; }}
                .nav-btn {{ padding: 15px 25px; color: #fff; text-decoration: none; font-size: 0.8rem; text-transform: uppercase; cursor: pointer; border: none; background: none; }}
                .nav-btn.active {{ background: var(--accent); }}
                .content-wrapper {{ max-width: 800px; margin: 0 auto; padding: 20px; }}
                .exec-summary {{ background: #fff; border: 2px solid var(--text); padding: 20px; margin-bottom: 40px; }}
                .diversity-bar {{ font-family: sans-serif; font-size: 0.75rem; font-weight: bold; margin-top: 10px; border-top: 1px solid #eee; padding-top: 10px; }}
                .zone-content {{ display: none; }}
                .zone-content.active {{ display: block; }}
                .entry {{ margin-bottom: 40px; padding-bottom: 20px; border-bottom: 1px solid #ddd; }}
                .entry-meta {{ font-size: 0.75rem; color: var(--dim); text-transform: uppercase; }}
                .word-count {{ background: #eee; padding: 2px 6px; border-radius: 3px; margin-left: 10px; }}
                .entry-title {{ font-size: 1.8rem; font-weight: 900; margin: 10px 0; }}
                .entry-body {{ white-space: pre-wrap; background: #fff; padding: 25px; border-left: 5px solid var(--accent); margin: 15px 0; font-size: 1.1rem; }}
                a {{ color: var(--accent); text-decoration: none; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1 style="font-size: 3rem; margin:0; letter-spacing:-2px;">SGNL-9</h1>
                <p>SIGNAL DENSITY: {total} ARTICLES</p>
            </div>
        """

    def _build_nav(self):
        nav = '<div class="nav-bar">'
        for zone in self.zones:
            active_class = "active" if zone == 'Western' else ""
            nav += f'<button class="nav-btn {active_class}" onclick="showZone(\'{zone}\', this)">{zone}</button>'
        nav += '</div>'
        return nav

   # def _build_exec_summary(self, articles, counts):
    #    spec_count = len([a for a in articles if "SPEC:" in a['source']])
     #   return f"""
      #  <div class="exec-summary">
       #     <h3 style="margin-top:0;">SUMMARY</h3>
        #    <p>Today's briefing captures <b>{len(articles)}</b> signals. <b>{spec_count}</b> signals are from high-authority specialist sources.</p>
         #   <div class="diversity-bar">
          #      <span style="color:var(--accent)">DIVERSITY:</span> { " // ".join([f"{z}: {counts[z]}" for z in self.zones]) }
           # </div>
       # </div>
       # """

    def _build_zone(self, zone, articles, active):
        content = f'<div id="{zone}" class="zone-content {"active" if active else ""}">'
        if not articles:
            content += '<p style="text-align:center; padding:100px; color:var(--dim);">ZERO SIGNAL</p>'
        else:
            for i, a in enumerate(articles):
                art_id = f"{zone}_{i}"
                word_count = len(a['content'].split())
                content += f"""
                <div class="entry">
                    <div class="entry-meta">
                        {a['source']} // {a['zone']} // <span class="word-count">{word_count} WORDS</span>
                    </div>
                    <div class="entry-title">{a['title']}</div>
                    <div id="body_{art_id}" class="entry-body" style="display:none;">{a['content']}</div>
                    <div id="link_{art_id}">
                        <a href="javascript:toggleArt('{art_id}')"><b>[ READ FULL ARTICLE ]</b></a>
                        <span style="margin-left:15px;"><a href="{a['link']}" target="_blank" style="color:var(--dim);">Source ↗</a></span>
                    </div>
                </div>"""
        return content + "</div>"

    def _build_footer(self):
        return """
            <script>
                function showZone(zoneId, btn) {
                    document.querySelectorAll('.zone-content').forEach(z => z.classList.remove('active'));
                    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
                    document.getElementById(zoneId).classList.add('active');
                    btn.classList.add('active');
                    window.scrollTo(0,0);
                }
                function toggleArt(id) {
                    var body = document.getElementById('body_' + id);
                    if (body.style.display === 'none') { body.style.display = 'block'; }
                    else { body.style.display = 'none'; }
                }
            </script>
        </body></html>
        """
