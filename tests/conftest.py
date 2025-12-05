"""
Конфигурация pytest и фикстуры.
"""
import pytest
from unittest.mock import Mock, MagicMock
from config.settings import Settings


@pytest.fixture
def mock_settings():
    """Фикстура с мок-настройками."""
    return Settings(
        openai_key="test_openai_key_1234567890",
        vk_api_key="test_vk_key_1234567890",
        vk_group_id=12345
    )


@pytest.fixture
def mock_openai_client():
    """Фикстура с мок-клиентом OpenAI."""
    client = Mock()
    
    # Мок для chat.completions.create
    mock_response = Mock()
    mock_response.choices = [Mock()]
    mock_response.choices[0].message.content = "Test generated post"
    client.chat.completions.create.return_value = mock_response
    
    # Мок для images.generate
    mock_image_response = Mock()
    mock_image_response.data = [Mock()]
    mock_image_response.data[0].url = "https://example.com/image.png"
    client.images.generate.return_value = mock_image_response
    
    return client


@pytest.fixture
def mock_vk_response():
    """Фикстура с мок-ответом VK API."""
    return {
        'response': {
            'post_id': 123,
            'count': 100
        }
    }

