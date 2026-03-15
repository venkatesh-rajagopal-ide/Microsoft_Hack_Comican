"""ComiCan Agents Package

Modular agent modules for the ComiCan comic generation pipeline.
Each agent is self-contained with its own model, tools, and system prompt.
"""

from agents.clients import get_chat_client, get_responses_client
from agents.story_agent import generate_story
from agents.orchestrator import generate_comic, ComicResult
