"""
Тесты для генераторов.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock

from generators.text_gen import PostGenerator
from generators.image_gen import ImageGenerator
from exceptions import ValidationError, OpenAIError


class TestPostGenerator:
    """Тесты для PostGenerator."""
    
    @patch('generators.text_gen.get_openai_client')
    def test_init_valid(self, mock_get_client):
        """Тест инициализации с валидными параметрами."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        generator = PostGenerator(
            openai_key="sk-test1234567890",
            tone="позитивный",
            topic="Тест"
        )
        
        assert generator.tone == "позитивный"
        assert generator.topic == "Тест"
        assert generator.client == mock_client
    
    def test_init_invalid_key(self):
        """Тест инициализации с невалидным ключом."""
        with pytest.raises(ValidationError):
            PostGenerator(openai_key="short", tone="позитивный", topic="Тест")
    
    def test_init_empty_tone(self):
        """Тест инициализации с пустым тоном."""
        with pytest.raises(ValidationError):
            PostGenerator(
                openai_key="sk-test1234567890",
                tone="",
                topic="Тест"
            )
    
    @patch('generators.text_gen.get_openai_client')
    @patch('generators.text_gen.get_system_prompt')
    def test_generate_post_success(self, mock_prompt, mock_get_client):
        """Тест успешной генерации поста."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        mock_prompt.return_value = "System prompt"
        
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "Generated post text"
        mock_client.chat.completions.create.return_value = mock_response
        
        generator = PostGenerator(
            openai_key="sk-test1234567890",
            tone="позитивный",
            topic="Тест"
        )
        
        result = generator.generate_post()
        
        assert result == "Generated post text"
        mock_client.chat.completions.create.assert_called_once()
    
    @patch('generators.text_gen.get_openai_client')
    @patch('generators.text_gen.get_system_prompt')
    def test_generate_post_empty_response(self, mock_prompt, mock_get_client):
        """Тест генерации с пустым ответом."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        mock_prompt.return_value = "System prompt"
        
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = None
        mock_client.chat.completions.create.return_value = mock_response
        
        generator = PostGenerator(
            openai_key="sk-test1234567890",
            tone="позитивный",
            topic="Тест"
        )
        
        with pytest.raises(OpenAIError):
            generator.generate_post()


class TestImageGenerator:
    """Тесты для ImageGenerator."""
    
    @patch('generators.image_gen.get_openai_client')
    def test_init_valid(self, mock_get_client):
        """Тест инициализации с валидным ключом."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        generator = ImageGenerator(openai_key="sk-test1234567890")
        
        assert generator.client == mock_client
    
    def test_init_invalid_key(self):
        """Тест инициализации с невалидным ключом."""
        with pytest.raises(ValidationError):
            ImageGenerator(openai_key="short")
    
    @patch('generators.image_gen.get_openai_client')
    def test_generate_image_success(self, mock_get_client):
        """Тест успешной генерации изображения."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        mock_response = Mock()
        mock_response.data = [Mock()]
        mock_response.data[0].url = "https://example.com/image.png"
        mock_client.images.generate.return_value = mock_response
        
        generator = ImageGenerator(openai_key="sk-test1234567890")
        result = generator.generate_image("test prompt")
        
        assert result == "https://example.com/image.png"
        mock_client.images.generate.assert_called_once()
    
    @patch('generators.image_gen.get_openai_client')
    def test_generate_image_empty_prompt(self, mock_get_client):
        """Тест генерации с пустым промптом."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        generator = ImageGenerator(openai_key="sk-test1234567890")
        
        with pytest.raises(ValidationError):
            generator.generate_image("")

