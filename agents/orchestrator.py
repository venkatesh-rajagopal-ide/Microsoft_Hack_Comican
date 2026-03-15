"""Orchestrator — deterministic pipeline for comic generation.

Ties all ComiCan agents together. Respects feature flags so the app
works at every phase: story-only → +images → +memory → +audio.

Two modes:
  1. Simple (default): Direct async calls in sequence — no Workflow overhead.
  2. Workflow: Full MAF Executors + Edges (uncomment when ready).

The simple mode is used in Phase 1 because it's easier to debug and
the Workflow adds complexity that isn't needed until we have parallel
executors (Image + Audio in Phase 2+).

MAF Concepts: Agent composition, graceful degradation
"""

import logging
import time
from typing import Optional
from dataclasses import dataclass, field

from config import Config

logger = logging.getLogger(__name__)


@dataclass
class ComicResult:
    """Complete result from the comic generation pipeline."""
    title: str = "Untitled Comic"
    style: str = "manga"
    story: dict = field(default_factory=dict)
    characters: list = field(default_factory=list)
    panel_images: list = field(default_factory=list)   # list of PIL Images or file paths
    audio_files: list = field(default_factory=list)     # list of audio file paths
    intro_audio: str = None                             # intro narration audio path
    conclusion_audio: str = None                        # conclusion narration audio path
    context_used: str = ""
    errors: list = field(default_factory=list)          # non-fatal errors logged here
    timings: dict = field(default_factory=dict)         # step → duration in seconds


async def generate_comic(
    prompt: str,
    style: str = None,
    progress_callback=None,
) -> ComicResult:
    """
    Run the full comic generation pipeline.

    Pipeline order: Memory → Story → Character → Image → Audio
    Each step is feature-flagged and wrapped in try/except.
    The pipeline NEVER crashes — it always returns a ComicResult.

    Args:
        prompt: User's story prompt
        style: Visual style (manga, shonen, etc.)
        progress_callback: Optional callable(step_name, progress_pct)

    Returns:
        ComicResult with whatever data was successfully generated
    """
    style = style or Config.DEFAULT_STYLE
    result = ComicResult(style=style)

    def _report(step: str, pct: float):
        if progress_callback:
            try:
                progress_callback(step, pct)
            except Exception:
                pass

    # ── Step 1: Memory (retrieve context) ────────────────────────
    if Config.ENABLE_MEMORY:
        _report("Retrieving story context...", 0.05)
        t0 = time.time()
        try:
            from agents.memory_agent import retrieve_context
            result.context_used = await retrieve_context(prompt)
            logger.info(f"Memory context retrieved ({len(result.context_used)} chars)")
        except Exception as e:
            logger.warning(f"MemoryAgent skipped: {e}")
            result.errors.append(f"memory: {e}")
        result.timings["memory"] = time.time() - t0
    else:
        logger.info("Memory disabled (ENABLE_MEMORY=false)")

    # ── Step 2: Story Generation ─────────────────────────────────
    _report("Generating story...", 0.15)
    t0 = time.time()
    try:
        from agents.story_agent import generate_story
        result.story = await generate_story(
            prompt=prompt,
            style=style,
            context=result.context_used,
        )
        result.title = result.story.get("title", f"Comic: {prompt[:40]}")
        result.story["style"] = style   # ensure image agent uses the selected style
        logger.info(f"Story generated: '{result.title}'")
    except Exception as e:
        logger.error(f"StoryAgent failed critically: {e}")
        result.errors.append(f"story: {e}")
        # Minimal fallback so downstream steps have something to work with
        result.story = {
            "title": f"Comic: {prompt[:40]}",
            "style": style,
            "panels": [
                {
                    "panel_number": i + 1,
                    "scene_description": prompt,
                    "dialogue": "",
                    "characters": [],
                    "emotion": "calm",
                }
                for i in range(Config.COMIC_NUM_PANELS)
            ],
        }
        result.title = result.story["title"]
    result.timings["story"] = time.time() - t0

    # ── Step 3: Character Extraction ─────────────────────────────
    if Config.ENABLE_CHARACTER_CONSISTENCY:
        _report("Analyzing characters...", 0.35)
        t0 = time.time()
        try:
            from agents.character_agent import extract_characters
            result.characters = await extract_characters(result.story)
            logger.info(f"Extracted {len(result.characters)} characters")
        except Exception as e:
            logger.warning(f"CharacterAgent skipped: {e}")
            result.errors.append(f"character: {e}")
        result.timings["character"] = time.time() - t0
    else:
        logger.info("Character consistency disabled")

    # ── Step 4: Image Generation ─────────────────────────────────
    if Config.ENABLE_IMAGE_GEN:
        _report("Generating panel images...", 0.45)
        t0 = time.time()
        try:
            from agents.image_agent import generate_images
            result.panel_images = await generate_images(
                story=result.story,
                characters=result.characters,
            )
            logger.info(f"Generated {len(result.panel_images)} panel images")
        except Exception as e:
            logger.warning(f"ImageAgent failed: {e}")
            result.errors.append(f"image: {e}")
            result.panel_images = _placeholder_panels(result.story)
        result.timings["image"] = time.time() - t0
    else:
        logger.info("Image generation disabled — using placeholders")
        result.panel_images = _placeholder_panels(result.story)

    # ── Step 5: Audio Generation ─────────────────────────────────
    if Config.ENABLE_AUDIO:
        _report("Generating dialogue audio...", 0.70)
        t0 = time.time()
        try:
            from agents.audio_agent import generate_audio
            result.audio_files = await generate_audio(result.story)
            logger.info(f"Generated {len(result.audio_files)} audio files")
        except Exception as e:
            logger.warning(f"AudioAgent skipped: {e}")
            result.errors.append(f"audio: {e}")
        result.timings["audio"] = time.time() - t0

        # Step 5b: Intro/Conclusion narration
        _report("Generating intro & conclusion narration...", 0.85)
        t0 = time.time()
        try:
            from agents.audio_agent import generate_intro_conclusion_audio
            intro_conc = await generate_intro_conclusion_audio(result.story)
            result.intro_audio = intro_conc.get("intro")
            result.conclusion_audio = intro_conc.get("conclusion")
            logger.info("Intro/conclusion audio generated")
        except Exception as e:
            logger.warning(f"Intro/conclusion audio skipped: {e}")
            result.errors.append(f"intro_audio: {e}")
        result.timings["intro_audio"] = time.time() - t0
    else:
        logger.info("Audio disabled (ENABLE_AUDIO=false)")

    # ── Step 6: Store to memory ──────────────────────────────────
    if Config.ENABLE_MEMORY:
        _report("Saving to memory...", 0.90)
        try:
            from agents.memory_agent import store_story
            await store_story(result.story)
        except Exception as e:
            logger.warning(f"Memory storage skipped: {e}")
            result.errors.append(f"memory_store: {e}")

    _report("Done!", 1.0)
    total = sum(result.timings.values())
    logger.info(f"Pipeline complete in {total:.1f}s — errors: {len(result.errors)}")
    return result


def _placeholder_panels(story: dict) -> list:
    """Create simple text-based placeholder panel images."""
    from PIL import Image, ImageDraw, ImageFont

    panels = []
    for panel in story.get("panels", []):
        img = Image.new("RGB", (Config.COMIC_PANEL_WIDTH, Config.COMIC_PANEL_HEIGHT), "#1a1a2e")
        draw = ImageDraw.Draw(img)

        # Panel number
        num = panel.get("panel_number", "?")
        draw.text((40, 30), f"Panel {num}", fill="#e94560", font=None)

        # Scene description (word-wrapped rough)
        scene = panel.get("scene_description", "")[:200]
        y = 80
        for i in range(0, len(scene), 40):
            draw.text((40, y), scene[i:i+40], fill="#eaeaea", font=None)
            y += 20

        # Dialogue
        dialogue = panel.get("dialogue", "")[:120]
        y += 20
        draw.text((40, y), f'"{dialogue}"', fill="#0f3460", font=None)

        panels.append(img)
    return panels
