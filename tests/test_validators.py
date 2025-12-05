"""
Тесты для валидаторов.
"""
import pytest
from pydantic import ValidationError as PydanticValidationError

from utils.validators import (
    PostGeneratorConfig,
    ImageGeneratorConfig,
    VKPublisherConfig,
    safe_get_count
)


class TestPostGeneratorConfig:
    """Тесты для PostGeneratorConfig."""
    
    def test_valid_config(self):
        """Тест валидной конфигурации."""
        config = PostGeneratorConfig(
            openai_key="sk-test1234567890",
            tone="позитивный",
            topic="Тестовая тема"
        )
        assert config.openai_key == "sk-test1234567890"
        assert config.tone == "позитивный"
        assert config.topic == "Тестовая тема"
    
    def test_empty_tone(self):
        """Тест пустого тона."""
        with pytest.raises(PydanticValidationError):
            PostGeneratorConfig(
                openai_key="sk-test1234567890",
                tone="",
                topic="Тест"
            )
    
    def test_short_key(self):
        """Тест короткого API ключа."""
        with pytest.raises(PydanticValidationError):
            PostGeneratorConfig(
                openai_key="short",
                tone="позитивный",
                topic="Тест"
            )
    
    def test_whitespace_stripping(self):
        """Тест обрезки пробелов."""
        config = PostGeneratorConfig(
            openai_key="  sk-test1234567890  ",
            tone="  позитивный  ",
            topic="  Тест  "
        )
        assert config.openai_key == "sk-test1234567890"
        assert config.tone == "позитивный"
        assert config.topic == "Тест"


class TestImageGeneratorConfig:
    """Тесты для ImageGeneratorConfig."""
    
    def test_valid_config(self):
        """Тест валидной конфигурации."""
        config = ImageGeneratorConfig(openai_key="sk-test1234567890")
        assert config.openai_key == "sk-test1234567890"
    
    def test_short_key(self):
        """Тест короткого ключа."""
        with pytest.raises(PydanticValidationError):
            ImageGeneratorConfig(openai_key="short")


class TestVKPublisherConfig:
    """Тесты для VKPublisherConfig."""
    
    def test_valid_config(self):
        """Тест валидной конфигурации."""
        config = VKPublisherConfig(vk_api_key="vk1.test1234567890", group_id=12345)
        assert config.vk_api_key == "vk1.test1234567890"
        assert config.group_id == 12345
    
    def test_invalid_group_id(self):
        """Тест невалидного group_id."""
        with pytest.raises(PydanticValidationError):
            VKPublisherConfig(vk_api_key="vk1.test1234567890", group_id=0)
    
    def test_negative_group_id(self):
        """Тест отрицательного group_id."""
        with pytest.raises(PydanticValidationError):
            VKPublisherConfig(vk_api_key="vk1.test1234567890", group_id=-1)


class TestSafeGetCount:
    """Тесты для safe_get_count."""
    
    def test_dict_with_count(self):
        """Тест словаря с count."""
        data = {'views': {'count': 100}}
        assert safe_get_count(data, 'views') == 100
    
    def test_dict_without_count(self):
        """Тест словаря без count."""
        data = {'views': {}}
        assert safe_get_count(data, 'views') == 0
    
    def test_int_value(self):
        """Тест целочисленного значения."""
        data = {'views': 50}
        assert safe_get_count(data, 'views') == 50
    
    def test_missing_key(self):
        """Тест отсутствующего ключа."""
        data = {}
        assert safe_get_count(data, 'views') == 0
    
    def test_none_value(self):
        """Тест None значения."""
        data = {'views': None}
        assert safe_get_count(data, 'views') == 0

