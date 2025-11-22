# tests/test_llm_service.py
"""
LLM Service için unit testler (mock ile).
"""
import pytest
from unittest.mock import AsyncMock, Mock, patch, MagicMock
from app.services.llm_service import LLMService, LLMError


@pytest.mark.asyncio
class TestLLMService:
    """LLM Service testleri."""
    
    @patch("app.services.llm_service.LLM_API_KEY", "")
    async def test_llm_service_init_missing_key(self):
        """API key yoksa LLMError fırlatmalı."""
        with pytest.raises(LLMError, match="LLM_API_KEY missing"):
            LLMService(api_key="")
    
    @patch("httpx.AsyncClient")
    async def test_llm_generate_success(self, mock_client_class):
        """LLM başarılı yanıt döndürmeli."""
        # Mock response - httpx.Response'in json() method'u sync
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": "Test LLM response"
                }
            }]
        }
        mock_response.text = "{}"
        
        # Mock client
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client
        
        # Test
        service = LLMService(api_key="test_key", base_url="http://test.com", model="test-model")
        result = await service.generate("Test prompt", "System prompt")
        
        assert result == "Test LLM response"
        mock_client.post.assert_called_once()
    
    @patch("httpx.AsyncClient")
    async def test_llm_generate_http_error(self, mock_client_class):
        """HTTP hatası durumunda LLMError fırlatmalı."""
        # Mock error response
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        
        # Mock client
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client
        
        # Test
        service = LLMService(api_key="test_key", base_url="http://test.com", model="test-model")
        
        with pytest.raises(LLMError, match="LLM HTTP 500"):
            await service.generate("Test prompt")
    
    @patch("httpx.AsyncClient")
    async def test_llm_generate_invalid_json(self, mock_client_class):
        """Geçersiz JSON yanıtında LLMError fırlatmalı."""
        # Mock response with invalid JSON - json() method ValueError fırlatmalı
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Invalid JSON")
        mock_response.text = "invalid json"
        
        # Mock client
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client
        
        # Test
        service = LLMService(api_key="test_key", base_url="http://test.com", model="test-model")
        
        with pytest.raises(LLMError, match="LLM response JSON parse failed"):
            await service.generate("Test prompt")

