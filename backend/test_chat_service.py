"""
Unit tests for chat_service module.
"""

import pytest
import json
import backend.chat_service as chat_service_module
from unittest.mock import Mock, patch, MagicMock
from backend.chat_service import (
    call_lm_studio,
    get_lm_studio_model,
    extract_lm_studio_message,
    build_user_context_prompt,
    enrich_message_with_context
)


def _make_models_response(model_id: str = "test-model") -> Mock:
    """Helper that returns a mock GET /api/v1/models response."""
    mock_resp = Mock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "models": [{"key": model_id, "loaded_instances": [{"id": model_id}]}]
    }
    return mock_resp


def _make_chat_response(content: str = "Test response", include_reasoning: bool = False) -> Mock:
    """Helper that returns a mock POST /api/v1/chat response in the real LM Studio format."""
    output = []
    if include_reasoning:
        output.append({"type": "reasoning", "content": "Some internal reasoning step."})
    output.append({"type": "message", "content": content})
    mock_resp = Mock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"model_instance_id": "test-model", "output": output}
    return mock_resp


class TestCallLMStudio:
    """Tests for call_lm_studio function."""

    def setup_method(self):
        """Reset cached model name before each test."""
        chat_service_module._cached_model_name = None

    @patch('backend.chat_service._log_info')
    @patch('backend.chat_service._log_error')
    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_successful_response(self, mock_post, mock_get, mock_log_error, mock_log_info):
        """Test successful chat completion with real LM Studio output[] format."""
        mock_get.return_value = _make_models_response()
        mock_post.return_value = _make_chat_response("This is a test response from LM Studio.")

        messages = [{"role": "user", "content": "Hello"}]
        result = call_lm_studio(messages)

        assert result["response"] == "This is a test response from LM Studio."
        assert "thinking_time" in result
        assert result["thinking_time"] >= 0
        mock_post.assert_called_once()

    @patch('backend.chat_service._log_info')
    @patch('backend.chat_service._log_error')
    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_system_message_prepended(self, mock_post, mock_get, mock_log_error, mock_log_info):
        """Test that system_prompt and input are sent in the payload."""
        mock_get.return_value = _make_models_response()
        mock_post.return_value = _make_chat_response("Response")

        messages = [{"role": "user", "content": "Hi"}]
        call_lm_studio(messages)

        call_args = mock_post.call_args[1]["json"]
        assert "system_prompt" in call_args
        assert "input" in call_args
        assert call_args["input"] == "Hi"

    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_connection_error(self, mock_post, mock_get):
        """Test error when LM Studio model discovery fails due to connectivity."""
        import requests
        mock_get.return_value = _make_models_response()
        mock_post.side_effect = requests.exceptions.ConnectionError("Connection refused")

        with pytest.raises(ValueError, match="Could not connect"):
            call_lm_studio([{"role": "user", "content": "Hi"}])

    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_timeout_error(self, mock_post, mock_get):
        """Test timeout when LM Studio doesn't respond in time."""
        import requests
        mock_get.return_value = _make_models_response()
        mock_post.side_effect = requests.exceptions.Timeout("Request timed out")

        with pytest.raises(TimeoutError):
            call_lm_studio([{"role": "user", "content": "Hi"}], timeout=5)

    @patch('backend.chat_service._log_error')
    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_empty_message_content(self, mock_post, mock_get, mock_log_error):
        """Test error when message block has empty content."""
        mock_get.return_value = _make_models_response()
        mock_post.return_value = _make_chat_response("")

        with pytest.raises(ValueError, match="empty"):
            call_lm_studio([{"role": "user", "content": "Hi"}])

    @patch('backend.chat_service._log_error')
    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_empty_output_array_raises(self, mock_post, mock_get, mock_log_error):
        """Test error when output array is empty (no blocks at all)."""
        mock_get.return_value = _make_models_response()
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"model_instance_id": "test-model", "output": []}
        mock_post.return_value = mock_resp

        with pytest.raises(ValueError, match="Unexpected"):
            call_lm_studio([{"role": "user", "content": "Hi"}])

    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_invalid_json_response(self, mock_post, mock_get):
        """Test error when LM Studio returns invalid JSON."""
        mock_get.return_value = _make_models_response()
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.side_effect = json.JSONDecodeError("Invalid JSON", "", 0)
        mock_post.return_value = mock_resp

        with pytest.raises(ValueError):
            call_lm_studio([{"role": "user", "content": "Hi"}])

    @patch('backend.chat_service._log_info')
    @patch('backend.chat_service._log_error')
    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_custom_parameters_accepted(self, mock_post, mock_get, mock_log_error, mock_log_info):
        """Test that extra call parameters are forwarded correctly."""
        mock_get.return_value = _make_models_response()
        mock_post.return_value = _make_chat_response("Response")

        result = call_lm_studio([{"role": "user", "content": "Hi"}], temperature=0.5, max_tokens=100)

        assert result["response"] == "Response"
        call_args = mock_post.call_args[1]["json"]
        assert call_args["model"] is not None
        assert call_args["system_prompt"] is not None
        assert call_args["input"] == "Hi"

    @patch('backend.chat_service._log_info')
    @patch('backend.chat_service._log_error')
    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_reasoning_block_excluded(self, mock_post, mock_get, mock_log_error, mock_log_info):
        """Test that reasoning block is ignored and only message content is returned."""
        mock_get.return_value = _make_models_response()
        mock_post.return_value = _make_chat_response("Hello!", include_reasoning=True)

        result = call_lm_studio([{"role": "user", "content": "Hi"}])

        assert result["response"] == "Hello!"
        assert "reasoning" not in result["response"].lower()

    @patch('backend.chat_service._log_info')
    @patch('backend.chat_service._log_error')
    @patch('backend.chat_service.requests.get')
    @patch('backend.chat_service.requests.post')
    def test_fallback_to_last_block(self, mock_post, mock_get, mock_log_error, mock_log_info):
        """Test fallback to last block content when no 'message' type block exists."""
        mock_get.return_value = _make_models_response()
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "model_instance_id": "test-model",
            "output": [{"type": "reasoning", "content": "Fallback content"}]
        }
        mock_post.return_value = mock_resp

        result = call_lm_studio([{"role": "user", "content": "Hi"}])

        assert result["response"] == "Fallback content"


class TestGetLMStudioModel:
    """Tests for get_lm_studio_model function."""

    def setup_method(self):
        """Reset cached model name before each test."""
        chat_service_module._cached_model_name = None

    @patch('backend.chat_service.requests.get')
    def test_returns_first_model_id(self, mock_get):
        """Test that the first model ID from /v1/models is returned."""
        mock_get.return_value = _make_models_response("my-actual-model")
        result = get_lm_studio_model()
        assert result == "my-actual-model"
        mock_get.assert_called_once()

    @patch('backend.chat_service.requests.get')
    def test_raises_on_connection_error(self, mock_get):
        """Test that /v1/models failures surface a clear error."""
        import requests
        mock_get.side_effect = requests.exceptions.ConnectionError("refused")
        with pytest.raises(ValueError, match="Could not discover a model"):
            get_lm_studio_model()

    @patch('backend.chat_service.requests.get')
    def test_caches_model_name(self, mock_get):
        """Test that /v1/models is only called once across multiple invocations."""
        mock_get.return_value = _make_models_response("cached-model")
        get_lm_studio_model()
        get_lm_studio_model()
        get_lm_studio_model()
        assert mock_get.call_count == 1

    @patch('backend.chat_service.requests.get')
    def test_raises_on_empty_model_list(self, mock_get):
        """Test that an empty /v1/models response requires a loaded model."""
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"models": []}
        mock_get.return_value = mock_resp
        with pytest.raises(ValueError, match="No models are loaded"):
            get_lm_studio_model()


class TestBuildUserContextPrompt:
    """Tests for build_user_context_prompt function."""
    
    def test_empty_user_data(self):
        """Test with no user data."""
        result = build_user_context_prompt(None)
        assert result == ""
        
        result = build_user_context_prompt({})
        assert result == ""
    
    def test_user_name(self):
        """Test context with user name."""
        user_data = {"name": "Juan"}
        result = build_user_context_prompt(user_data)
        assert "Juan" in result
    
    def test_user_cities(self):
        """Test context with home and host cities."""
        user_data = {
            "homeCity": "Madrid",
            "hostCity": "Barcelona"
        }
        result = build_user_context_prompt(user_data)
        assert "Madrid" in result
        assert "Barcelona" in result
    
    def test_user_interests_list(self):
        """Test context with interests as list."""
        user_data = {
            "interests": ["history", "art", "food"]
        }
        result = build_user_context_prompt(user_data)
        assert "history" in result
        assert "art" in result
        assert "food" in result
    
    def test_user_interests_string(self):
        """Test context with interests as string."""
        user_data = {
            "interests": "hiking, museums"
        }
        result = build_user_context_prompt(user_data)
        assert "hiking" in result
    
    def test_full_user_data(self):
        """Test context with all fields."""
        user_data = {
            "name": "Maria",
            "homeCity": "Valencia",
            "hostCity": "Barcelona",
            "degree": "Computer Science",
            "interests": ["tech", "startups"]
        }
        result = build_user_context_prompt(user_data)
        assert "Maria" in result
        assert "Valencia" in result
        assert "Barcelona" in result
        assert "Computer Science" in result
        assert "tech" in result


class TestEnrichMessageWithContext:
    """Tests for enrich_message_with_context function."""
    
    def test_no_context_returns_original_message(self):
        """Test that message is unchanged without context."""
        msg = "What are the best POIs?"
        result = enrich_message_with_context(msg)
        assert result == msg
        
        result = enrich_message_with_context(msg, context_type=None)
        assert result == msg
    
    def test_user_profile_context(self):
        """Test enrichment with user profile context."""
        msg = "What should I do?"
        context = {"name": "Carlos", "interests": ["museums"]}
        result = enrich_message_with_context(msg, "user_profile", context)
        
        assert "Carlos" in result
        assert "museums" in result
        assert msg in result
    
    def test_pois_context(self):
        """Test enrichment with POIs context."""
        msg = "Where can I go?"
        context = {"pois": [
            {"name": "Museum"},
            {"name": "Beach"}
        ]}
        result = enrich_message_with_context(msg, "pois", context)
        
        assert "Museum" in result
        assert "Beach" in result
        assert msg in result
    
    def test_events_context(self):
        """Test enrichment with events context."""
        msg = "What's happening?"
        context = {"events": [
            {"name": "Concert"},
            {"name": "Festival"}
        ]}
        result = enrich_message_with_context(msg, "events", context)
        
        assert "Concert" in result
        assert "Festival" in result
    
    def test_matches_context(self):
        """Test enrichment with matches context."""
        msg = "Who are similar users?"
        context = {"matches": [
            {"name": "Alice"},
            {"name": "Bob"}
        ]}
        result = enrich_message_with_context(msg, "matches", context)
        
        assert "Alice" in result
        assert msg in result
    
    def test_invalid_context_type(self):
        """Test with invalid context type."""
        msg = "Hello"
        context = {"data": "something"}
        result = enrich_message_with_context(msg, "invalid_type", context)
        
        # Should return original message
        assert result == msg


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
