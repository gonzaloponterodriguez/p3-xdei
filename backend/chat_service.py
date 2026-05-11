"""
Chat service for integrating with LM Studio running locally on OpenAI-compatible endpoint.
Handles LLM requests, context enrichment, and error handling.
"""

import requests
import time
import sys
import os
from typing import Optional, Dict, List, Any

from backend.utils.network import get_lm_studio_url

# Resolve host URL once at startup (WSL2-aware)
LM_STUDIO_URL = get_lm_studio_url()
LM_STUDIO_CHAT_ENDPOINT = f"{LM_STUDIO_URL}/api/v1/chat"
LM_STUDIO_MODELS_ENDPOINT = f"{LM_STUDIO_URL}/v1/models"
LM_STUDIO_TIMEOUT = int(os.getenv("LM_STUDIO_TIMEOUT", "120"))  # seconds

_cached_model_name: Optional[str] = None

# System prompt for AI assistant
SYSTEM_PROMPT = """You are a helpful AI assistant for SmartTourism, a digital twin platform for tourists and students.
You provide information about events, points of interest (POIs), and recommendations based on user interests.
Be concise, helpful, and friendly. Respond in the same language as the user (Spanish/English).
If you don't know something, say so honestly."""


def _log_error(message: str, exception: Optional[Exception] = None):
    """Log error messages to stderr for visibility in server logs."""
    error_msg = f"[LM Studio proxy] {message}"
    if exception:
        error_msg += f": {type(exception).__name__}: {str(exception)}"
        if exception.__cause__:
            error_msg += f" (caused by: {type(exception.__cause__).__name__}: {str(exception.__cause__)})"
    print(error_msg, file=sys.stderr)


def _log_info(message: str):
    """Log info messages to stdout for visibility in server logs."""
    print(f"[LM Studio proxy] {message}")


def get_lm_studio_model(timeout: int = 5) -> str:
    """Fetch the first available model from LM Studio's /v1/models endpoint, with caching."""
    global _cached_model_name
    if _cached_model_name:
        return _cached_model_name

    try:
        resp = requests.get(LM_STUDIO_MODELS_ENDPOINT, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()

        if isinstance(data, dict):
            models = data.get("data") or data.get("models") or []
        elif isinstance(data, list):
            models = data
        else:
            models = []

        if models:
            first_model = models[0]
            model_name = first_model.get("id") or first_model.get("key")
            if model_name:
                _cached_model_name = model_name
                _log_info(f"Auto-detected LM Studio model: {_cached_model_name}")
                return _cached_model_name

        raise ValueError(
            "No models are loaded in LM Studio. Load a model first and try again."
        )
    except Exception as e:
        _log_error(f"Could not auto-detect model from {LM_STUDIO_MODELS_ENDPOINT}", e)
        if isinstance(e, ValueError) and "No models are loaded" in str(e):
            raise
        raise ValueError(
            f"Could not discover a model from LM Studio at {LM_STUDIO_MODELS_ENDPOINT}. "
            "Make sure LM Studio is running and has at least one model loaded."
        ) from e


def extract_lm_studio_message(response_json: dict) -> str:
    """
    Extracts the assistant message from LM Studio /api/v1/chat response.
    The response contains an 'output' array with typed blocks.
    We want the block with type == 'message', ignoring 'reasoning' blocks.
    """
    output_blocks = response_json.get("output", [])
    for block in output_blocks:
        if block.get("type") == "message":
            return block.get("content", "").strip()
    # Fallback: return last block's content if no 'message' type found
    if output_blocks:
        return output_blocks[-1].get("content", "").strip()
    raise ValueError(f"Unexpected LM Studio response format: {response_json}")


def call_lm_studio(
    messages: List[Dict[str, str]],
    temperature: float = 0.7,
    max_tokens: int = 1024,
    timeout: int = LM_STUDIO_TIMEOUT
) -> Dict[str, Any]:
    """
    Call LM Studio local LLM via /api/v1/chat endpoint.

    Args:
        messages: List of message dicts with 'role' ('system', 'user', 'assistant') and 'content'
        temperature: Creativity (0.0-1.0). Default 0.7
        max_tokens: Max response length. Default 1024
        timeout: Request timeout in seconds. Default 30

    Returns:
        Dict with keys:
            - 'response': str, the assistant's message
            - 'thinking_time': float, seconds taken to get response

    Raises:
        ValueError: If LM Studio is unreachable or returns invalid response
        TimeoutError: If request exceeds timeout
    """

    # Extract system message if present, otherwise use default
    system_prompt = SYSTEM_PROMPT
    user_input = ""
    
    if messages:
        if messages[0].get("role") == "system":
            system_prompt = messages[0].get("content", SYSTEM_PROMPT)
            # Use the last user message as input
            user_messages = [m for m in messages[1:] if m.get("role") == "user"]
            if user_messages:
                user_input = user_messages[-1].get("content", "")
        else:
            # Use the last user message as input
            user_messages = [m for m in messages if m.get("role") == "user"]
            if user_messages:
                user_input = user_messages[-1].get("content", "")

    payload = {
        "model": get_lm_studio_model(),
        "system_prompt": system_prompt,
        "input": user_input
    }

    start_time = time.time()

    _log_info(f"Calling LM Studio at {LM_STUDIO_CHAT_ENDPOINT} with model={payload['model']}")

    try:
        response = requests.post(
            LM_STUDIO_CHAT_ENDPOINT,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=timeout
        )

        _log_info(f"LM Studio responded with status {response.status_code}")

        if response.status_code >= 400:
            error_body = response.text[:500] if response.text else "No response body"
            _log_error(f"LM Studio HTTP error {response.status_code}: {error_body}")
            response.raise_for_status()

        data = response.json()
        _log_info(f"LM Studio raw response: {str(data)[:300]}...")

        try:
            message_content = extract_lm_studio_message(data)
        except ValueError:
            _log_error(f"Unexpected LM Studio response format. Full response: {data}")
            raise ValueError(f"Unexpected LM Studio response format: {data}")

        if not message_content:
            _log_error(f"LM Studio returned empty message content. Full response: {data}")
            raise ValueError("LM Studio returned empty message content")

        thinking_time = time.time() - start_time
        _log_info(f"Successfully got response from LM Studio in {thinking_time:.2f}s: {message_content[:100]}...")

        return {
            "response": message_content,
            "thinking_time": thinking_time
        }

    except requests.exceptions.Timeout as e:
        _log_error(f"Request timed out after {timeout}s", e)
        raise TimeoutError(f"LM Studio request timed out after {timeout}s") from None

    except requests.exceptions.ConnectionError as e:
        _log_error(f"Connection refused to {LM_STUDIO_CHAT_ENDPOINT}", e)
        raise ValueError(
            f"Could not connect to LM Studio at {LM_STUDIO_CHAT_ENDPOINT}. Is it running on port 1234?"
        ) from None

    except requests.exceptions.HTTPError as e:
        _log_error(f"HTTP error from LM Studio: {str(e)}", e)
        raise ValueError(f"LM Studio HTTP error: {str(e)}") from e

    except requests.exceptions.RequestException as e:
        _log_error(f"Request exception to LM Studio", e)
        raise ValueError(f"LM Studio request failed: {str(e)}") from e

    except (KeyError, ValueError) as e:
        _log_error(f"Invalid response structure from LM Studio", e)
        raise ValueError(f"Invalid response from LM Studio: {str(e)}") from e

    except Exception as e:
        _log_error(f"Unexpected error calling LM Studio", e)
        raise ValueError(f"Unexpected error calling LM Studio: {str(e)}") from e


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
