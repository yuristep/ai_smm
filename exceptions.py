"""
Кастомные исключения для проекта VK_SMM.
"""


class VKSMMError(Exception):
    """Базовое исключение для проекта VK_SMM."""
    pass


class ConfigurationError(VKSMMError):
    """Ошибка конфигурации (отсутствуют переменные окружения и т.д.)."""
    pass


class ValidationError(VKSMMError):
    """Ошибка валидации входных данных."""
    pass


class OpenAIError(VKSMMError):
    """Ошибки OpenAI API."""
    pass


class VKAPIError(VKSMMError):
    """Ошибки VK API."""
    pass


class NetworkError(VKSMMError):
    """Ошибки сетевых запросов."""
    pass

