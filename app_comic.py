"""ComiCan — AI Comic Generator (Gradio 6)

Main application entry point.
Connects the Gradio UI to the agent orchestrator pipeline.
Full-featured: story, images, audio, speech bubbles, manga layout, export.
"""

import gradio as gr
import asyncio
import tempfile
import io
import os
import logging
from datetime import datetime
from typing import Optional

from config import Config

# Local utilities (pure PIL/ReportLab — no AI dependencies)
from comic_layout import ComicLayout
from speech_bubble_overlay import SpeechBubbleOverlay
from export_service import ExportService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("comican")

# ── Shared instances ─────────────────────────────────────────────
layout_engine = ComicLayout()
bubble_overlay = SpeechBubbleOverlay()
export_service = ExportService()

# Current comic state (for exports)
current_comic_result = None
current_comic_outputs = None  # full outputs dict for export


# ── Core generation function ─────────────────────────────────────

def generate_comic_sync(prompt, style, include_audio, include_bubbles, progress=gr.Progress()):
    """Synchronous wrapper called by the Gradio button."""
    global current_comic_result, current_comic_outputs

    if not prompt or not prompt.strip():
        empty = [None] * 14  # 1 story + 1 manga + 6 panels + 6 audio
        return ("⚠️ Please enter a story prompt.", *empty, "⚠️ No prompt provided.")

    # Extract style name (before the " - " description)
    style_name = style.split(" - ")[0].strip() if " - " in style else style

    try:
        from agents.orchestrator import generate_comic

        def _progress_cb(step, pct):
            progress(pct, desc=step)

        result = asyncio.run(generate_comic(
            prompt=prompt,
            style=style_name,
            progress_callback=_progress_cb,
        ))

        current_comic_result = result

        # ── Format story markdown ────────────────────────────
        story_md = f"# {result.title}\n\n"
        for panel in result.story.get("panels", []):
            num = panel.get("panel_number", "?")
            scene = panel.get("scene_description", "")
            dialogue = panel.get("dialogue", "")
            chars = ", ".join(panel.get("characters", []))

            story_md += f"**Panel {num}** "
            if chars:
                story_md += f"({chars})"
            story_md += f"\n\n*{scene}*\n\n"
            if dialogue:
                story_md += f'> "{dialogue}"\n\n'

        # ── Panel images ─────────────────────────────────────
        panel_imgs = list(result.panel_images[:6])
        while len(panel_imgs) < 6:
            panel_imgs.append(None)

        # ── Speech bubbles ───────────────────────────────────
        if include_bubbles:
            panels_with_bubbles = []
            for i, (img, panel_data) in enumerate(
                zip(panel_imgs, result.story.get("panels", []))
            ):
                if img is not None:
                    dialogue = panel_data.get("dialogue", "")
                    character = (panel_data.get("characters", [None]) or [None])[0] or ""
                    if dialogue:
                        try:
                            position = "top" if i < 2 else ("middle" if i < 4 else "bottom")
                            img = bubble_overlay.add_dialogue_to_panel(
                                img.copy(), dialogue, character, position
                            )
                        except Exception as e:
                            logger.warning(f"Bubble overlay failed for panel {i+1}: {e}")
                panels_with_bubbles.append(img)
            panel_imgs = panels_with_bubbles

        # ── Manga page composite ─────────────────────────────
        manga_path = None
        manga_page = None
        valid_panels = [p for p in panel_imgs if p is not None]
        if len(valid_panels) == 6:
            try:
                manga_page = layout_engine.create_manga_page(valid_panels)
                manga_temp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
                manga_page.save(manga_temp.name)
                manga_path = manga_temp.name
            except Exception as e:
                logger.warning(f"Manga layout failed: {e}")

        # ── Audio outputs ────────────────────────────────────
        audio_outputs = []
        for i in range(6):
            if i < len(result.audio_files) and result.audio_files[i]:
                audio_path = result.audio_files[i]
                if os.path.exists(audio_path):
                    audio_outputs.append(audio_path)
                else:
                    audio_outputs.append(None)
            else:
                audio_outputs.append(None)

        # ── Store for export ─────────────────────────────────
        current_comic_outputs = {
            "story_data": result.story,
            "panel_images": panel_imgs,
            "manga_page": manga_page,
            "audio_files": result.audio_files,
            "intro_audio": getattr(result, "intro_audio", None),
            "conclusion_audio": getattr(result, "conclusion_audio", None),
            "metadata": {
                "title": result.title,
                "prompt": prompt,
                "style": result.style,
                "timestamp": datetime.now().isoformat(),
                "panel_count": len(result.story.get("panels", [])),
            },
        }

        # ── Status ───────────────────────────────────────────
        errors_str = ""
        if result.errors:
            errors_str = "\n\n**Warnings:**\n" + "\n".join(f"- {e}" for e in result.errors)

        timings_str = " | ".join(f"{k}: {v:.1f}s" for k, v in result.timings.items())
        audio_count = len([a for a in result.audio_files if a])

        status = f"""✅ **Comic Generated!**

**Title:** {result.title}
**Panels:** {len(result.story.get('panels', []))}
**Audio Tracks:** {audio_count}
**Style:** {result.style}
**Timings:** {timings_str}
{errors_str}"""

        return (story_md, manga_path, *panel_imgs, *audio_outputs, status)

    except Exception as e:
        logger.error(f"Generation failed: {e}", exc_info=True)
        error_msg = f"❌ **Error:** {str(e)}\n\nPlease check your `.env` configuration."
        empty = [None] * 13  # 1 manga + 6 panels + 6 audio
        return (error_msg, *empty, error_msg)


def export_comic_sync(export_format):
    """Export current comic in the selected format."""
    global current_comic_outputs

    if not current_comic_outputs:
        return None, "⚠️ No comic to export. Generate a comic first."

    try:
        manga_page = current_comic_outputs.get("manga_page")
        panel_images = current_comic_outputs.get("panel_images", [])
        audio_files = current_comic_outputs.get("audio_files", [])
        metadata = current_comic_outputs.get("metadata", {})
        title = metadata.get("title", "ComiCan_Comic").replace(" ", "_")

        if export_format == "pdf" and manga_page:
            pdf_bytes = export_service.generate_comic_pdf(
                comic_page=manga_page,
                title=metadata.get("title", "ComiCan Comic"),
                metadata=metadata,
            )
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as f:
                f.write(pdf_bytes)
                return f.name, "✅ Exported as PDF!"

        elif export_format == "zip":
            zip_bytes = export_service.generate_comic_zip(
                comic_page=manga_page,
                panel_images=[p for p in panel_images if p],
                audio_files=[a for a in audio_files if a],
                title=title,
                metadata=metadata,
            )
            with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as f:
                f.write(zip_bytes)
                return f.name, "✅ Exported as ZIP (all assets)!"

        elif export_format == "web":
            # Gather intro/conclusion audio for the web viewer
            intro_audio = current_comic_outputs.get("intro_audio")
            conclusion_audio = current_comic_outputs.get("conclusion_audio")
            story_data = current_comic_outputs.get("story_data", {})

            # Build combined audio list: panel audio + intro/conclusion handled separately
            all_audio = list(audio_files)  # panel audio (1:1 mapping)

            web_bytes = export_service.generate_web_package(
                comic_page=manga_page,
                panel_images=[p for p in panel_images if p],
                audio_files=all_audio,
                title=title,
                metadata=metadata,
                story_data=story_data,
            )

            # Add intro/conclusion audio into the zip manually
            import zipfile as _zf
            output_buffer = io.BytesIO(web_bytes)
            with _zf.ZipFile(output_buffer, 'a') as zf:
                if intro_audio and os.path.exists(intro_audio):
                    with open(intro_audio, 'rb') as f:
                        zf.writestr("audio/intro.mp3", f.read())
                if conclusion_audio and os.path.exists(conclusion_audio):
                    with open(conclusion_audio, 'rb') as f:
                        zf.writestr("audio/conclusion.mp3", f.read())

            with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as f:
                f.write(output_buffer.getvalue())
                return f.name, "✅ Exported as Web Viewer!"

        return None, "⚠️ Export format not supported or no manga page available."

    except Exception as e:
        logger.error(f"Export failed: {e}")
        return None, f"❌ Export failed: {str(e)}"


# ── Gradio UI ────────────────────────────────────────────────────

FALLBACK_PROMPTS = [
    "A young monk discovers ancient scrolls that teach forbidden martial arts. When shadow warriors attack the temple, she must master the techniques before dawn to save her masters and protect the sacred texts.",
    "In a neon-lit city where music controls technology, a street violinist accidentally awakens a dormant AI. Together they must perform the perfect symphony to prevent a corporate takeover of all sound.",
]


def generate_example_prompts():
    """Generate 2 creative example prompts using Azure OpenAI. Falls back to static prompts."""
    try:
        import openai
        client = openai.AzureOpenAI(
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_OPENAI_API_VERSION,
            azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
        )
        response = client.chat.completions.create(
            model=Config.AZURE_CHAT_DEPLOYMENT,
            messages=[
                {"role": "system", "content": "You are a creative comic story writer. Generate concise, engaging comic prompts."},
                {"role": "user", "content": "Generate 2 diverse, creative comic story prompts. Each should be 30-40 words with characters, setting, and conflict. Make them diverse genres. Return only the 2 prompts, one per paragraph."},
            ],
            temperature=0.9,
            max_completion_tokens=300,
        )
        text = response.choices[0].message.content
        examples = [ex.strip() for ex in text.split("\n\n") if ex.strip()][:2]
        if len(examples) >= 2:
            return examples
    except Exception as e:
        logger.info(f"Using fallback example prompts: {e}")
    return FALLBACK_PROMPTS


EXAMPLE_PROMPTS = generate_example_prompts()


with gr.Blocks(
    title="ComiCan — AI Comic Generator",
) as demo:

    gr.Markdown(f"""
    <div style="text-align: center;">

    # 🎨 ComiCan — AI Comic Generator

    ### Generate 6-panel manga comics with AI

    Powered by **Microsoft Agent Framework** · **Azure OpenAI** ({Config.AZURE_CHAT_DEPLOYMENT} · gpt-image-1.5 · gpt-audio-1.5)

    </div>
    """)

    with gr.Row():
        # ── Left column: Input ───────────────────────────────
        with gr.Column(scale=1):
            gr.Markdown("### 📝 Story Input")

            prompt_input = gr.Textbox(
                label="Comic Story Prompt",
                placeholder="Describe your comic story idea...",
                lines=4,
                max_lines=8,
                max_length=800,
            )

            style_input = gr.Dropdown(
                label="🎨 Visual Style",
                choices=[
                    "anime - Vibrant full color, Japanese animation",
                    "comic - Classic American comic, full color",
                    "cartoon - Playful colorful animation",
                    "webcomic - Modern digital art, full color",
                    "manga - Japanese black & white ink",
                    "shonen - Action manga, high contrast B&W",
                    "shoujo - Romantic manga, soft greyscale",
                ],
                value="anime - Vibrant full color, Japanese animation",
            )

            with gr.Row():
                include_audio_checkbox = gr.Checkbox(
                    label="🎤 Audio", value=Config.ENABLE_AUDIO)
                include_bubbles_checkbox = gr.Checkbox(
                    label="💬 Bubbles", value=True)

            generate_btn = gr.Button("🎨 Generate Comic", variant="primary", size="lg")
            status_output = gr.Markdown("")

            refresh_examples_btn = gr.Button("🎲 Refresh Example Prompts", size="sm")
            with gr.Row():
                with gr.Column():
                    example1_box = gr.Textbox(
                        value=EXAMPLE_PROMPTS[0], label="Example 1",
                        lines=2, interactive=False)
                    use_example1_btn = gr.Button("⬆️ Use This", size="sm")
                with gr.Column():
                    example2_box = gr.Textbox(
                        value=EXAMPLE_PROMPTS[1] if len(EXAMPLE_PROMPTS) > 1 else "",
                        label="Example 2", lines=2, interactive=False)
                    use_example2_btn = gr.Button("⬆️ Use This", size="sm")

            def _refresh_examples():
                new_prompts = generate_example_prompts()
                return new_prompts[0], new_prompts[1] if len(new_prompts) > 1 else ""

            refresh_examples_btn.click(
                fn=_refresh_examples, inputs=[], outputs=[example1_box, example2_box])
            use_example1_btn.click(fn=lambda txt: txt, inputs=[example1_box], outputs=[prompt_input])
            use_example2_btn.click(fn=lambda txt: txt, inputs=[example2_box], outputs=[prompt_input])

        # ── Right column: Output ─────────────────────────────
        with gr.Column(scale=2):
            gr.Markdown("### 📖 Manga Page")
            manga_page_output = gr.Image(
                label="2×3 Manga Layout (2148×3192)",
                type="filepath",
                height=700,
            )
            # Feature flags indicator
            flags = []
            flags.append("✅ Story")
            flags.append("✅ Images" if Config.ENABLE_IMAGE_GEN else "⬜ Images")
            flags.append("✅ Characters" if Config.ENABLE_CHARACTER_CONSISTENCY else "⬜ Characters")
            flags.append("✅ Memory" if Config.ENABLE_MEMORY else "⬜ Memory")
            flags.append("✅ Audio" if Config.ENABLE_AUDIO else "⬜ Audio")
            gr.Markdown(f"**Features:** {' · '.join(flags)}")

    # ── Story Script ─────────────────────────────────────────
    with gr.Row():
        gr.Markdown("## 📜 Story Script")
    with gr.Row():
        story_output = gr.Markdown(label="Comic Script")

    # ── Individual panels (2×3 grid) ─────────────────────────
    with gr.Row():
        gr.Markdown("## 🖼️ Individual Panels (1024×1024)")

    panel_outputs = []
    for row in range(3):
        with gr.Row():
            for col in range(2):
                idx = row * 2 + col + 1
                p = gr.Image(label=f"Panel {idx}", type="pil", height=300)
                panel_outputs.append(p)

    # ── Audio players ────────────────────────────────────────
    with gr.Row():
        gr.Markdown("## 🎤 Panel Audio")

    audio_outputs = []
    with gr.Row():
        for i in range(3):
            a = gr.Audio(label=f"Panel {i+1} Audio", type="filepath", interactive=False)
            audio_outputs.append(a)
    with gr.Row():
        for i in range(3, 6):
            a = gr.Audio(label=f"Panel {i+1} Audio", type="filepath", interactive=False)
            audio_outputs.append(a)

    # ── Export ────────────────────────────────────────────────
    with gr.Row():
        gr.Markdown("## 💾 Download Comic")

    with gr.Row():
        with gr.Column():
            export_format_input = gr.Radio(
                label="Export Format",
                choices=[
                    ("PDF (Comic Only)", "pdf"),
                    ("ZIP Package (All Assets + Audio)", "zip"),
                    ("Web Viewer (Interactive HTML)", "web"),
                ],
                value="web",
            )
            export_btn = gr.Button("📥 Download", variant="secondary")
            export_status = gr.Markdown("")

        with gr.Column():
            download_output = gr.File(label="Download File")

    # ── Wire up buttons ──────────────────────────────────────
    generate_btn.click(
        fn=generate_comic_sync,
        inputs=[prompt_input, style_input, include_audio_checkbox, include_bubbles_checkbox],
        outputs=[story_output, manga_page_output, *panel_outputs, *audio_outputs, status_output],
    )

    export_btn.click(
        fn=export_comic_sync,
        inputs=[export_format_input],
        outputs=[download_output, export_status],
    )

    gr.Markdown("""
    ---
    **ComiCan** — Built with Microsoft Agent Framework · Azure OpenAI · Gradio 6
    """)


# ── Launch ───────────────────────────────────────────────────────

if __name__ == "__main__":
    # Disable Gradio telemetry/analytics prints
    import os
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    
    # Silence the noisy httpx INFO logs from Gradio
    import logging
    logging.getLogger("httpx").setLevel(logging.WARNING)

    print("🎨 Starting ComiCan...")
    print(f"   Story:        ON ({Config.AZURE_CHAT_DEPLOYMENT})")
    print(f"   Image Gen:    {'ON (gpt-image-1.5)' if Config.ENABLE_IMAGE_GEN else 'OFF (placeholder)'}")
    print(f"   Characters:   {'ON' if Config.ENABLE_CHARACTER_CONSISTENCY else 'OFF'}")
    print(f"   Memory:       {'ON (Azure AI Search)' if Config.ENABLE_MEMORY else 'OFF'}")
    print(f"   Audio:        {'ON (gpt-audio-1.5)' if Config.ENABLE_AUDIO else 'OFF'}")
    print("🌐 Opening Gradio interface...")

    demo.launch(
        server_name="0.0.0.0",
        server_port=7861,
        share=False,
    )
