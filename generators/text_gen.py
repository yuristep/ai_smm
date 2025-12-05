"""
Модуль генерации текстовых постов и описаний для изображений.
"""
from typing import Optional
from openai import OpenAI
from openai import APIError as OpenAIAPIError

from utils.logger import get_logger
from utils.cache import get_openai_client, get_system_prompt
from utils.validators import PostGeneratorConfig
from exceptions import OpenAIError, ValidationError
from config.constants import (
    OPENAI_DEFAULT_MODEL,
    VK_MAX_POST_LENGTH,
    OPENAI_TIMEOUT,
    get_user_prompt_post,
    get_user_prompt_image_description
)
from utils.retry_handler import retry_openai_call

logger = get_logger(__name__)


class PostGenerator:
    """
    Генератор текстовых постов и описаний для изображений с использованием OpenAI.
    """
    
    def __init__(self, openai_key: str, tone: str, topic: str) -> None:
        """
        Инициализирует генератор постов.
        
        Args:
            openai_key: API ключ OpenAI
            tone: Тон поста (например, "позитивный и экспертный")
            topic: Тема поста
            
        Raises:
            ValidationError: Если параметры невалидны
        """
        # Валидация через Pydantic
        try:
            config = PostGeneratorConfig(
                openai_key=openai_key,
                tone=tone,
                topic=topic
            )
        except Exception as e:
            raise ValidationError(f"Ошибка валидации параметров: {e}") from e
        
        # Используем кэшированный клиент
        self.client: OpenAI = get_openai_client(config.openai_key)
        self.tone: str = config.tone
        self.topic: str = config.topic
        
        logger.debug(f"PostGenerator инициализирован: tone={self.tone}, topic={self.topic[:50]}...")

    def generate_post(self) -> str:
        """
        Генерирует текст поста на основе темы и тона.
        
        Returns:
            str: Сгенерированный текст поста
            
        Raises:
            OpenAIError: При ошибках OpenAI API
        """
        logger.info(f"Генерация поста: topic={self.topic[:50]}..., tone={self.tone}")
        
        def _generate() -> str:
            """Внутренняя функция для retry."""
            # Используем кэшированный промпт
            system_prompt = get_system_prompt('smm')
            
            response = self.client.chat.completions.create(
                model=OPENAI_DEFAULT_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": get_user_prompt_post(self.topic, self.tone)
                    }
                ],
                timeout=OPENAI_TIMEOUT
            )
            
            content: Optional[str] = response.choices[0].message.content
            if not content:
                raise OpenAIError("Получен пустой ответ от OpenAI API")
            
            return content
        
        try:
            # Выполняем с retry логикой
            content = retry_openai_call(
                _generate,
                operation_name="Генерация поста"
            )
            
            # Валидация и обрезание длины (второй уровень защиты)
            original_length = len(content)
            if original_length > VK_MAX_POST_LENGTH:
                logger.warning(
                    f"Пост превышает лимит ({original_length} > {VK_MAX_POST_LENGTH} символов). "
                    f"Обрезаем до {VK_MAX_POST_LENGTH} символов."
                )
                # Обрезаем до лимита, стараясь не обрывать на середине слова
                content = content[:VK_MAX_POST_LENGTH]
                # Пробуем найти последний пробел, чтобы не обрывать слово
                last_space = content.rfind(' ')
                if last_space > VK_MAX_POST_LENGTH * 0.9:  # Если пробел не слишком далеко от конца
                    content = content[:last_space]
                else:
                    content = content[:VK_MAX_POST_LENGTH]
            
            logger.info(f"Пост успешно сгенерирован, длина: {len(content)} символов" + 
                       (f" (обрезан с {original_length})" if original_length > len(content) else ""))
            return content
            
        except OpenAIAPIError as e:
            logger.error(f"Ошибка OpenAI API при генерации поста: {e}")
            raise OpenAIError(f"Ошибка генерации поста: {e}") from e
        except Exception as e:
            logger.error(f"Неожиданная ошибка при генерации поста: {e}", exc_info=True)
            raise OpenAIError(f"Неожиданная ошибка: {e}") from e

    def generate_post_image_description(self) -> str:
        """
        Генерирует описание для изображения на основе темы.
        
        Returns:
            str: Описание для генерации изображения
            
        Raises:
            OpenAIError: При ошибках OpenAI API
        """
        logger.info(f"Генерация описания изображения: topic={self.topic[:50]}...")
        
        def _generate() -> str:
            """Внутренняя функция для retry."""
            # Используем кэшированный промпт
            system_prompt = get_system_prompt('image')
            
            response = self.client.chat.completions.create(
                model=OPENAI_DEFAULT_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": get_user_prompt_image_description(self.topic)
                    }
                ],
                timeout=OPENAI_TIMEOUT
            )
            
            content: Optional[str] = response.choices[0].message.content
            if not content:
                raise OpenAIError("Получен пустой ответ от OpenAI API")
            
            return content
        
        try:
            # Выполняем с retry логикой
            content = retry_openai_call(
                _generate,
                operation_name="Генерация описания изображения"
            )
            
            logger.info(f"Описание изображения успешно сгенерировано, длина: {len(content)} символов")
            return content
            
        except OpenAIAPIError as e:
            logger.error(f"Ошибка OpenAI API при генерации описания: {e}")
            raise OpenAIError(f"Ошибка генерации описания: {e}") from e
        except Exception as e:
            logger.error(f"Неожиданная ошибка при генерации описания: {e}", exc_info=True)
            raise OpenAIError(f"Ошибка генерации описания: {e}") from e
