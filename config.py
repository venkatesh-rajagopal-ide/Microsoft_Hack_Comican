"""ComiCan Configuration

Centralizes all Azure OpenAI and feature flag settings.
All external credentials loaded from environment variables.
"""

import os
from dotenv import load_dotenv

load_dotenv(override=True)


class Config:
    """Application configuration — Azure OpenAI + feature flags."""

    # ── Azure OpenAI ──────────────────────────────────────────────
    AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "")
    AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2025-03-01-preview")

    # Model deployments
    AZURE_CHAT_DEPLOYMENT = os.getenv("AZURE_CHAT_DEPLOYMENT", "gpt-5.4")
    AZURE_IMAGE_DEPLOYMENT = os.getenv("AZURE_IMAGE_DEPLOYMENT", "gpt-image-1.5")
    AZURE_AUDIO_DEPLOYMENT = os.getenv("AZURE_AUDIO_DEPLOYMENT", "gpt-audio-1.5")
    AZURE_EMBEDDING_DEPLOYMENT = os.getenv("AZURE_EMBEDDING_DEPLOYMENT", "text-embedding-3-large")

    # ── Azure AI Search ───────────────────────────────────────────
    AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT", "")
    AZURE_SEARCH_KEY = os.getenv("AZURE_SEARCH_KEY", "")
    AZURE_SEARCH_INDEX = os.getenv("AZURE_SEARCH_INDEX", "comican-stories")

    # ── Feature Flags (incremental, default off) ──────────────────
    ENABLE_IMAGE_GEN = os.getenv("ENABLE_IMAGE_GEN", "false").lower() == "true"
    ENABLE_CHARACTER_CONSISTENCY = os.getenv("ENABLE_CHARACTER_CONSISTENCY", "false").lower() == "true"
    ENABLE_MEMORY = os.getenv("ENABLE_MEMORY", "false").lower() == "true"
    ENABLE_AUDIO = os.getenv("ENABLE_AUDIO", "false").lower() == "true"

    # ── Comic Defaults ────────────────────────────────────────────
    COMIC_PANEL_WIDTH = 1024
    COMIC_PANEL_HEIGHT = 1024
    COMIC_NUM_PANELS = 6
    DEFAULT_STYLE = "anime"

    # ── Auth Mode ─────────────────────────────────────────────────
    # "key" = API key auth, "identity" = DefaultAzureCredential
    AZURE_AUTH_MODE = os.getenv("AZURE_AUTH_MODE", "key")
