"""
Утилиты для валидации данных.
"""
from typing import Any, Dict
from pydantic import BaseModel, Field, field_validator

from exceptions import ValidationError


class PostGeneratorConfig(BaseModel):
    """Конфигурация для генератора постов."""
    openai_key: str = Field(..., min_length=10, description="OpenAI API ключ")
    tone: str = Field(..., min_length=1, description="Тон поста")
    topic: str = Field(..., min_length=1, description="Тема поста")
    
    @field_validator('tone', 'topic')
    @classmethod
    def validate_text_fields(cls, v: str) -> str:
        """Валидирует текстовые поля."""
        if not v or len(v.strip()) == 0:
            raise ValueError("Поле не может быть пустым")
        return v.strip()
    
    @field_validator('openai_key')
    @classmethod
    def validate_key(cls, v: str) -> str:
        """Валидирует API ключ."""
        if not v or len(v.strip()) < 10:
            raise ValueError("API ключ должен содержать минимум 10 символов")
        return v.strip()


class ImageGeneratorConfig(BaseModel):
    """Конфигурация для генератора изображений."""
    openai_key: str = Field(..., min_length=10, description="OpenAI API ключ")
    
    @field_validator('openai_key')
    @classmethod
    def validate_key(cls, v: str) -> str:
        """Валидирует API ключ."""
        if not v or len(v.strip()) < 10:
            raise ValueError("API ключ должен содержать минимум 10 символов")
        return v.strip()


class VKPublisherConfig(BaseModel):
    """Конфигурация для публикатора VK."""
    vk_api_key: str = Field(..., min_length=10, description="VK API токен")
    group_id: int = Field(..., gt=0, description="ID сообщества")
    
    @field_validator('vk_api_key')
    @classmethod
    def validate_key(cls, v: str) -> str:
        """Валидирует API ключ."""
        if not v or len(v.strip()) < 10:
            raise ValueError("API ключ должен содержать минимум 10 символов")
        return v.strip()


def safe_get_count(data: Dict[str, Any], key: str, default: int = 0) -> int:
    """
    Безопасно извлекает count из структуры данных VK API.
    
    Args:
        data: Словарь с данными
        key: Ключ для извлечения
        default: Значение по умолчанию
        
    Returns:
        int: Значение count или default
    """
    value = data.get(key, {})
    if isinstance(value, dict):
        return value.get('count', default)
    try:
        return int(value) if value else default
    except (ValueError, TypeError):
        return default

