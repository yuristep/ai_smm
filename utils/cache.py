"""
Утилиты для кэширования.
"""
from typing import Optional, TypeVar, Callable
from functools import lru_cache
from openai import OpenAI

from config.constants import SYSTEM_PROMPTS, SystemPromptRole

T = TypeVar('T')

# Глобальный кэш клиентов OpenAI
_openai_clients: dict[str, OpenAI] = {}


def get_openai_client(api_key: str) -> OpenAI:
    """
    Получает или создает клиент OpenAI (singleton по ключу).
    
    Args:
        api_key: API ключ OpenAI
        
    Returns:
        OpenAI: Клиент OpenAI
    """
    if api_key not in _openai_clients:
        _openai_clients[api_key] = OpenAI(api_key=api_key)
    return _openai_clients[api_key]


@lru_cache(maxsize=100)
def get_system_prompt(role: SystemPromptRole) -> str:
    """
    Получает системный промпт для роли (с кэшированием).
    
    Args:
        role: Роль (smm, image)
        
    Returns:
        str: Системный промпт
        
    Raises:
        KeyError: Если роль не найдена в SYSTEM_PROMPTS
    """
    if role not in SYSTEM_PROMPTS:
        raise KeyError(f"Неизвестная роль промпта: {role}. Доступные роли: {list(SYSTEM_PROMPTS.keys())}")
    return SYSTEM_PROMPTS[role]

