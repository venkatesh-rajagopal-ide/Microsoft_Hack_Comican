"""Story Agent — generates 6-panel comic stories using gpt-5.4.

This is the core agent of ComiCan. It takes a user prompt and produces
a structured JSON story with title, panels (scene descriptions, dialogue,
characters), and optional context from the memory agent.

MAF Concepts: Agent, Function Tools, Run Options
Model: gpt-5.4 (Azure OpenAI)
"""

import json
import logging
from typing import Optional

from config import Config

logger = logging.getLogger(__name__)

# ── System Prompt ─────────────────────────────────────────────────

STORY_SYSTEM_PROMPT = """You are ComiCan StoryAgent — an expert comic story writer.

Given a user prompt, generate a {num_panels}-panel manga comic story.

OUTPUT FORMAT (strict JSON):
{{
  "title": "Story Title",
  "style": "manga",
  "panels": [
    {{
      "panel_number": 1,
      "scene_description": "Detailed visual scene for image generation. Include setting, lighting, mood, camera angle.",
      "dialogue": "Character dialogue or narration for this panel.",
      "characters": ["Character Name 1", "Character Name 2"],
      "emotion": "excited | tense | calm | dramatic | humorous | sad"
    }}
  ]
}}

RULES:
- Always generate exactly {num_panels} panels
- scene_description must be vivid and specific enough for an image generator
- dialogue should be concise comic-style (1-3 sentences max per panel)
- Include a clear story arc: setup → rising action → climax → resolution
- Each panel must list characters present in the scene
- Use the provided context (if any) to maintain story continuity
"""


def _build_story_prompt(user_prompt: str, style: str, context: str = "") -> str:
    """Build the full prompt for the story agent."""
    parts = []
    if context:
        parts.append(f"PREVIOUS STORY CONTEXT:\n{context}\n")
    parts.append(f"STYLE: {style}")
    parts.append(f"USER PROMPT: {user_prompt}")
    return "\n".join(parts)


async def create_story_agent():
    """
    Create and return a StoryAgent backed by gpt-5.4.

    Returns:
        Agent instance ready for .run()
    """
    from agents.clients import get_responses_client

    client = get_responses_client(Config.AZURE_CHAT_DEPLOYMENT)

    agent = client.as_agent(
        name="StoryAgent",
        description="Generates structured comic stories from user prompts",
        instructions=STORY_SYSTEM_PROMPT.format(
            num_panels=Config.COMIC_NUM_PANELS
        ),
        default_options={
            "temperature": 0.8,
            "max_tokens": 3000,
        },
    )

    return agent


async def generate_story(
    prompt: str,
    style: str = None,
    context: str = "",
) -> dict:
    """
    Generate a comic story from a user prompt.

    Args:
        prompt: User's story idea
        style: Visual style (manga, shonen, etc.)
        context: Optional prior story context from memory agent

    Returns:
        dict with keys: title, style, panels[]
    """
    style = style or Config.DEFAULT_STYLE

    try:
        agent = await create_story_agent()
        full_prompt = _build_story_prompt(prompt, style, context)

        result = await agent.run(full_prompt)

        # Parse JSON from response
        story = _parse_story_response(result.text)
        logger.info(f"Story generated: '{story.get('title', 'Untitled')}' with {len(story.get('panels', []))} panels")
        return story

    except Exception as e:
        logger.warning(f"StoryAgent failed: {e}")
        return _fallback_story(prompt, style)


def _parse_story_response(text: str) -> dict:
    """Extract JSON from agent response, handling markdown code blocks."""
    # Strip markdown code fences if present
    cleaned = text.strip()
    if cleaned.startswith("```"):
        # Remove opening ```json or ``` and closing ```
        lines = cleaned.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        cleaned = "\n".join(lines)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Try to find JSON object in the text
        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(cleaned[start:end])
        raise ValueError(f"Could not parse story JSON from response: {text[:200]}...")


def _fallback_story(prompt: str, style: str) -> dict:
    """Generate a minimal fallback story when the agent fails. Never crashes."""
    return {
        "title": f"Comic: {prompt[:50]}",
        "style": style,
        "panels": [
            {
                "panel_number": i + 1,
                "scene_description": f"Panel {i + 1}: {prompt}",
                "dialogue": f"Scene {i + 1} of the story.",
                "characters": ["Hero"],
                "emotion": "calm",
            }
            for i in range(Config.COMIC_NUM_PANELS)
        ],
    }
