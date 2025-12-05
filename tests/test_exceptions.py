"""
Тесты для кастомных исключений.
"""
import pytest

from exceptions import (
    VKSMMError,
    ConfigurationError,
    ValidationError,
    OpenAIError,
    VKAPIError,
    NetworkError
)


class TestExceptions:
    """Тесты для исключений."""
    
    def test_vksmm_error_base(self):
        """Тест базового исключения."""
        error = VKSMMError("Test error")
        assert str(error) == "Test error"
        assert isinstance(error, Exception)
    
    def test_configuration_error(self):
        """Тест ConfigurationError."""
        error = ConfigurationError("Config error")
        assert str(error) == "Config error"
        assert isinstance(error, VKSMMError)
    
    def test_validation_error(self):
        """Тест ValidationError."""
        error = ValidationError("Validation error")
        assert str(error) == "Validation error"
        assert isinstance(error, VKSMMError)
    
    def test_openai_error(self):
        """Тест OpenAIError."""
        error = OpenAIError("OpenAI error")
        assert str(error) == "OpenAI error"
        assert isinstance(error, VKSMMError)
    
    def test_vkapi_error(self):
        """Тест VKAPIError."""
        error = VKAPIError("VK API error")
        assert str(error) == "VK API error"
        assert isinstance(error, VKSMMError)
    
    def test_network_error(self):
        """Тест NetworkError."""
        error = NetworkError("Network error")
        assert str(error) == "Network error"
        assert isinstance(error, VKSMMError)

