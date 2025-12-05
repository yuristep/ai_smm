"""
Асинхронные версии генераторов для параллельной обработки.
"""
from typing import Optional
from openai import AsyncOpenAI
from openai import APIError as OpenAIAPIError

from utils.logger import get_logger
from utils.cache import get_system_prompt
from utils.validators import PostGeneratorConfig, ImageGeneratorConfig
from exceptions import OpenAIError, ValidationError
from config.constants import (
    OPENAI_DEFAULT_MODEL,
    DALL_E_MODEL,
    IMAGE_DEFAULT_SIZE,
    IMAGE_DEFAULT_QUALITY,
    IMAGE_DEFAULT_COUNT,
    VK_MAX_POST_LENGTH,
    get_user_prompt_post,
    get_user_prompt_image_description
)

logger = get_logger(__name__)

# Глобальный кэш асинхронных клиентов OpenAI
_async_openai_clients: dict[str, AsyncOpenAI] = {}


def get_async_openai_client(api_key: str) -> AsyncOpenAI:
    """
    Получает или создает асинхронный клиент OpenAI (singleton по ключу).
    
    Args:
        api_key: API ключ OpenAI
        
    Returns:
        AsyncOpenAI: Асинхронный клиент OpenAI
    """
    if api_key not in _async_openai_clients:
        _async_openai_clients[api_key] = AsyncOpenAI(api_key=api_key)
    return _async_openai_clients[api_key]


class AsyncPostGenerator:
    """
    Асинхронный генератор текстовых постов.
    """
    
    def __init__(self, openai_key: str, tone: str, topic: str) -> None:
        """
        Инициализирует асинхронный генератор постов.
        
        Args:
            openai_key: API ключ OpenAI
            tone: Тон поста
            topic: Тема поста
            
        Raises:
            ValidationError: Если параметры невалидны
        """
        try:
            config = PostGeneratorConfig(
                openai_key=openai_key,
                tone=tone,
                topic=topic
            )
        except Exception as e:
            raise ValidationError(f"Ошибка валидации параметров: {e}") from e
        
        self.client: AsyncOpenAI = get_async_openai_client(config.openai_key)
        self.tone: str = config.tone
        self.topic: str = config.topic
        
        logger.debug(f"AsyncPostGenerator инициализирован: tone={self.tone}, topic={self.topic[:50]}...")

    async def generate_post(self) -> str:
        """
        Асинхронно генерирует текст поста.
        
        Returns:
            str: Сгенерированный текст поста
            
        Raises:
            OpenAIError: При ошибках OpenAI API
        """
        logger.info(f"Асинхронная генерация поста: topic={self.topic[:50]}..., tone={self.tone}")
        
        try:
            system_prompt = get_system_prompt('smm')
            
            response = await self.client.chat.completions.create(
                model=OPENAI_DEFAULT_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": get_user_prompt_post(self.topic, self.tone)
                    }
                ]
            )
            
            content: Optional[str] = response.choices[0].message.content
            if not content:
                raise OpenAIError("Получен пустой ответ от OpenAI API")
            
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
            
            logger.info(f"Пост успешно сгенерирован асинхронно, длина: {len(content)} символов" + 
                       (f" (обрезан с {original_length})" if original_length > len(content) else ""))
            return content
            
        except OpenAIAPIError as e:
            logger.error(f"Ошибка OpenAI API при асинхронной генерации поста: {e}")
            raise OpenAIError(f"Ошибка генерации поста: {e}") from e
        except Exception as e:
            logger.error(f"Неожиданная ошибка при асинхронной генерации поста: {e}", exc_info=True)
            raise OpenAIError(f"Неожиданная ошибка: {e}") from e

    async def generate_post_image_description(self) -> str:
        """
        Асинхронно генерирует описание для изображения.
        
        Returns:
            str: Описание для генерации изображения
            
        Raises:
            OpenAIError: При ошибках OpenAI API
        """
        logger.info(f"Асинхронная генерация описания изображения: topic={self.topic[:50]}...")
        
        try:
            system_prompt = get_system_prompt('image')
            
            response = await self.client.chat.completions.create(
                model=OPENAI_DEFAULT_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": get_user_prompt_image_description(self.topic)
                    }
                ]
            )
            
            content: Optional[str] = response.choices[0].message.content
            if not content:
                raise OpenAIError("Получен пустой ответ от OpenAI API")
            
            logger.info(f"Описание изображения успешно сгенерировано асинхронно, длина: {len(content)} символов")
            return content
            
        except OpenAIAPIError as e:
            logger.error(f"Ошибка OpenAI API при асинхронной генерации описания: {e}")
            raise OpenAIError(f"Ошибка генерации описания: {e}") from e
        except Exception as e:
            logger.error(f"Неожиданная ошибка при асинхронной генерации описания: {e}", exc_info=True)
            raise OpenAIError(f"Неожиданная ошибка: {e}") from e


class AsyncImageGenerator:
    """
    Асинхронный генератор изображений.
    """
    
    def __init__(self, openai_key: str) -> None:
        """
        Инициализирует асинхронный генератор изображений.
        
        Args:
            openai_key: API ключ OpenAI
            
        Raises:
            ValidationError: Если API ключ невалиден
        """
        try:
            config = ImageGeneratorConfig(openai_key=openai_key)
        except Exception as e:
            raise ValidationError(f"Ошибка валидации параметров: {e}") from e
        
        self.client: AsyncOpenAI = get_async_openai_client(config.openai_key)
        logger.debug("AsyncImageGenerator инициализирован")

    async def generate_image(self, prompt: str) -> str:
        """
        Асинхронно генерирует изображение по промпту.
        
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
        logger.info(f"Асинхронная генерация изображения: prompt={prompt[:100]}...")
        
        try:
            response = await self.client.images.generate(
                model=DALL_E_MODEL,
                prompt=prompt,
                size=IMAGE_DEFAULT_SIZE,
                quality=IMAGE_DEFAULT_QUALITY,
                n=IMAGE_DEFAULT_COUNT,
            )
            
            if not response.data or len(response.data) == 0:
                raise OpenAIError("Получен пустой ответ от OpenAI API")
            
            image_url: Optional[str] = response.data[0].url
            if not image_url:
                raise OpenAIError("URL изображения отсутствует в ответе")
            
            logger.info(f"Изображение успешно сгенерировано асинхронно: {image_url}")
            return image_url
            
        except OpenAIAPIError as e:
            logger.error(f"Ошибка OpenAI API при асинхронной генерации изображения: {e}")
            raise OpenAIError(f"Ошибка генерации изображения: {e}") from e
        except Exception as e:
            logger.error(f"Неожиданная ошибка при асинхронной генерации изображения: {e}", exc_info=True)
            raise OpenAIError(f"Неожиданная ошибка: {e}") from e

