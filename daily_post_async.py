"""
Асинхронная версия скрипта для массовой генерации и публикации постов.
Использует ThreadPoolExecutor для параллельной обработки (надежнее asyncio на Windows).
Читает темы из файлов post_topics_*.json и тона из post_tones.json.
"""
import sys
import io
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from time import monotonic
import requests

# Исправление кодировки для Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from generators.text_gen import PostGenerator
from generators.image_gen import ImageGenerator
from social_publishers.vk_publisher import VKPublisher
from config.settings import get_settings
from utils.logger import setup_logger
from utils.json_loader import (
    load_post_topics_from_json,
    load_post_tones_from_json,
    get_random_tone,
    find_post_topics_files
)
from pathlib import Path
from exceptions import VKSMMError, ConfigurationError, OpenAIError
from utils.cache import get_openai_client
from config.constants import VK_API_VERSION, VK_API_BASE_URL

# Настройка логирования
logger = setup_logger(
    'daily_post_threaded',
    log_file=Path('logs/daily_post_threaded.log'),
    level=20  # INFO
)

# Путь к JSON файлу с тонами
POST_TONES_FILE = Path('post_tones.json')

# Максимальное количество параллельных потоков
MAX_WORKERS = 4  # Ограничиваем параллелизм для избежания rate limits

# Распределение запросов по времени
REQUEST_DELAY_BETWEEN_TOPICS = 2  # Задержка между запуском задач (секунды)

def check_connectivity(settings) -> bool:
    """
    Быстрая проверка доступности OpenAI и VK перед стартом.
    Возвращает True, если оба ресурса доступны (без критических ошибок).
    """
    ok = True

    # VK ping
    try:
        resp = requests.get(
            f"{VK_API_BASE_URL}/utils.getServerTime",
            params={"v": VK_API_VERSION, "access_token": settings.vk_api_key},
            timeout=5,
        )
        data = resp.json()
        if "error" in data:
            err = data["error"].get("error_msg", "unknown")
            logger.warning(f"[preflight] VK API error: {err}")
            print(f"⚠️ VK API ошибка при проверке: {err}")
            ok = False
        else:
            logger.info("[preflight] VK API доступен")
    except Exception as e:
        logger.warning(f"[preflight] VK API недоступен: {e}")
        print(f"⚠️ VK API недоступен: {e}")
        ok = False

    # OpenAI ping (models.list)
    try:
        client = get_openai_client(settings.openai_key)
        client.models.list()
        logger.info("[preflight] OpenAI доступен")
    except Exception as e:
        logger.warning(f"[preflight] OpenAI недоступен: {e}")
        print(f"⚠️ OpenAI недоступен: {e}")
        ok = False

    return ok

def _is_region_block_error(message: str) -> bool:
    """Проверяет, является ли ошибка блокировкой региона OpenAI (403)."""
    if not message:
        return False
    text = message.lower()
    return 'unsupported_country_region_territory' in text or 'request_forbidden' in text or 'code\': 403' in text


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
    log_prefix = f"[topic={topic[:80]}]"
    logger.info(f"{log_prefix} [process_topic] Функция вызвана, tone={tone}")
    print(f"\n🔄 Обработка темы: {topic[:60]}...")
    sys.stdout.flush()
    
    try:
        # Генерация текста
        logger.info(f"{log_prefix} Генерация текста...")
        print("📝 Генерация текста...")
        sys.stdout.flush()
        
        post_gen = PostGenerator(settings.openai_key, tone, topic)
        try:
            t0 = monotonic()
            content = post_gen.generate_post()
            elapsed = monotonic() - t0
            logger.info(f"{log_prefix} Текст получен за {elapsed:.1f}s, длина={len(content)}")
            print(f"✅ Текст получен за {elapsed:.1f}s ({len(content)} символов)")
            sys.stdout.flush()
        except OpenAIError as e:
            if _is_region_block_error(str(e)):
                logger.warning(f"{log_prefix} OpenAI 403 (регион) — пропуск темы")
                print(f"⚠️ OpenAI 403 (регион), пропускаем: {topic}")
                sys.stdout.flush()
                return False
            logger.warning(f"{log_prefix} Ошибка генерации текста: {e} — пропуск")
            print(f"⚠️ Ошибка генерации текста, пропускаем: {topic}")
            sys.stdout.flush()
            return False

        # Описание изображения
        logger.info(f"{log_prefix} Генерация описания изображения...")
        print("🖼️ Генерация описания изображения...")
        sys.stdout.flush()
        
        try:
            t0 = monotonic()
            img_desc = post_gen.generate_post_image_description()
            elapsed = monotonic() - t0
            logger.info(f"{log_prefix} Описание получено за {elapsed:.1f}s, длина={len(img_desc)}")
            print(f"✅ Описание получено за {elapsed:.1f}s ({len(img_desc)} символов)")
            sys.stdout.flush()
        except OpenAIError as e:
            if _is_region_block_error(str(e)):
                logger.warning(f"{log_prefix} OpenAI 403 (регион) при описании — пропуск")
                print(f"⚠️ OpenAI 403 (регион) при описании, пропускаем: {topic}")
                sys.stdout.flush()
                return False
            logger.warning(f"{log_prefix} Ошибка описания: {e} — пропуск")
            print(f"⚠️ Ошибка описания, пропускаем: {topic}")
            sys.stdout.flush()
            return False

        # Генерация изображения
        logger.info(f"{log_prefix} Генерация изображения...")
        print("🎨 Генерация изображения...")
        sys.stdout.flush()
        
        image_url = None
        try:
            img_gen = ImageGenerator(settings.openai_key)
            t0 = monotonic()
            image_url = img_gen.generate_image(img_desc)
            elapsed = monotonic() - t0
            logger.info(f"{log_prefix} Изображение получено за {elapsed:.1f}s")
            print(f"✅ Изображение сгенерировано за {elapsed:.1f}s: {image_url[:50]}...")
            sys.stdout.flush()
        except OpenAIError as e:
            if _is_region_block_error(str(e)):
                logger.warning(f"{log_prefix} Изображение пропущено (OpenAI 403 регион)")
                print(f"⚠️ OpenAI 403 (регион) для изображения, публикуем без картинки")
                sys.stdout.flush()
            else:
                logger.warning(f"{log_prefix} Ошибка генерации изображения: {e}")
                print(f"⚠️ Ошибка изображения, публикуем без картинки")
                sys.stdout.flush()
        
        # Публикация
        logger.info(f"{log_prefix} Публикация поста в VK...")
        print("📤 Публикация поста в ВКонтакте...")
        sys.stdout.flush()
        
        publisher = VKPublisher(settings.vk_api_key, settings.vk_group_id)
        result = publisher.publish_post(content, image_url)
        
        post_id = result.get('response', {}).get('post_id', 'N/A')
        logger.info(f"{log_prefix} Пост успешно опубликован: post_id={post_id}")
        print(f"✅ Пост успешно опубликован! ID поста: {post_id}")
        sys.stdout.flush()
        return True
        
    except VKSMMError as e:
        logger.error(f"Ошибка VK_SMM при обработке темы '{topic}': {e}", exc_info=True)
        print(f"❌ Ошибка при обработке темы '{topic}': {e}")
        return False
    except Exception as e:
        logger.error(f"Неожиданная ошибка при обработке темы '{topic}': {e}", exc_info=True)
        print(f"❌ Неожиданная ошибка при обработке темы '{topic}': {e}")
        return False


def process_all_topics(settings, topics: list[dict], default_tones: list[str]) -> tuple[int, int]:
    """
    Обрабатывает все темы параллельно используя ThreadPoolExecutor.
    
    Args:
        settings: Настройки приложения
        topics: Список тем с 'topic' и опциональным 'tone'
        default_tones: Список тонов для случайного выбора, если тон не указан в теме
        
    Returns:
        tuple: (успешно, всего)
    """
    logger.info(f"[process_all_topics] Начало обработки {len(topics)} тем")
    print(f"📊 Начало обработки {len(topics)} тем в {MAX_WORKERS} потоках...")
    sys.stdout.flush()
    
    success_count = 0
    completed = 0
    total = len(topics)
    
    # Используем ThreadPoolExecutor для параллельной обработки
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # Создаем задачи
        logger.info(f"[process_all_topics] Создание задач для {total} тем...")
        print(f"📝 Создание задач...")
        sys.stdout.flush()
        
        futures = {}
        for i, topic_item in enumerate(topics):
            topic = topic_item['topic']
            tone = topic_item.get('tone') or get_random_tone(default_tones)
            
            # Распределение запросов по времени: добавляем задержку между запусками задач
            if i > 0:  # Не задерживаем первую задачу
                delay = REQUEST_DELAY_BETWEEN_TOPICS
                logger.debug(f"[process_all_topics] Задержка {delay}с перед запуском задачи [{i+1}/{total}]")
                time.sleep(delay)
            
            future = executor.submit(process_topic, settings, topic, tone)
            futures[future] = (i + 1, total, topic)
            logger.debug(f"[process_all_topics] Создана задача [{i+1}/{total}] для темы: {topic[:60]}")
        
        logger.info(f"[process_all_topics] Создано {len(futures)} задач, ожидаем результаты...")
        print(f"▶️ Запущено {len(futures)} задач, ожидаем результаты...")
        sys.stdout.flush()
        
        # Обрабатываем результаты по мере завершения
        for future in as_completed(futures):
            idx, total, topic = futures[future]
            try:
                result = future.result()
                if result is True:
                    success_count += 1
                completed += 1
                remaining = total - completed
                logger.info(f"[progress] Готово {completed}/{total}, успешно {success_count}, осталось {remaining}")
                print(f"▶️ Прогресс: {completed}/{total}, успешно {success_count}, осталось {remaining}")
                sys.stdout.flush()
            except Exception as e:
                completed += 1
                logger.error(f"[progress] Ошибка задачи [{idx}/{total}]: {e}", exc_info=True)
                print(f"❌ Ошибка задачи [{idx}/{total}]: {e}")
                sys.stdout.flush()
    
    logger.info(f"[process_all_topics] Обработка завершена: {success_count}/{total} успешно")
    return success_count, total


def main():
    """Основная функция скрипта."""
    try:
        # Загружаем настройки
        settings = get_settings()
        logger.info("Настройки загружены успешно")

        # Префлайт проверки доступности
        logger.info("Проверка доступности OpenAI и VK...")
        print("🔍 Проверка доступности OpenAI и VK...")
        if not check_connectivity(settings):
            print("❌ Доступ к OpenAI или VK недоступен. Завершаем.")
            return 1
        print("✅ Проверка доступности пройдена.")
        
        # Загружаем тона из post_tones.json
        logger.info(f"Загрузка тонов из {POST_TONES_FILE}...")
        print(f"📝 Загрузка тонов из {POST_TONES_FILE}...")
        try:
            default_tones = load_post_tones_from_json(POST_TONES_FILE)
            logger.info(f"Загружено {len(default_tones)} тонов")
            print(f"✅ Загружено {len(default_tones)} тонов")
        except ConfigurationError as e:
            logger.error(f"Не удалось загрузить тона: {e}")
            print(f"❌ Ошибка загрузки тонов: {e}")
            return 1
        
        # Ищем файлы post_topics_*.json
        logger.info("Поиск файлов post_topics_*.json...")
        print("🔍 Поиск файлов post_topics_*.json...")
        topics_files = find_post_topics_files()
        
        if not topics_files:
            logger.error("Не найдено файлов post_topics_*.json")
            print("❌ Не найдено файлов post_topics_*.json")
            return 1
        
        # Загружаем темы из всех найденных файлов
        all_topics = []
        for topics_file in topics_files:
            try:
                logger.info(f"Загрузка тем из {topics_file}...")
                topics = load_post_topics_from_json(topics_file)
                all_topics.extend(topics)
                logger.info(f"Загружено {len(topics)} тем из {topics_file}")
                print(f"✅ Загружено {len(topics)} тем из {topics_file.name}")
            except ConfigurationError as e:
                logger.warning(f"Ошибка загрузки тем из {topics_file}: {e}")
                print(f"⚠️ Пропущен файл {topics_file.name}: {e}")
                continue
        
        if not all_topics:
            logger.error("Не найдено валидных тем для обработки")
            print("❌ Не найдено валидных тем для обработки")
            return 1
        
        logger.info(f"Всего загружено {len(all_topics)} тем для обработки")
        print(f"\n📋 Всего загружено {len(all_topics)} тем из {len(topics_files)} файлов")
        
        # Запускаем параллельную обработку
        logger.info("Начало параллельной обработки всех тем")
        print("🚀 Параллельная обработка всех тем...")
        sys.stdout.flush()
        
        success_count, total_count = process_all_topics(settings, all_topics, default_tones)
        
        logger.info(f"Обработка завершена: {success_count}/{total_count} успешно")
        print(f"\n✅ Обработка завершена! Успешно: {success_count}/{total_count}")
        
        return 0 if success_count == total_count else 1
        
    except ConfigurationError as e:
        logger.error(f"Ошибка конфигурации: {e}", exc_info=True)
        print(f"❌ Ошибка конфигурации: {e}")
        print(f"Убедитесь, что файлы post_topics_*.json и {POST_TONES_FILE} существуют и имеют правильный формат.")
        return 1
    except VKSMMError as e:
        logger.error(f"Ошибка VK_SMM: {e}", exc_info=True)
        print(f"❌ Ошибка VK_SMM: {e}")
        return 1
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
        print(f"❌ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())

