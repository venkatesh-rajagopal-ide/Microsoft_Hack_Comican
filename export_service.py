"""Export Service for generating downloadable files"""
import io
import os
import zipfile
from typing import List, Dict, Optional
from PIL import Image
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage

class ExportService:
    """Generate downloadable files from stories"""
    
    def generate_pdf(self, story_text: str, images: List[Image.Image] = None, metadata: dict = None) -> bytes:
        """
        Generate PDF with story text and images
        
        Args:
            story_text: The story text
            images: List of PIL Images
            metadata: Story metadata
            
        Returns:
            PDF file as bytes
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        story = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            spaceAfter=30
        )
        story.append(Paragraph("ComiCan AI Story", title_style))
        story.append(Spacer(1, 0.2*inch))
        
        # Metadata
        if metadata:
            meta_text = f"Style: {metadata.get('style', 'N/A')} | Tone: {metadata.get('tone', 'N/A')}"
            story.append(Paragraph(meta_text, styles['Normal']))
            story.append(Spacer(1, 0.3*inch))
        
        # Story text
        paragraphs = story_text.split('\n\n')
        for para in paragraphs:
            if para.strip():
                story.append(Paragraph(para.strip(), styles['BodyText']))
                story.append(Spacer(1, 0.2*inch))
        
        # Images
        if images:
            story.append(PageBreak())
            story.append(Paragraph("Illustrations", styles['Heading2']))
            story.append(Spacer(1, 0.2*inch))
            
            for img in images:
                # Save image to buffer
                img_buffer = io.BytesIO()
                img.save(img_buffer, format='PNG')
                img_buffer.seek(0)
                
                # Add to PDF
                rl_img = RLImage(img_buffer, width=4*inch, height=4*inch)
                story.append(rl_img)
                story.append(Spacer(1, 0.3*inch))
        
        # Build PDF
        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue()

    def generate_comic_pdf(
        self,
        comic_page: Image.Image,
        title: str = "ComiCan Comic",
        metadata: Optional[Dict] = None
    ) -> bytes:
        """
        Generate PDF with comic page

        Args:
            comic_page: Composite manga page (2148x3192)
            title: Comic title
            metadata: Comic metadata

        Returns:
            PDF file as bytes
        """
        buffer = io.BytesIO()

        # Use letter size with custom margins for better fit
        from reportlab.lib.pagesizes import letter
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            leftMargin=0.5*inch,
            rightMargin=0.5*inch,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch
        )
        story = []
        styles = getSampleStyleSheet()

        # Title page
        title_style = ParagraphStyle(
            'ComicTitle',
            parent=styles['Heading1'],
            fontSize=24,
            spaceAfter=15,
            alignment=1  # Center
        )
        story.append(Spacer(1, 0.5*inch))
        story.append(Paragraph(title, title_style))
        story.append(Spacer(1, 0.2*inch))

        # Metadata
        if metadata:
            meta_style = ParagraphStyle(
                'Metadata',
                parent=styles['Normal'],
                fontSize=10,
                alignment=1
            )
            if metadata.get('style'):
                story.append(Paragraph(f"Style: {metadata['style']}", meta_style))
            if metadata.get('prompt'):
                prompt_text = metadata['prompt'][:80] + "..." if len(metadata['prompt']) > 80 else metadata['prompt']
                story.append(Paragraph(f"{prompt_text}", meta_style))
            story.append(Spacer(1, 0.15*inch))

        story.append(Paragraph("Generated with ComiCan AI", styles['Italic']))
        story.append(PageBreak())

        # Comic page - scale to fit page width while maintaining aspect ratio
        img_buffer = io.BytesIO()
        comic_page.save(img_buffer, format='PNG')
        img_buffer.seek(0)

        # Calculate scaled dimensions (manga page is 2148x3192)
        # Letter page usable area: ~7.5" x 10" after margins
        page_width = 7.5 * inch
        page_height = 10 * inch

        # Manga aspect ratio: 2148/3192 = 0.673
        img_aspect = comic_page.width / comic_page.height

        # Scale to fit width
        scaled_width = page_width * 0.95  # 95% of page width for safety
        scaled_height = scaled_width / img_aspect

        # If height is too large, scale by height instead
        if scaled_height > page_height:
            scaled_height = page_height * 0.95
            scaled_width = scaled_height * img_aspect

        rl_img = RLImage(img_buffer, width=scaled_width, height=scaled_height)
        story.append(rl_img)

        # Build PDF
        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue()

    def generate_comic_zip(
        self,
        comic_page: Image.Image,
        panel_images: List[Image.Image],
        audio_files: List[str],
        title: str = "ComiCan_Comic",
        metadata: Optional[Dict] = None
    ) -> bytes:
        """
        Generate ZIP archive with all comic assets

        Args:
            comic_page: Composite manga page
            panel_images: List of 6 individual panel images
            audio_files: List of 6 panel audio file paths
            title: Comic title (used for filenames)
            metadata: Comic metadata

        Returns:
            ZIP file as bytes
        """
        buffer = io.BytesIO()

        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Add comic page
            img_buffer = io.BytesIO()
            comic_page.save(img_buffer, format='PNG')
            zip_file.writestr(f"{title}_full_page.png", img_buffer.getvalue())

            # Add individual panels
            for i, panel in enumerate(panel_images):
                panel_buffer = io.BytesIO()
                panel.save(panel_buffer, format='PNG')
                zip_file.writestr(f"{title}_panel_{i+1}.png", panel_buffer.getvalue())

            # Add audio files
            for i, audio_path in enumerate(audio_files):
                if audio_path and os.path.exists(audio_path):
                    with open(audio_path, 'rb') as f:
                        zip_file.writestr(f"{title}_panel_{i+1}_audio.mp3", f.read())

            # Add metadata as JSON
            if metadata:
                import json
                metadata_str = json.dumps(metadata, indent=2)
                zip_file.writestr(f"{title}_metadata.json", metadata_str)

            # Add README
            readme = self._generate_readme(title, metadata)
            zip_file.writestr("README.txt", readme)

        buffer.seek(0)
        return buffer.getvalue()

    def generate_web_package(
        self,
        comic_page: Image.Image,
        panel_images: List[Image.Image] = None,
        audio_files: List[str] = None,
        title: str = "ComiCan_Comic",
        metadata: Optional[Dict] = None,
        story_data: dict = None,
    ) -> bytes:
        """
        Generate web-ready package with HTML viewer.

        Features:
        - 2×3 grid of individual panel images
        - Auto-highlight panel on audio play
        - Play All auto-advances through panels
        - 1:1 panel-to-audio mapping
        """
        buffer = io.BytesIO()
        panel_images = panel_images or []
        audio_files = audio_files or []

        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Add composite manga page
            if comic_page:
                img_buffer = io.BytesIO()
                comic_page.save(img_buffer, format='PNG')
                zip_file.writestr("comic.png", img_buffer.getvalue())

            # Add individual panel images
            for i, panel in enumerate(panel_images):
                if panel is not None:
                    panel_buffer = io.BytesIO()
                    panel.save(panel_buffer, format='PNG')
                    zip_file.writestr(f"panels/panel_{i+1}.png", panel_buffer.getvalue())

            # Add audio files (1:1 mapping: panel 1 → audio 1)
            for i, audio_path in enumerate(audio_files):
                if audio_path and os.path.exists(audio_path):
                    with open(audio_path, 'rb') as f:
                        zip_file.writestr(f"audio/panel_{i+1}.mp3", f.read())

            # Build dialogue data for display
            dialogues = []
            if story_data and "panels" in story_data:
                for p in story_data["panels"]:
                    dialogues.append({
                        "characters": p.get("characters", []),
                        "dialogue": p.get("dialogue", ""),
                        "scene": p.get("scene_description", ""),
                    })

            panel_count = len(panel_images) if panel_images else 6
            audio_count = len([a for a in audio_files if a])

            html = self._generate_panel_viewer_html(title, panel_count, audio_count, dialogues, metadata)
            zip_file.writestr("index.html", html)

        buffer.seek(0)
        return buffer.getvalue()

    def _generate_panel_viewer_html(
        self,
        title: str,
        panel_count: int,
        audio_count: int,
        dialogues: list,
        metadata,
    ) -> str:
        """Generate self-contained HTML viewer with intro page, panel grid, and conclusion."""
        import json as _json

        dialogues_json = _json.dumps(dialogues) if dialogues else "[]"
        prompt_text = metadata.get("prompt", "") if metadata else ""
        style_text = metadata.get("style", "") if metadata else ""

        # Build panel cards
        panel_cards = ""
        for i in range(panel_count):
            panel_cards += f'''
            <div class="panel-card" id="panel-{i+1}" onclick="playPanel({i+1})">
                <img src="panels/panel_{i+1}.png" alt="Panel {i+1}" />
                <div class="panel-info">
                    <span class="panel-num">Panel {i+1}</span>
                    <div class="dialogue" id="dlg-{i+1}"></div>
                </div>
                <audio id="audio-{i+1}" src="audio/panel_{i+1}.mp3" preload="auto"></audio>
                <div class="play-icon">🔊</div>
            </div>'''

        return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} — ComiCan</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap');
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:'Inter',sans-serif;background:#0a0a1a;color:#eee;min-height:100vh}}

/* ── Opening/Closing full-screen pages ─── */
.full-page{{
  min-height:100vh;display:flex;flex-direction:column;
  align-items:center;justify-content:center;text-align:center;
  padding:40px;position:relative;
}}
.opening{{background:linear-gradient(135deg,#0f3460 0%,#1a1a2e 50%,#e94560 100%)}}
.closing{{background:linear-gradient(135deg,#1a1a2e 0%,#0f3460 50%,#16213e 100%)}}
.full-page h1{{font-size:3rem;font-weight:800;margin-bottom:20px;text-shadow:0 4px 20px rgba(0,0,0,0.5)}}
.full-page h2{{font-size:1.8rem;font-weight:600;margin-bottom:16px}}
.full-page p{{font-size:1.1rem;opacity:0.8;max-width:600px;line-height:1.6}}
.full-page .cta{{
  margin-top:30px;padding:14px 36px;background:#667eea;color:white;
  border:none;border-radius:8px;font-size:16px;font-weight:600;
  cursor:pointer;transition:all 0.3s;
}}
.full-page .cta:hover{{background:#5568d3;transform:translateY(-3px);box-shadow:0 8px 25px rgba(102,126,234,0.4)}}
.full-page audio{{margin-top:20px}}

/* ── Controls bar ─── */
.controls{{
  display:flex;justify-content:center;gap:12px;
  padding:16px;background:#111;position:sticky;top:0;z-index:100;
}}
.controls button{{
  padding:10px 24px;border:none;border-radius:6px;
  font-size:14px;font-weight:600;cursor:pointer;transition:all 0.2s;
}}
.btn-play{{background:#667eea;color:white}}
.btn-play:hover{{background:#5568d3;transform:translateY(-1px)}}
.btn-stop{{background:#333;color:#ccc}}
.btn-stop:hover{{background:#444}}
.now-playing{{
  text-align:center;padding:8px;background:#1a1a2e;
  font-weight:600;font-size:13px;color:#667eea;
}}

/* ── Panel grid ─── */
.panel-grid{{
  display:grid;grid-template-columns:repeat(2,1fr);
  gap:6px;padding:12px;max-width:1100px;margin:0 auto;
}}
.panel-card{{
  position:relative;border-radius:6px;overflow:hidden;
  cursor:pointer;border:3px solid transparent;transition:all 0.4s ease;
}}
.panel-card img{{width:100%;display:block}}
.panel-card:hover{{border-color:rgba(102,126,234,0.4)}}
.panel-card.active{{
  border-color:#667eea;
  box-shadow:0 0 30px rgba(102,126,234,0.6),0 0 60px rgba(102,126,234,0.3);
  transform:scale(1.02);z-index:10;
}}
.panel-card.dimmed{{opacity:0.25;filter:grayscale(0.6)}}
.panel-info{{
  position:absolute;bottom:0;left:0;right:0;padding:10px;
  background:linear-gradient(transparent,rgba(0,0,0,0.85));
}}
.panel-num{{
  background:#667eea;color:white;padding:2px 8px;
  border-radius:3px;font-size:11px;font-weight:600;
}}
.dialogue{{
  margin-top:6px;font-size:12px;color:#fff;
  font-style:italic;line-height:1.3;display:none;
}}
.panel-card.active .dialogue{{display:block}}
.play-icon{{
  position:absolute;top:8px;right:8px;
  background:rgba(0,0,0,0.5);border-radius:50%;
  width:32px;height:32px;display:flex;align-items:center;
  justify-content:center;font-size:14px;opacity:0;transition:opacity 0.2s;
}}
.panel-card:hover .play-icon,.panel-card.active .play-icon{{opacity:1}}

/* ── Footer ─── */
.footer{{text-align:center;padding:20px;color:#555;font-size:12px}}
.footer a{{color:#667eea;text-decoration:none}}
</style>
</head>
<body>

<!-- ── Opening Page ─── -->
<div class="full-page opening" id="opening-page">
  <h1>🎨 {title}</h1>
  <p>{prompt_text[:200]}</p>
  <p style="margin-top:12px;font-size:0.9rem;opacity:0.6">{style_text} · {panel_count} panels</p>
  <audio id="audio-intro" src="audio/intro.mp3" preload="auto"></audio>
  <button class="cta" onclick="startReading()">▶ Start Reading</button>
</div>

<!-- ── Controls ─── -->
<div class="controls" id="main-controls" style="display:none">
  <button class="btn-play" onclick="playAll()">▶ Play All</button>
  <button class="btn-stop" onclick="stopAll()">⏹ Stop</button>
</div>
<div class="now-playing" id="now-playing" style="display:none"></div>

<!-- ── Panel Grid ─── -->
<div class="panel-grid" id="panel-grid" style="display:none">
  {panel_cards}
</div>

<!-- ── Closing Page ─── -->
<div class="full-page closing" id="closing-page" style="display:none">
  <h2>The End</h2>
  <p style="font-size:1rem;opacity:0.7;margin-top:10px">{title}</p>
  <audio id="audio-conclusion" src="audio/conclusion.mp3" preload="auto"></audio>
  <button class="cta" onclick="replayComic()">🔄 Replay</button>
</div>

<div class="footer">
  <p><strong>ComiCan</strong> — Microsoft Agent Framework · Azure OpenAI</p>
</div>

<script>
const dialogues = {dialogues_json};
let isPlaying = false;

// Populate dialogue text
dialogues.forEach((d, i) => {{
  const el = document.getElementById(`dlg-${{i+1}}`);
  if (el && d.dialogue) {{
    const chars = d.characters.join(", ");
    el.innerHTML = chars ? `<strong>${{chars}}:</strong> "${{d.dialogue}}"` : `"${{d.dialogue}}"`;
  }}
}});

function startReading() {{
  // Play intro audio, then show panels
  const intro = document.getElementById('audio-intro');
  document.getElementById('opening-page').style.opacity = '0.5';

  const showPanels = () => {{
    document.getElementById('opening-page').style.display = 'none';
    document.getElementById('main-controls').style.display = 'flex';
    document.getElementById('now-playing').style.display = 'block';
    document.getElementById('panel-grid').style.display = 'grid';
  }};

  if (intro && intro.src) {{
    intro.play().then(() => {{
      intro.onended = showPanels;
    }}).catch(() => showPanels());
  }} else {{
    showPanels();
  }}
}}

function highlightPanel(num) {{
  document.querySelectorAll('.panel-card').forEach(p => {{
    p.classList.remove('active');
    p.classList.add('dimmed');
  }});
  const panel = document.getElementById(`panel-${{num}}`);
  if (panel) {{
    panel.classList.remove('dimmed');
    panel.classList.add('active');
    panel.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
  }}
  const chars = dialogues[num-1]?.characters?.join(", ") || "";
  document.getElementById('now-playing').textContent = `🔊 Panel ${{num}}${{chars ? ' — ' + chars : ''}}`;
}}

function clearHighlight() {{
  document.querySelectorAll('.panel-card').forEach(p => {{
    p.classList.remove('active', 'dimmed');
  }});
  document.getElementById('now-playing').textContent = '';
}}

function playPanel(num) {{
  stopAll();
  const audio = document.getElementById(`audio-${{num}}`);
  if (audio) {{
    highlightPanel(num);
    audio.currentTime = 0;
    audio.play();
    audio.onended = () => clearHighlight();
  }}
}}

async function playAll() {{
  if (isPlaying) return;
  isPlaying = true;

  for (let i = 1; i <= {panel_count}; i++) {{
    if (!isPlaying) break;
    const audio = document.getElementById(`audio-${{i}}`);
    if (audio && audio.src) {{
      highlightPanel(i);
      audio.currentTime = 0;
      await new Promise(resolve => {{
        audio.play().catch(() => resolve());
        audio.onended = () => setTimeout(resolve, 1200);
        audio.onerror = () => resolve();
      }});
    }} else {{
      highlightPanel(i);
      await new Promise(r => setTimeout(r, 2500));
    }}
  }}

  clearHighlight();
  isPlaying = false;

  // Show conclusion
  document.getElementById('panel-grid').style.display = 'none';
  document.getElementById('main-controls').style.display = 'none';
  document.getElementById('now-playing').style.display = 'none';
  document.getElementById('closing-page').style.display = 'flex';

  const conclusion = document.getElementById('audio-conclusion');
  if (conclusion && conclusion.src) {{
    conclusion.play().catch(() => {{}});
  }}
}}

function stopAll() {{
  isPlaying = false;
  for (let i = 1; i <= {panel_count}; i++) {{
    const a = document.getElementById(`audio-${{i}}`);
    if (a) {{ a.pause(); a.currentTime = 0; }}
  }}
  clearHighlight();
}}

function replayComic() {{
  document.getElementById('closing-page').style.display = 'none';
  document.getElementById('opening-page').style.display = 'flex';
  document.getElementById('opening-page').style.opacity = '1';
}}
</script>
</body>
</html>'''


    def _generate_readme(self, title: str, metadata: Optional[Dict]) -> str:
        """Generate README for ZIP package"""
        readme = f"""
{title}
{'=' * len(title)}

Generated with ComiCan AI Comic Generator

Contents:
---------
- {title}_full_page.png       : Complete 6-panel manga page (2148x3192)
- {title}_panel_1.png to _6   : Individual panel images (1024x1024 each)
- {title}_panel_1_audio.mp3 to _6 : Audio narration for each panel
- {title}_metadata.json       : Comic metadata and generation info
- README.txt                  : This file

"""
        if metadata:
            readme += "\nMetadata:\n---------\n"
            if metadata.get('prompt'):
                readme += f"Story Prompt: {metadata['prompt']}\n"
            if metadata.get('style'):
                readme += f"Visual Style: {metadata['style']}\n"
            if metadata.get('timestamp'):
                readme += f"Generated: {metadata['timestamp']}\n"

        readme += """
Usage:
------
- View the full comic page in any image viewer
- Play panel audio files sequentially while viewing
- Use individual panels for editing or social media
- metadata.json contains the story data in JSON format

For best experience, open the web viewer (if included) in a browser.

Powered by:
-----------
- SambaNova Llama 3.1 70B (Story Generation)
- Stable Diffusion XL (Image Generation)
- ElevenLabs (Voice Synthesis)
"""
        return readme

    def _generate_html_viewer(self, title: str, panel_count: int, metadata: Optional[Dict]) -> str:
        """Generate HTML viewer for web package"""
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} - ComiCan Comic</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>
    <div class="container">
        <header>
            <h1>{title}</h1>
            <p class="tagline">Generated with ComiCan AI</p>
        </header>

        <main>
            <div class="comic-viewer">
                <img src="comic.png" alt="{title}" id="comic-page" />

                <div class="panel-overlay">
"""
        # Add clickable panel regions (2x3 grid)
        # Panel positions based on comic_layout.py dimensions
        panel_positions = [
            (0, 0),      # Panel 1: top-left
            (1, 0),      # Panel 2: top-right
            (0, 1),      # Panel 3: middle-left
            (1, 1),      # Panel 4: middle-right
            (0, 2),      # Panel 5: bottom-left
            (1, 2),      # Panel 6: bottom-right
        ]

        for i, (col, row) in enumerate(panel_positions):
            panel_num = i + 1
            html += f'                    <div class="panel-region" data-panel="{panel_num}" data-panel-label="Panel {panel_num}" data-col="{col}" data-row="{row}"></div>\n'

        html += """                </div>
            </div>

            <div class="audio-controls">
                <div id="current-panel-indicator">Now Playing: Introduction</div>
                <h2>Comic Audio Tracks</h2>
                <div class="audio-grid">
                    <div class="audio-item">
                        <span>📖 Introduction</span>
                        <audio id="audio-intro" src="audio/intro.mp3" preload="auto"></audio>
                        <button onclick="playTrack('intro')">▶ Play</button>
                    </div>
"""
        for i in range(panel_count):
            html += f"""                    <div class="audio-item">
                        <span>Panel {i+1}</span>
                        <audio id="audio-{i+1}" src="audio/panel_{i+1}.mp3" preload="auto"></audio>
                        <button onclick="playPanel({i+1})">▶ Play</button>
                    </div>
"""

        html += """                    <div class="audio-item">
                        <span>🎬 Conclusion</span>
                        <audio id="audio-conclusion" src="audio/conclusion.mp3" preload="auto"></audio>
                        <button onclick="playTrack('conclusion')">▶ Play</button>
                    </div>
                </div>
                <div class="playback-controls">
                    <button onclick="playAll()" class="btn-primary">▶ Play All (8 Tracks)</button>
                    <button onclick="stopAll()" class="btn-secondary">⏹ Stop</button>
                </div>
            </div>
        </main>

        <footer>
"""
        if metadata and metadata.get('prompt'):
            html += f'            <p><strong>Story:</strong> {metadata["prompt"]}</p>\n'

        html += """            <p><strong>Powered by:</strong> OpenAI • Gemini • Modal • ElevenLabs • LlamaIndex • Blaxel • Claude Code • SambaNova • Gradio</p>
        </footer>
    </div>

    <script src="comic.js"></script>
</body>
</html>
"""
        return html

    def _generate_css(self) -> str:
        """Generate CSS for web viewer"""
        return """
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: #333;
    min-height: 100vh;
    padding: 20px;
}

.container {
    max-width: 1200px;
    margin: 0 auto;
    background: white;
    border-radius: 12px;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
    overflow: hidden;
}

header {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 30px;
    text-align: center;
}

header h1 {
    font-size: 2.5rem;
    margin-bottom: 10px;
}

.tagline {
    font-size: 1rem;
    opacity: 0.9;
}

main {
    padding: 30px;
}

.comic-viewer {
    position: relative;
    margin-bottom: 30px;
    text-align: center;
}

#comic-page {
    max-width: 100%;
    height: auto;
    border-radius: 8px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.panel-overlay {
    position: absolute;
    top: 0;
    left: 50%;
    transform: translateX(-50%);
    width: 100%;
    max-width: 100%;
    height: 100%;
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    grid-template-rows: repeat(3, 1fr);
    gap: 2%;
    padding: 2%;
}

.panel-region {
    cursor: pointer;
    border: 5px solid transparent;
    border-radius: 8px;
    transition: all 0.3s ease;
    position: relative;
    box-shadow: 0 0 0 rgba(102, 126, 234, 0);
}

.panel-region::before {
    content: attr(data-panel-label);
    position: absolute;
    top: 8px;
    left: 8px;
    background: rgba(0, 0, 0, 0.7);
    color: white;
    padding: 4px 10px;
    border-radius: 4px;
    font-size: 14px;
    font-weight: bold;
    opacity: 0;
    transition: opacity 0.3s ease;
    z-index: 10;
}

.panel-region:hover::before {
    opacity: 1;
}

.panel-region:hover {
    border-color: rgba(102, 126, 234, 0.8);
    background: rgba(102, 126, 234, 0.1);
    box-shadow: 0 0 15px rgba(102, 126, 234, 0.4);
}

.panel-region.active {
    border-color: #667eea;
    background: rgba(102, 126, 234, 0.25);
    animation: pulse-glow 1.5s infinite;
    box-shadow: 0 0 30px rgba(102, 126, 234, 0.8), 0 0 50px rgba(102, 126, 234, 0.5);
}

.panel-region.active::before {
    opacity: 1;
    background: #667eea;
}

@keyframes pulse-glow {
    0%, 100% {
        transform: scale(1);
        box-shadow: 0 0 30px rgba(102, 126, 234, 0.8), 0 0 50px rgba(102, 126, 234, 0.5);
    }
    50% {
        transform: scale(1.03);
        box-shadow: 0 0 40px rgba(102, 126, 234, 1), 0 0 70px rgba(102, 126, 234, 0.7);
    }
}

.audio-controls {
    background: #f7f7f7;
    padding: 20px;
    border-radius: 8px;
}

.audio-controls h2 {
    margin-bottom: 15px;
    color: #667eea;
}

#current-panel-indicator {
    background: #667eea;
    color: white;
    padding: 12px 20px;
    border-radius: 6px;
    text-align: center;
    font-weight: bold;
    font-size: 16px;
    margin-bottom: 15px;
    display: none;
    animation: fade-in 0.3s ease;
    box-shadow: 0 4px 12px rgba(102, 126, 234, 0.3);
}

@keyframes fade-in {
    from { opacity: 0; transform: translateY(-10px); }
    to { opacity: 1; transform: translateY(0); }
}

.audio-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 15px;
    margin-bottom: 20px;
}

.audio-item {
    background: white;
    padding: 15px;
    border-radius: 6px;
    text-align: center;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.1);
}

.audio-item span {
    display: block;
    font-weight: 600;
    margin-bottom: 10px;
    color: #667eea;
}

.audio-item button {
    width: 100%;
    padding: 8px;
    background: #667eea;
    color: white;
    border: none;
    border-radius: 4px;
    cursor: pointer;
    font-size: 14px;
    transition: background 0.3s;
}

.audio-item button:hover {
    background: #5568d3;
}

.playback-controls {
    display: flex;
    justify-content: center;
    gap: 15px;
}

.btn-primary, .btn-secondary {
    padding: 12px 30px;
    font-size: 16px;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    transition: all 0.3s;
}

.btn-primary {
    background: #667eea;
    color: white;
}

.btn-primary:hover {
    background: #5568d3;
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
}

.btn-secondary {
    background: #e0e0e0;
    color: #333;
}

.btn-secondary:hover {
    background: #d0d0d0;
}

footer {
    background: #f0f0f0;
    padding: 20px;
    text-align: center;
    color: #666;
}

footer p {
    margin: 5px 0;
}
"""

    def _generate_javascript(self, panel_count: int) -> str:
        """Generate JavaScript for web viewer"""
        return f"""
let currentPanel = 0;
let isPlaying = false;

// Play specific panel
function playPanel(panelNum) {{
    stopAll();

    const audio = document.getElementById(`audio-${{panelNum}}`);
    const panel = document.querySelector(`[data-panel="${{panelNum}}"]`);

    if (audio) {{
        audio.play();
        highlightPanel(panelNum);

        audio.onended = () => {{
            unhighlightPanel(panelNum);
        }};
    }}
}}

// Play specific track (intro/conclusion)
function playTrack(trackType) {{
    stopAll();

    const audio = document.getElementById(`audio-${{trackType}}`);

    if (audio) {{
        audio.play();
        const indicator = document.getElementById('current-panel-indicator');
        if (indicator) {{
            indicator.textContent = `Now Playing: ${{trackType === 'intro' ? 'Introduction' : 'Conclusion'}}`;
        }}

        audio.onended = () => {{
            if (indicator) {{
                indicator.textContent = 'Playback Complete';
            }}
        }};
    }}
}}

// Play all tracks sequentially (intro + panels + conclusion)
async function playAll() {{
    if (isPlaying) return;

    isPlaying = true;
    currentPanel = 0;

    // Play intro
    if (!isPlaying) return;
    await playTrackAsync('intro');

    // Play all panels
    for (let i = 1; i <= {panel_count}; i++) {{
        if (!isPlaying) break;

        await playPanelAsync(i);
    }}

    // Play conclusion
    if (isPlaying) {{
        await playTrackAsync('conclusion');
    }}

    isPlaying = false;
    currentPanel = 0;
}}

// Play intro/conclusion track async
function playTrackAsync(trackType) {{
    return new Promise((resolve) => {{
        const audio = document.getElementById(`audio-${{trackType}}`);

        if (!audio) {{
            resolve();
            return;
        }}

        const indicator = document.getElementById('current-panel-indicator');
        if (indicator) {{
            indicator.textContent = `Now Playing: ${{trackType === 'intro' ? 'Introduction' : 'Conclusion'}}`;
        }}

        audio.play();

        audio.onended = () => {{
            // Add 2-second pause after track ends
            setTimeout(() => {{
                if (indicator) {{
                    indicator.textContent = 'Transitioning...';
                }}
                resolve();
            }}, 2000);
        }};
    }});
}}

// Play panel and wait for completion
function playPanelAsync(panelNum) {{
    return new Promise((resolve) => {{
        const audio = document.getElementById(`audio-${{panelNum}}`);
        const panel = document.querySelector(`[data-panel="${{panelNum}}"]`);

        if (!audio) {{
            resolve();
            return;
        }}

        highlightPanel(panelNum);
        audio.play();

        audio.onended = () => {{
            // Add 2-second pause after audio ends before moving to next panel
            setTimeout(() => {{
                unhighlightPanel(panelNum);
                resolve();
            }}, 2000);  // 2 second pause for smoother transitions
        }};
    }});
}}

// Stop all audio
function stopAll() {{
    isPlaying = false;

    // Stop intro
    const introAudio = document.getElementById('audio-intro');
    if (introAudio) {{
        introAudio.pause();
        introAudio.currentTime = 0;
    }}

    // Stop all panels
    for (let i = 1; i <= {panel_count}; i++) {{
        const audio = document.getElementById(`audio-${{i}}`);
        if (audio) {{
            audio.pause();
            audio.currentTime = 0;
        }}
        unhighlightPanel(i);
    }}

    // Stop conclusion
    const conclusionAudio = document.getElementById('audio-conclusion');
    if (conclusionAudio) {{
        conclusionAudio.pause();
        conclusionAudio.currentTime = 0;
    }}

    // Hide current panel indicator
    const indicator = document.getElementById('current-panel-indicator');
    if (indicator) {{
        indicator.style.display = 'none';
    }}
}}

// Highlight panel
function highlightPanel(panelNum) {{
    const panel = document.querySelector(`[data-panel="${{panelNum}}"]`);
    if (panel) {{
        panel.classList.add('active');

        // Scroll panel into view with smooth animation
        panel.scrollIntoView({{
            behavior: 'smooth',
            block: 'center',
            inline: 'center'
        }});

        // Update currently playing indicator
        updateCurrentPanelIndicator(panelNum);
    }}
}}

// Remove highlight
function unhighlightPanel(panelNum) {{
    const panel = document.querySelector(`[data-panel="${{panelNum}}"]`);
    if (panel) {{
        panel.classList.remove('active');
    }}
}}

// Update current panel indicator
function updateCurrentPanelIndicator(panelNum) {{
    const indicator = document.getElementById('current-panel-indicator');
    if (indicator) {{
        indicator.textContent = `Now Playing: Panel ${{panelNum}}`;
        indicator.style.display = 'block';
    }}
}}

// Add click handlers to panel regions
document.addEventListener('DOMContentLoaded', () => {{
    const panels = document.querySelectorAll('.panel-region');
    panels.forEach(panel => {{
        panel.addEventListener('click', () => {{
            const panelNum = parseInt(panel.dataset.panel);
            playPanel(panelNum);
        }});
    }});
}});
"""
