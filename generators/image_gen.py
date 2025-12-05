"""
Модуль генерации изображений с использованием DALL-E.
"""
from typing import Optional
from openai import OpenAI
from openai import APIError as OpenAIAPIError

from utils.logger import get_logger
from utils.cache import get_openai_client
from utils.validators import ImageGeneratorConfig
from exceptions import OpenAIError, ValidationError
from config.constants import (
    DALL_E_MODEL,
    IMAGE_DEFAULT_SIZE,
    IMAGE_DEFAULT_QUALITY,
    IMAGE_DEFAULT_COUNT,
    OPENAI_TIMEOUT
)
from utils.retry_handler import retry_openai_call

logger = get_logger(__name__)


class ImageGenerator:
    """
    Генератор изображений с использованием DALL-E 3.
    """
    
    def __init__(self, openai_key: str) -> None:
        """
        Инициализирует генератор изображений.
        
        Args:
            openai_key: API ключ OpenAI
            
        Raises:
            ValidationError: Если API ключ невалиден
        """
        # Валидация через Pydantic
        try:
            config = ImageGeneratorConfig(openai_key=openai_key)
        except Exception as e:
            raise ValidationError(f"Ошибка валидации параметров: {e}") from e
        
        # Используем кэшированный клиент
        self.client: OpenAI = get_openai_client(config.openai_key)
        logger.debug("ImageGenerator инициализирован")

    def generate_image(self, prompt: str) -> str:
        """
        Генерирует изображение по промпту.
        
        Args:
            prompt: Текстовое описание изображения
            
        Returns:
            str: URL сгенерированного изображения
            
        Raises:
            ValidationError: Если промпт пустой
            OpenAIError: При ошибках OpenAI API
        """
        if not prompt or len(prompt.strip()) == 0:
            raise ValidationError("prompt не может быть пустым")
        
        prompt = prompt.strip()
        logger.info(f"Генерация изображения: prompt={prompt[:100]}...")
        
        def _generate() -> str:
            """Внутренняя функция для retry."""
            response = self.client.images.generate(
                model=DALL_E_MODEL,
                prompt=prompt,
                size=IMAGE_DEFAULT_SIZE,
                quality=IMAGE_DEFAULT_QUALITY,
                n=IMAGE_DEFAULT_COUNT,
                timeout=OPENAI_TIMEOUT
            )
            
            if not response.data or len(response.data) == 0:
                raise OpenAIError("Получен пустой ответ от OpenAI API")
            
            image_url: Optional[str] = response.data[0].url
            if not image_url:
                raise OpenAIError("URL изображения отсутствует в ответе")
            
            return image_url
        
        try:
            # Выполняем с retry логикой
            image_url = retry_openai_call(
                _generate,
                operation_name="Генерация изображения"
            )
            
            logger.info(f"Изображение успешно сгенерировано: {image_url}")
            return image_url
            
        except OpenAIAPIError as e:
            logger.error(f"Ошибка OpenAI API при генерации изображения: {e}")
            raise OpenAIError(f"Ошибка генерации изображения: {e}") from e
        except Exception as e:
            logger.error(f"Неожиданная ошибка при генерации изображения: {e}", exc_info=True)
            raise OpenAIError(f"Неожиданная ошибка: {e}") from e
