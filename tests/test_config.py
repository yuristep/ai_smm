"""
Тесты для модуля конфигурации.
"""
import pytest
import os
from unittest.mock import patch
from config.settings import Settings, get_settings
from exceptions import ConfigurationError


class TestSettings:
    """Тесты для Settings."""
    
    def test_valid_settings(self):
        """Тест валидных настроек."""
        settings = Settings(
            openai_key="sk-test1234567890",
            vk_api_key="vk1.test1234567890",
            vk_group_id=12345
        )
        
        assert settings.openai_key == "sk-test1234567890"
        assert settings.vk_api_key == "vk1.test1234567890"
        assert settings.vk_group_id == 12345
    
    def test_invalid_openai_key(self):
        """Тест невалидного OpenAI ключа."""
        with pytest.raises(ConfigurationError):
            Settings(
                openai_key="short",
                vk_api_key="vk1.test1234567890",
                vk_group_id=12345
            )
    
    def test_invalid_group_id(self):
        """Тест невалидного group_id."""
        with pytest.raises(ConfigurationError):
            Settings(
                openai_key="sk-test1234567890",
                vk_api_key="vk1.test1234567890",
                vk_group_id=0
            )
    
    @patch('config.settings.load_dotenv')
    @patch.dict(os.environ, {
        'OPENAI_KEY': 'sk-test1234567890',
        'VK_API_KEY': 'vk1.test1234567890',
        'VK_GROUP_ID': '12345'
    })
    def test_from_env_success(self, mock_load_dotenv):
        """Тест успешной загрузки из окружения."""
        settings = Settings.from_env()
        
        assert settings.openai_key == 'sk-test1234567890'
        assert settings.vk_api_key == 'vk1.test1234567890'
        assert settings.vk_group_id == 12345
    
    @patch('config.settings.load_dotenv')
    @patch.dict(os.environ, {
        'OPENAI_KEY': '',
        'VK_API_KEY': 'vk1.test1234567890',
        'VK_GROUP_ID': '12345'
    })
    def test_from_env_missing_key(self, mock_load_dotenv):
        """Тест загрузки с отсутствующим ключом."""
        with pytest.raises(ConfigurationError):
            Settings.from_env()
    
    def test_get_settings_singleton(self):
        """Тест singleton паттерна."""
        with patch('config.settings.Settings.from_env') as mock_from_env:
            mock_settings = Settings(
                openai_key="sk-test1234567890",
                vk_api_key="vk1.test1234567890",
                vk_group_id=12345
            )
            mock_from_env.return_value = mock_settings
            
            settings1 = get_settings()
            settings2 = get_settings()
            
            assert settings1 is settings2
            mock_from_env.assert_called_once()

