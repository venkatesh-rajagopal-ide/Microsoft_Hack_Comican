"""Character Agent — extracts character profiles from stories using gpt-5.4.

Analyzes story JSON and produces structured character profiles with
visual descriptions for consistent image generation across panels.

MAF Concepts: Agent, Multimodal Messages, Vision
Model: gpt-5.4 (Azure OpenAI)
"""

import json
import logging
from typing import Optional

from config import Config

logger = logging.getLogger(__name__)

# ── System Prompt ─────────────────────────────────────────────────

CHARACTER_SYSTEM_PROMPT = """You are ComiCan CharacterAgent — an expert at analyzing stories and creating detailed character profiles for comic illustration.

Given a comic story (as JSON), extract ALL unique characters and create a visual profile for each.

OUTPUT FORMAT (strict JSON):
[
  {
    "name": "Character Name",
    "role": "protagonist | antagonist | supporting | background",
    "age_range": "child | teen | young_adult | adult | elderly",
    "gender": "male | female | non-binary | ambiguous",
    "appearance": {
      "hair": "color, style, length",
      "eyes": "color, shape",
      "skin_tone": "description",
      "build": "slim | athletic | muscular | stocky | average",
      "height": "short | average | tall",
      "distinguishing_features": "scars, tattoos, accessories, etc."
    },
    "outfit": "Detailed clothing description for consistent rendering",
    "expression_default": "serious | cheerful | mysterious | determined | etc.",
    "panels_appearing": [1, 2, 3]
  }
]

RULES:
- Be VERY specific about visual details — the image generator needs exact descriptions
- Include every character mentioned in dialogue or scenes
- Note which panels each character appears in
- Outfit descriptions must be detailed enough to draw consistently
"""


async def create_character_agent():
    """Create a CharacterAgent backed by gpt-5.4."""
    from agents.clients import get_responses_client

    client = get_responses_client(Config.AZURE_CHAT_DEPLOYMENT)

    return client.as_agent(
        name="CharacterAgent",
        description="Extracts detailed character profiles from comic stories",
        instructions=CHARACTER_SYSTEM_PROMPT,
        default_options={
            "temperature": 0.3,  # Low temp for consistent extraction
            "max_tokens": 2000,
        },
    )


async def extract_characters(story: dict) -> list:
    """
    Extract character profiles from a story.

    Args:
        story: Story dict with panels[]

    Returns:
        List of character profile dicts
    """
    try:
        agent = await create_character_agent()

        prompt = f"Extract all characters from this comic story:\n\n{json.dumps(story, indent=2)}"
        result = await agent.run(prompt)

        characters = _parse_characters_response(result.text)
        logger.info(f"Extracted {len(characters)} characters")
        return characters

    except Exception as e:
        logger.warning(f"CharacterAgent failed: {e}")
        return _fallback_characters(story)


def _parse_characters_response(text: str) -> list:
    """Extract JSON array from agent response."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        cleaned = "\n".join(lines)

    import re
    # Remove trailing commas right before closing brackets/braces
    cleaned = re.sub(r',\s*([\]}])', r'\1', cleaned)

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict) and "characters" in parsed:
            return parsed["characters"]
        return [parsed]
    except json.JSONDecodeError:
        start = cleaned.find("[")
        end = cleaned.rfind("]") + 1
        if start >= 0 and end > start:
            # Try once more with just the array portion
            array_str = cleaned[start:end]
            array_str = re.sub(r',\s*([\]}])', r'\1', array_str)
            try:
                return json.loads(array_str)
            except:
                pass
        raise ValueError(f"Could not parse characters from: {text[:200]}...")


def _fallback_characters(story: dict) -> list:
    """Extract basic character names from story panels as fallback."""
    all_chars = set()
    for panel in story.get("panels", []):
        for char in panel.get("characters", []):
            all_chars.add(char)

    return [
        {
            "name": name,
            "role": "unknown",
            "appearance": {"hair": "dark", "eyes": "dark", "build": "average"},
            "outfit": "Standard attire",
            "expression_default": "neutral",
            "panels_appearing": [
                p.get("panel_number", i + 1)
                for i, p in enumerate(story.get("panels", []))
                if name in p.get("characters", [])
            ],
        }
        for name in all_chars
    ] if all_chars else [{"name": "Hero", "role": "protagonist", "appearance": {}, "outfit": ""}]
