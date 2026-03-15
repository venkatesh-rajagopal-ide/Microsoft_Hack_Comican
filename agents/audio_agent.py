"""Audio Agent — generates narration and dialogue audio using gpt-audio-1.5.

Produces audio files (MP3) for each panel's dialogue/narration using
Azure OpenAI's audio modality via the Chat Completions API.

MAF Concepts: Agent, Function Tools
Model: gpt-audio-1.5 (Azure OpenAI)
"""

import base64
import io
import logging
import os
import tempfile
from typing import Optional

from config import Config

logger = logging.getLogger(__name__)

# Voice mapping for different character types
VOICE_MAP = {
    "narrator": "alloy",
    "male_young": "echo",
    "male_adult": "onyx",
    "female_young": "nova",
    "female_adult": "shimmer",
    "elderly": "fable",
}


def _select_voice(panel: dict, characters: list = None) -> str:
    """Select an appropriate voice for a panel based on character info."""
    panel_chars = panel.get("characters", [])
    if not panel_chars:
        return VOICE_MAP["narrator"]

    # Use the first character's traits to pick a voice
    char_name = panel_chars[0]
    if characters:
        for profile in characters:
            if profile.get("name", "").lower() == char_name.lower():
                gender = profile.get("gender", "").lower()
                age = profile.get("age_range", "").lower()
                if age in ("child", "teen"):
                    return VOICE_MAP.get(f"{gender}_young", VOICE_MAP["narrator"])
                elif age == "elderly":
                    return VOICE_MAP["elderly"]
                else:
                    return VOICE_MAP.get(f"{gender}_adult", VOICE_MAP["narrator"])

    return VOICE_MAP["narrator"]


async def generate_audio(
    story: dict,
    characters: list = None,
) -> list:
    """
    Generate audio files for all panels in a story.

    Args:
        story: Story dict with panels[]
        characters: Character profiles for voice selection (optional)

    Returns:
        List of file paths to audio files (one per panel)
    """
    characters = characters or []
    panels = story.get("panels", [])
    audio_files = []
    temp_dir = tempfile.mkdtemp(prefix="comican_audio_")

    for panel in panels:
        num = panel.get("panel_number", len(audio_files) + 1)
        dialogue = panel.get("dialogue", "")

        if not dialogue:
            audio_files.append(None)
            continue

        try:
            voice = _select_voice(panel, characters)
            audio_path = os.path.join(temp_dir, f"panel_{num}.mp3")

            await _generate_panel_audio(dialogue, voice, audio_path)
            audio_files.append(audio_path)
            logger.info(f"Panel {num} audio generated ({voice})")

        except Exception as e:
            logger.warning(f"Panel {num} audio failed: {e}")
            audio_files.append(None)

    return audio_files


async def generate_intro_conclusion_audio(story: dict) -> dict:
    """
    Generate intro and conclusion audio tracks for the story.

    Returns:
        dict with 'intro' and 'conclusion' file paths (or None if failed)
    """
    temp_dir = tempfile.mkdtemp(prefix="comican_intro_")
    result = {"intro": None, "conclusion": None}

    title = story.get("title", "A Comic Story")
    panels = story.get("panels", [])

    # Intro: narrate the story title and opening setup
    first_scene = panels[0].get("scene_description", "") if panels else ""
    intro_text = f"Welcome to {title}. {first_scene}"

    try:
        intro_path = os.path.join(temp_dir, "intro.mp3")
        await _generate_panel_audio(intro_text, "alloy", intro_path)
        result["intro"] = intro_path
        logger.info("Intro audio generated")
    except Exception as e:
        logger.warning(f"Intro audio failed: {e}")

    # Conclusion: wrap up the story
    last_scene = panels[-1].get("scene_description", "") if panels else ""
    conclusion_text = f"And so concludes {title}. {last_scene}. The end."

    try:
        conclusion_path = os.path.join(temp_dir, "conclusion.mp3")
        await _generate_panel_audio(conclusion_text, "alloy", conclusion_path)
        result["conclusion"] = conclusion_path
        logger.info("Conclusion audio generated")
    except Exception as e:
        logger.warning(f"Conclusion audio failed: {e}")

    return result


async def _generate_panel_audio(
    text: str,
    voice: str,
    output_path: str,
) -> None:
    """Generate audio for a single panel using gpt-audio-1.5."""
    import openai

    client = openai.AzureOpenAI(
        api_key=Config.AZURE_OPENAI_API_KEY,
        api_version=Config.AZURE_OPENAI_API_VERSION,
        azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
    )

    # Use the audio model for TTS via chat completions with audio modality
    response = client.chat.completions.create(
        model=Config.AZURE_AUDIO_DEPLOYMENT,
        modalities=["text", "audio"],
        audio={"voice": voice, "format": "mp3"},
        messages=[
            {
                "role": "system",
                "content": "You are a voice actor performing character dialogue for a comic book. Speak the dialogue naturally with appropriate emotion, as if you ARE the character. Do not narrate or describe the scene — only voice the dialogue.",
            },
            {
                "role": "user",
                "content": f"Speak this character dialogue:\n\n{text}",
            },
        ],
        max_tokens=1000,
    )

    # Extract audio data from response
    if hasattr(response.choices[0].message, "audio") and response.choices[0].message.audio:
        audio_data = response.choices[0].message.audio.data
        audio_bytes = base64.b64decode(audio_data)

        with open(output_path, "wb") as f:
            f.write(audio_bytes)
    else:
        raise ValueError("No audio data in response")
