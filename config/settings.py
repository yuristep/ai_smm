"""
Модуль для загрузки и валидации настроек из переменных окружения.
"""
from dataclasses import dataclass
from typing import Optional
from dotenv import load_dotenv
import os

from exceptions import ConfigurationError


@dataclass
class Settings:
    """Настройки приложения."""
    openai_key: str
    vk_api_key: str
    vk_group_id: int
    
    def __post_init__(self) -> None:
        """Валидация настроек после инициализации."""
        if not self.openai_key or len(self.openai_key.strip()) < 10:
            raise ConfigurationError("OPENAI_KEY не найден или невалиден")
        
        if not self.vk_api_key or len(self.vk_api_key.strip()) < 10:
            raise ConfigurationError("VK_API_KEY не найден или невалиден")
        
        if not self.vk_group_id or self.vk_group_id <= 0:
            raise ConfigurationError("VK_GROUP_ID не найден или невалиден")
    
    @classmethod
    def from_env(cls) -> 'Settings':
        """
        Загружает настройки из переменных окружения.
        
        Returns:
            Settings: Объект с настройками
            
        Raises:
            ConfigurationError: Если настройки не найдены или невалидны
        """
        load_dotenv()
        
        openai_key = os.getenv('OPENAI_KEY', '').strip()
        vk_api_key = os.getenv('VK_API_KEY', '').strip()
        vk_group_id_str = os.getenv('VK_GROUP_ID', '').strip()
        
        try:
            vk_group_id = int(vk_group_id_str) if vk_group_id_str else 0
        except ValueError:
            raise ConfigurationError(f"VK_GROUP_ID должен быть числом, получено: {vk_group_id_str}")
        
        return cls(
            openai_key=openai_key,
            vk_api_key=vk_api_key,
            vk_group_id=vk_group_id
        )


# Singleton для глобального доступа к настройкам
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """
    Получает глобальный экземпляр настроек (singleton).
    
    Returns:
        Settings: Объект с настройками
    """
    global _settings
    if _settings is None:
        _settings = Settings.from_env()
    return _settings

