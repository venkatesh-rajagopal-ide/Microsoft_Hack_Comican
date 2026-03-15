"""Azure OpenAI Client Factory

Creates Agent Framework client instances for ComiCan agents.
Supports both API key and DefaultAzureCredential authentication.
"""

import os
import logging
from config import Config

logger = logging.getLogger(__name__)


def get_chat_client():
    """
    Create an AzureOpenAIChatClient for Chat Completions API.

    Used by: AudioAgent, MemoryAgent, or any agent that doesn't
    need Responses API features (statefulness, built-in tools).

    Returns:
        AzureOpenAIChatClient instance
    """
    from agent_framework.azure import AzureOpenAIChatClient

    if Config.AZURE_AUTH_MODE == "identity":
        from azure.identity import DefaultAzureCredential
        return AzureOpenAIChatClient(
            credential=DefaultAzureCredential(),
        )
    else:
        return AzureOpenAIChatClient(
            api_key=Config.AZURE_OPENAI_API_KEY,
            endpoint=Config.AZURE_OPENAI_ENDPOINT,
            api_version=Config.AZURE_OPENAI_API_VERSION,
        )


def get_responses_client(deployment_name: str = None):
    """
    Create an AzureOpenAIResponsesClient for Responses API.

    Used by: StoryAgent, ImageAgent — agents that benefit from
    server-side state, response chaining, or built-in tools
    (image_generation, web_search, etc.).

    Args:
        deployment_name: Azure deployment name. Defaults to AZURE_CHAT_DEPLOYMENT.

    Returns:
        AzureOpenAIResponsesClient instance
    """
    from agent_framework.azure import AzureOpenAIResponsesClient

    deployment = deployment_name or Config.AZURE_CHAT_DEPLOYMENT

    if Config.AZURE_AUTH_MODE == "identity":
        from azure.identity import DefaultAzureCredential
        return AzureOpenAIResponsesClient(
            project_endpoint=Config.AZURE_OPENAI_ENDPOINT,
            deployment_name=deployment,
            credential=DefaultAzureCredential(),
        )
    else:
        # API key auth: use 'endpoint', NOT 'project_endpoint'
        # (project_endpoint requires Azure credential)
        return AzureOpenAIResponsesClient(
            endpoint=Config.AZURE_OPENAI_ENDPOINT,
            deployment_name=deployment,
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_OPENAI_API_VERSION,
        )
