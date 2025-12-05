"""
Скрипт для массовой генерации и публикации постов.
Читает темы и тона из JSON файла beauty_topics_openai.json.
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
from utils.json_loader import load_topics_from_json
from pathlib import Path
from exceptions import VKSMMError, ConfigurationError

# Настройка логирования
logger = setup_logger(
    'daily_post',
    log_file=Path('logs/daily_post.log'),
    level=20  # INFO
)

# Путь к JSON файлу с темами
TOPICS_JSON_FILE = Path('beauty_topics_openai.json')


def process_topic(settings, topic: str, tone: str) -> bool:
    """
    Обрабатывает одну тему: генерирует и публикует пост.
    
    Args:
        settings: Настройки приложения
        topic: Тема поста
        tone: Тон поста
        
    Returns:
        bool: True если успешно, False если ошибка
    """
    try:
        logger.info(f"Обработка темы: {topic}")
        print(f"\nОбработка темы: {topic}")
        
        # Генерация
        logger.debug("Генерация текста поста")
        print("Генерация текста поста...")
        post_gen = PostGenerator(settings.openai_key, tone, topic)
        content = post_gen.generate_post()
        print(f"Текст сгенерирован: {content[:100]}...")
        
        logger.debug("Генерация описания для изображения")
        print("Генерация описания для изображения...")
        img_desc = post_gen.generate_post_image_description()
        
        logger.debug("Генерация изображения")
        print("Генерация изображения...")
        img_gen = ImageGenerator(settings.openai_key)
        image_url = img_gen.generate_image(img_desc)
        print(f"Изображение сгенерировано: {image_url}")
        
        # Публикация
        logger.debug("Публикация поста")
        print("Публикация поста в ВКонтакте...")
        publisher = VKPublisher(settings.vk_api_key, settings.vk_group_id)
        result = publisher.publish_post(content, image_url)
        
        post_id = result.get('response', {}).get('post_id', 'N/A')
        logger.info(f"Пост успешно опубликован: topic={topic}, post_id={post_id}")
        print(f"✅ Пост успешно опубликован! ID поста: {post_id}")
        return True
        
    except VKSMMError as e:
        logger.error(f"Ошибка VK_SMM при обработке темы '{topic}': {e}", exc_info=True)
        print(f"❌ Ошибка при обработке темы '{topic}': {e}")
        return False
    except Exception as e:
        logger.error(f"Неожиданная ошибка при обработке темы '{topic}': {e}", exc_info=True)
        print(f"❌ Неожиданная ошибка при обработке темы '{topic}': {e}")
        return False


def main():
    """Основная функция скрипта."""
    try:
        # Загружаем настройки
        settings = get_settings()
        logger.info("Настройки загружены успешно")
        
        # Загружаем темы из JSON файла
        posts = load_topics_from_json(TOPICS_JSON_FILE)
        logger.info(f"Загружено {len(posts)} постов для обработки")
        print(f"\n📋 Загружено {len(posts)} постов из {TOPICS_JSON_FILE}")
        
        success_count = 0
        total_count = len(posts)
        
        for i, post in enumerate(posts, 1):
            topic = post['topic']
            tone = post['tone']
            print(f"\n[{i}/{total_count}] Тема: {topic[:60]}...")
            print(f"Тон: {tone}")
            
            if process_topic(settings, topic, tone):
                success_count += 1
        
        logger.info(f"Обработка завершена: {success_count}/{total_count} успешно")
        print(f"\n✅ Обработка завершена! Успешно: {success_count}/{total_count}")
        
        return 0 if success_count == total_count else 1
        
    except ConfigurationError as e:
        logger.error(f"Ошибка конфигурации: {e}", exc_info=True)
        print(f"❌ Ошибка конфигурации: {e}")
        print(f"Убедитесь, что файл {TOPICS_JSON_FILE} существует и имеет правильный формат.")
        return 1
    except VKSMMError as e:
        logger.error(f"Ошибка VK_SMM: {e}", exc_info=True)
        print(f"❌ Ошибка VK_SMM: {e}")
        return 1
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
        print(f"❌ Критическая ошибка: {e}")
        return 1


if __name__ == "__main__":
    exit(main())