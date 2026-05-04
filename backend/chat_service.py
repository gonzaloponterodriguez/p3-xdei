"""
Chat service for integrating with LM Studio running locally on OpenAI-compatible endpoint.
Handles LLM requests, context enrichment, and error handling.
"""

import os
import requests
import time
from typing import Optional, Dict, List, Any

# Configuration
LM_STUDIO_URL = os.getenv("LM_STUDIO_URL", "http://localhost:1234")
LM_STUDIO_CHAT_ENDPOINT = f"{LM_STUDIO_URL}/v1/chat/completions"
LM_STUDIO_TIMEOUT = 30  # seconds
LM_STUDIO_MODEL = "local-model"  # Generic model name for local endpoint

# System prompt for AI assistant
SYSTEM_PROMPT = """You are a helpful AI assistant for SmartTourism, a digital twin platform for tourists and students.
You provide information about events, points of interest (POIs), and recommendations based on user interests.
Be concise, helpful, and friendly. Respond in the same language as the user (Spanish/English).
If you don't know something, say so honestly."""


def call_lm_studio(
    messages: List[Dict[str, str]],
    temperature: float = 0.7,
    max_tokens: int = 500,
    timeout: int = LM_STUDIO_TIMEOUT
) -> Dict[str, Any]:
    """
    Call LM Studio local LLM via OpenAI-compatible endpoint.

    Args:
        messages: List of message dicts with 'role' ('system', 'user', 'assistant') and 'content'
        temperature: Creativity (0.0-1.0). Default 0.7
        max_tokens: Max response length. Default 500
        timeout: Request timeout in seconds. Default 30

    Returns:
        Dict with keys:
            - 'response': str, the assistant's message
            - 'thinking_time': float, seconds taken to get response

    Raises:
        ValueError: If LM Studio is unreachable or returns invalid response
        TimeoutError: If request exceeds timeout
    """

    # Ensure system message is first
    if not messages or messages[0].get("role") != "system":
        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages

    payload = {
        "model": LM_STUDIO_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False
    }

    start_time = time.time()

    try:
        response = requests.post(
            LM_STUDIO_CHAT_ENDPOINT,
            json=payload,
            timeout=timeout
        )
        response.raise_for_status()

        data = response.json()

        # Validate response structure
        if "choices" not in data or len(data["choices"]) == 0:
            raise ValueError("LM Studio returned empty choices")

        message_content = data["choices"][0].get(
            "message", {}).get("content", "")
        if not message_content.strip():
            raise ValueError("LM Studio returned empty message")

        thinking_time = time.time() - start_time

        return {
            "response": message_content,
            "thinking_time": thinking_time
        }

    except requests.exceptions.Timeout:
        raise TimeoutError(
            f"LM Studio request timed out after {timeout}s") from None
    except requests.exceptions.ConnectionError:
        raise ValueError(
            f"Could not connect to LM Studio at {LM_STUDIO_CHAT_ENDPOINT}. Is it running?") from None
    except requests.exceptions.RequestException as e:
        raise ValueError(f"LM Studio request failed: {str(e)}") from e
    except (KeyError, ValueError) as e:
        raise ValueError(f"Invalid response from LM Studio: {str(e)}") from e
    except Exception as e:
        raise ValueError(
            f"Unexpected error calling LM Studio: {
                str(e)}") from e


def build_user_context_prompt(user_data: Optional[Dict[str, Any]]) -> str:
    """
    Build a context string from user data to enrich prompts.

    Args:
        user_data: Dict with optional keys: name, homeCity, hostCity, degree, interests, etc.

    Returns:
        String to append to system prompt for context
    """
    if not user_data:
        return ""

    context_parts = []

    if user_data.get("name"):
        context_parts.append(f"User name: {user_data['name']}")

    if user_data.get("homeCity"):
        context_parts.append(f"User home city: {user_data['homeCity']}")

    if user_data.get("hostCity"):
        context_parts.append(f"Currently visiting: {user_data['hostCity']}")

    if user_data.get("degree"):
        context_parts.append(f"Studying: {user_data['degree']}")

    if user_data.get("interests"):
        interests = user_data["interests"]
        if isinstance(interests, list):
            interests = ", ".join(interests)
        context_parts.append(f"Interests: {interests}")

    if context_parts:
        return "\n".join(context_parts)

    return ""


def enrich_message_with_context(
    user_message: str,
    context_type: Optional[str] = None,
    context_data: Optional[Dict[str, Any]] = None
) -> str:
    """
    Optionally enrich user message with context (e.g., POI names, event info, etc).

    Args:
        user_message: Original user query
        context_type: Type of context ('user_profile', 'pois', 'events', 'recommendations', 'matches')
        context_data: Dict with context information

    Returns:
        Enriched message string to send to LLM
    """
    if not context_type or not context_data:
        return user_message

    prefix = ""

    if context_type == "user_profile":
        prefix = "User context: " + build_user_context_prompt(context_data)
    elif context_type == "pois":
        pois = context_data.get("pois", [])
        if isinstance(pois, list):
            poi_names = ", ".join([p.get("name", "Unknown") for p in pois])
            prefix = f"Available POIs: {poi_names}"
    elif context_type == "events":
        events = context_data.get("events", [])
        if isinstance(events, list):
            event_names = ", ".join([e.get("name", "Unknown") for e in events])
            prefix = f"Available events: {event_names}"
    elif context_type == "recommendations":
        prefix = f"Based on your preferences, here's what we recommend: {
            context_data.get(
                'summary', '')}"
    elif context_type == "matches":
        matches = context_data.get("matches", [])
        if isinstance(matches, list):
            match_names = ", ".join([m.get("name", "Unknown")
                                    for m in matches[:5]])
            prefix = f"Similar users: {match_names}"

    if prefix:
        return f"{prefix}\n\nUser query: {user_message}"

    return user_message
