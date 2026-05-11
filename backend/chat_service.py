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

# System prompt template for AI assistant (with context placeholders)
SYSTEM_PROMPT = """You are an AI assistant for SmartTourism, a digital twin platform for tourists and students.
You help users discover events, points of interest, and connect with like-minded travelers.

**IMPORTANT**: Respond ONLY based on the real data provided below. Do not invent information.
If the data is insufficient, say so honestly.
Respond in the same language as the user (Spanish/English).

{context}
"""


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


def format_context(context: Optional[Dict[str, Any]]) -> str:
    """
    Format application context data into a readable string for injection into system prompt.
    Limits token usage by truncating each section:
    - user_profile: always include if provided
    - events: max 5 (fields: name, date, location)
    - pois: max 5 (fields: name, category, description)
    - matches: max 3 (fields: name, interests)
    """
    if not context:
        return ""

    sections = []

    # User Profile
    user_profile = context.get("user_profile")
    if user_profile:
        profile_lines = []
        if isinstance(user_profile, dict):
            if user_profile.get("name"):
                profile_lines.append(f"Name: {user_profile['name']}")
            if user_profile.get("homeCity"):
                profile_lines.append(f"From: {user_profile['homeCity']}")
            if user_profile.get("hostCity"):
                profile_lines.append(f"Visiting: {user_profile['hostCity']}")
            if user_profile.get("interests"):
                interests = user_profile["interests"]
                if isinstance(interests, list):
                    interests = ", ".join(interests)
                profile_lines.append(f"Interests: {interests}")
        if profile_lines:
            sections.append("=== USER PROFILE ===")
            sections.extend(profile_lines)

    # Events
    events = context.get("events", [])
    if events and isinstance(events, list):
        events = events[:5]
        event_lines = ["=== ACTIVE EVENTS (Real Data) ==="]
        for event in events:
            if isinstance(event, dict):
                name = event.get("name", "Unknown")
                event_lines.append(f"- {name}")
        if len(event_lines) > 1:
            sections.extend(event_lines)

    # POIs
    pois = context.get("pois", [])
    if pois and isinstance(pois, list):
        pois = pois[:5]
        poi_lines = ["=== POINTS OF INTEREST (Real Data) ==="]
        for poi in pois:
            if isinstance(poi, dict):
                name = poi.get("name", "Unknown")
                category = poi.get("category", "")
                cat_str = f" ({category})" if category else ""
                poi_lines.append(f"- {name}{cat_str}")
        if len(poi_lines) > 1:
            sections.extend(poi_lines)

    # Matches (similar users)
    matches = context.get("matches", [])
    if matches and isinstance(matches, list):
        matches = matches[:3]
        match_lines = ["=== SIMILAR TRAVELERS (Real Data) ==="]
        for match in matches:
            if isinstance(match, dict):
                name = match.get("name", "Unknown")
                affinity = match.get("affinity", match.get("match_score", 0))
                if isinstance(affinity, float):
                    affinity = int(affinity * 100)
                affinity_str = f" ({affinity}% compatible)" if affinity else ""
                match_lines.append(f"- {name}{affinity_str}")
        if len(match_lines) > 1:
            sections.extend(match_lines)

    return "\n".join(sections) if sections else ""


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
    timeout: int = LM_STUDIO_TIMEOUT,
    context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Call LM Studio local LLM via /api/v1/chat endpoint.

    Args:
        messages: List of message dicts with 'role' ('system', 'user', 'assistant') and 'content'
        temperature: Creativity (0.0-1.0). Default 0.7
        max_tokens: Max response length. Default 1024
        timeout: Request timeout in seconds. Default 120
        context: Optional dict with real app data {user_profile, pois, events, matches}

    Returns:
        Dict with keys:
            - 'response': str, the assistant's message
            - 'thinking_time': float, seconds taken to get response

    Raises:
        ValueError: If LM Studio is unreachable or returns invalid response
        TimeoutError: If request exceeds timeout
    """

    # Format context into system prompt
    formatted_context = format_context(context)
    if formatted_context:
        system_prompt = SYSTEM_PROMPT.format(context=formatted_context)
    else:
        system_prompt = SYSTEM_PROMPT.format(context="No specific data available for this query.")

    # Log context injection
    poi_count = len(context.get("pois", [])) if context else 0
    event_count = len(context.get("events", [])) if context else 0
    match_count = len(context.get("matches", [])) if context else 0
    _log_info(f"[AI Chat] Context injected — POIs: {poi_count}, Events: {event_count}, Matches: {match_count}")

    # Extract user input from messages
    user_input = ""
    
    if messages:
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
