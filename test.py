"""
Тестовый скрипт для проверки генерации и публикации поста.
"""
import sys
import io

# Исправление кодировки для Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from generators.text_gen import PostGenerator
from generators.image_gen import ImageGenerator
from social_publishers.vk_publisher import VKPublisher
from config.settings import get_settings
from utils.logger import setup_logger
from pathlib import Path
from exceptions import VKSMMError

# Настройка логирования
logger = setup_logger(
    'test',
    log_file=Path('logs/test.log'),
    level=20  # INFO
)

def main():
    """Основная функция тестового скрипта."""
    try:
        # Загружаем настройки
        settings = get_settings()
        logger.info("Настройки загружены успешно")
        
        # Генерация контента
        logger.info("Начало генерации контента")
        post_gen = PostGenerator(
            settings.openai_key,
            tone="позитивный и экспертный тон",
            topic="Модные цвета для женских причесок в начале 2026 года"
        )
        
        content = post_gen.generate_post()
        logger.info(f"Текст поста сгенерирован: {len(content)} символов")
        print(f"Текст поста сгенерирован: {content[:100]}...")
        
        img_desc = post_gen.generate_post_image_description()
        logger.info(f"Описание изображения сгенерировано: {len(img_desc)} символов")
        print(f"Описание изображения: {img_desc[:100]}...")
        
        img_gen = ImageGenerator(settings.openai_key)
        image_url = img_gen.generate_image(img_desc)
        logger.info(f"Изображение сгенерировано: {image_url}")
        print(f"Изображение сгенерировано: {image_url}")
        
        # Публикация в ВКонтакте
        logger.info("Начало публикации поста")
        publisher = VKPublisher(settings.vk_api_key, settings.vk_group_id)
        result = publisher.publish_post(content, image_url)
        
        post_id = result.get('response', {}).get('post_id', 'N/A')
        logger.info(f"Пост успешно опубликован: post_id={post_id}")
        print(f"Пост успешно опубликован! ID поста: {post_id}")
        
    except VKSMMError as e:
        logger.error(f"Ошибка VK_SMM: {e}", exc_info=True)
        print(f"Ошибка: {e}")
        return 1
    except Exception as e:
        logger.error(f"Неожиданная ошибка: {e}", exc_info=True)
        print(f"Неожиданная ошибка: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())