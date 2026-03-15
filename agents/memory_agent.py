"""Memory Agent — stores and retrieves story context via Azure AI Search.

Provides RAG capabilities: embeds stories with text-embedding-3-large
and stores them in Azure AI Search for retrieval in future sessions.

MAF Concepts: Agent, Function Tools
Model: text-embedding-3-large (embeddings), Azure AI Search (vector store)
"""

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from config import Config

logger = logging.getLogger(__name__)


async def retrieve_context(query: str) -> str:
    """
    Retrieve relevant past story context for a new prompt.

    Uses vector similarity search in Azure AI Search to find
    stories similar to the current prompt.

    Args:
        query: User's new story prompt

    Returns:
        Concatenated context string from matching stories, or empty string
    """
    try:
        from azure.search.documents import SearchClient
        from azure.core.credentials import AzureKeyCredential
        import openai

        if not Config.AZURE_SEARCH_ENDPOINT or not Config.AZURE_SEARCH_KEY:
            logger.info("Azure AI Search not configured — skipping context retrieval")
            return ""

        # Generate embedding for the query
        oai_client = openai.AzureOpenAI(
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_OPENAI_API_VERSION,
            azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
        )
        embedding_resp = oai_client.embeddings.create(
            model=Config.AZURE_EMBEDDING_DEPLOYMENT,
            input=query,
        )
        query_vector = embedding_resp.data[0].embedding

        # Search Azure AI Search
        search_client = SearchClient(
            endpoint=Config.AZURE_SEARCH_ENDPOINT,
            index_name=Config.AZURE_SEARCH_INDEX,
            credential=AzureKeyCredential(Config.AZURE_SEARCH_KEY),
        )

        from azure.search.documents.models import VectorizedQuery
        vector_query = VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=3,
            fields="content_vector",
        )

        results = search_client.search(
            search_text=None,
            vector_queries=[vector_query],
            top=3,
        )

        # Concatenate matching story contexts
        contexts = []
        for result in results:
            content = result.get("content", "")
            title = result.get("title", "")
            if content:
                contexts.append(f"[{title}] {content[:500]}")

        context = "\n\n".join(contexts)
        logger.info(f"Retrieved {len(contexts)} context entries ({len(context)} chars)")
        return context

    except Exception as e:
        logger.warning(f"Context retrieval failed: {e}")
        return ""


async def store_story(story: dict) -> None:
    """
    Store a generated story in Azure AI Search for future retrieval.

    Embeds the story text and indexes it with metadata.

    Args:
        story: Story dict with title, panels, etc.
    """
    try:
        from azure.search.documents import SearchClient
        from azure.core.credentials import AzureKeyCredential
        import openai
        import hashlib

        if not Config.ENABLE_MEMORY:
            logger.info("Memory disabled (ENABLE_MEMORY=false) — skipping storage")
            return

        if not Config.AZURE_SEARCH_ENDPOINT or not Config.AZURE_SEARCH_KEY:
            logger.info("Azure AI Search not configured — skipping storage")
            return

        # Build story text for embedding
        title = story.get("title", "Untitled")
        story_text = f"Title: {title}\n\n"
        for panel in story.get("panels", []):
            story_text += f"Panel {panel.get('panel_number', '?')}: "
            story_text += f"{panel.get('scene_description', '')} "
            story_text += f"{panel.get('dialogue', '')}\n"

        # Generate embedding
        oai_client = openai.AzureOpenAI(
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_OPENAI_API_VERSION,
            azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
        )
        embedding_resp = oai_client.embeddings.create(
            model=Config.AZURE_EMBEDDING_DEPLOYMENT,
            input=story_text[:8000],  # Truncate to embedding model limit
        )
        story_vector = embedding_resp.data[0].embedding

        # Build document
        doc_id = hashlib.sha256(f"{title}-{datetime.now(timezone.utc).isoformat()}".encode()).hexdigest()[:32]
        document = {
            "id": doc_id,
            "title": title,
            "content": story_text,
            "content_vector": story_vector,
            "style": story.get("style", "manga"),
            "panel_count": len(story.get("panels", [])),
            "characters": json.dumps([
                c for p in story.get("panels", [])
                for c in p.get("characters", [])
            ]),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        # Upload to Azure AI Search
        search_client = SearchClient(
            endpoint=Config.AZURE_SEARCH_ENDPOINT,
            index_name=Config.AZURE_SEARCH_INDEX,
            credential=AzureKeyCredential(Config.AZURE_SEARCH_KEY),
        )
        search_client.upload_documents([document])
        logger.info(f"Story '{title}' stored in Azure AI Search (id: {doc_id})")

    except Exception as e:
        logger.warning(f"Story storage failed: {e}")
