"""Image Agent — generates manga panel images using gpt-image-1.5.

Supports two modes:
  1. Responses API built-in tool: gpt-5.4 reasons + generates via image_generation tool
  2. Direct API: Calls gpt-image-1.5 directly via Azure OpenAI Images endpoint

Uses face preservation and reference images for character consistency when available.

MAF Concepts: Agent, Function Tools, Responses API built-in tools
Model: gpt-image-1.5 (Azure OpenAI)
"""

import base64
import io
import logging
import os
import tempfile
from typing import Optional

from PIL import Image

from config import Config

logger = logging.getLogger(__name__)


STYLE_DIRECTIVES = {
    "manga": "black and white, greyscale ink wash, screentone shading, no color",
    "anime": "vibrant full color, cel-shaded, clean line art",
    "shonen": "high contrast black and white with bold screentones, dynamic action lines",
    "shoujo": "soft greyscale with delicate line work, floral accents, sparkle effects",
    "comic": "full color, bold outlines, halftone dots, American comic book style",
    "cartoon": "full color, rounded shapes, exaggerated expressions, clean flat colors",
    "webcomic": "full color, clean digital art, modern illustration style",
}


def _build_panel_prompt(panel: dict, characters: list, style: str) -> str:
    """Build a detailed image generation prompt for a single panel."""
    scene = panel.get("scene_description", "")
    emotion = panel.get("emotion", "")
    panel_chars = panel.get("characters", [])

    # Find matching character profiles
    char_descriptions = []
    for char_name in panel_chars:
        for profile in characters:
            if profile.get("name", "").lower() == char_name.lower():
                appearance = profile.get("appearance", {})
                outfit = profile.get("outfit", "")
                desc = f"{char_name}: {appearance.get('hair', '')} hair, {appearance.get('eyes', '')} eyes, {appearance.get('build', 'average')} build, wearing {outfit}"
                char_descriptions.append(desc)
                break

    # Get style-specific color/rendering directive
    style_directive = STYLE_DIRECTIVES.get(style.lower(), STYLE_DIRECTIVES["manga"])

    parts = [
        f"A single {style} style illustration showing ONE scene only.",
        f"Art style: {style_directive}.",
        f"Scene: {scene}",
        f"Mood: {emotion}" if emotion else "",
    ]
    if char_descriptions:
        parts.append("Characters: " + "; ".join(char_descriptions))
    parts.append("High quality, detailed artwork, clean linework. This must be a SINGLE scene — do NOT split into multiple panels, strips, or sub-frames. Do NOT include any text, speech bubbles, or captions in the image.")

    return " ".join(p for p in parts if p)


async def generate_images(
    story: dict,
    characters: list = None,
) -> list:
    """
    Generate panel images for a comic story.

    Args:
        story: Story dict with panels[]
        characters: Character profiles for consistency (optional)

    Returns:
        List of PIL Image objects (one per panel)
    """
    characters = characters or []
    style = story.get("style", Config.DEFAULT_STYLE)
    panels = story.get("panels", [])
    images = []

    for panel in panels:
        num = panel.get("panel_number", "?")
        logger.info(f"Generating image for panel {num}...")

        try:
            img = await _generate_single_panel(panel, characters, style)
            images.append(img)
            logger.info(f"Panel {num} image generated")
        except Exception as e:
            logger.warning(f"Panel {num} image failed: {e}")
            images.append(_placeholder_panel(panel))

    return images


async def _generate_single_panel(
    panel: dict,
    characters: list,
    style: str,
) -> Image.Image:
    """Generate a single panel image via Azure OpenAI Images API."""
    import openai

    prompt = _build_panel_prompt(panel, characters, style)

    # Use Azure OpenAI Images endpoint directly
    client = openai.AzureOpenAI(
        api_key=Config.AZURE_OPENAI_API_KEY,
        api_version=Config.AZURE_OPENAI_API_VERSION,
        azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
    )

    response = client.images.generate(
        model=Config.AZURE_IMAGE_DEPLOYMENT,
        prompt=prompt,
        size="1024x1024",
        quality="high",
    )

    # Decode the image
    image_data = response.data[0]
    if hasattr(image_data, "b64_json") and image_data.b64_json:
        img_bytes = base64.b64decode(image_data.b64_json)
        return Image.open(io.BytesIO(img_bytes)).convert("RGB")
    elif hasattr(image_data, "url") and image_data.url:
        import requests
        resp = requests.get(image_data.url, timeout=30)
        return Image.open(io.BytesIO(resp.content)).convert("RGB")
    else:
        raise ValueError("No image data in response")


async def generate_images_via_responses_api(
    story: dict,
    characters: list = None,
) -> list:
    """
    Alternative: Use Responses API built-in image_generation tool.

    A gpt-5.4 agent reasons about the panel and generates the image
    in a single API call via the built-in tool.
    """
    from agents.clients import get_responses_client

    characters = characters or []
    style = story.get("style", Config.DEFAULT_STYLE)
    panels = story.get("panels", [])
    images = []

    client = get_responses_client(Config.AZURE_CHAT_DEPLOYMENT)
    agent = client.as_agent(
        name="ImageCreator",
        instructions="Generate high-quality manga panel images based on scene descriptions.",
        default_options={"temperature": 0.7},
    )

    for panel in panels:
        try:
            prompt = _build_panel_prompt(panel, characters, style)
            result = await agent.run(
                prompt,
                tools=[{"type": "image_generation"}],
            )

            # Extract image from response
            for output in result.output:
                if output.type == "image_generation_call":
                    img_bytes = base64.b64decode(output.result)
                    images.append(Image.open(io.BytesIO(img_bytes)).convert("RGB"))
                    break
            else:
                images.append(_placeholder_panel(panel))

        except Exception as e:
            logger.warning(f"Responses API image gen failed: {e}")
            images.append(_placeholder_panel(panel))

    return images


def _placeholder_panel(panel: dict) -> Image.Image:
    """Create a placeholder panel image when generation fails."""
    from PIL import ImageDraw

    img = Image.new("RGB", (Config.COMIC_PANEL_WIDTH, Config.COMIC_PANEL_HEIGHT), "#1a1a2e")
    draw = ImageDraw.Draw(img)

    num = panel.get("panel_number", "?")
    scene = panel.get("scene_description", "")[:180]

    draw.text((40, 30), f"Panel {num}", fill="#e94560")
    y = 80
    for i in range(0, len(scene), 40):
        draw.text((40, y), scene[i:i+40], fill="#eaeaea")
        y += 20

    dialogue = panel.get("dialogue", "")[:120]
    if dialogue:
        y += 20
        draw.text((40, y), f'"{dialogue}"', fill="#0f3460")

    return img
