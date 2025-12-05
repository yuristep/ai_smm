"""
Утилиты для загрузки данных из JSON файлов.
"""
import json
import random
import re
from pathlib import Path
from typing import List, Dict, Optional

from utils.logger import get_logger
from exceptions import ConfigurationError

logger = get_logger(__name__)


def sanitize_text_for_openai(text: str) -> str:
    """
    Очищает текст от специальных символов, которые могут вызывать проблемы с OpenAI API.
    
    Заменяет:
    - Неразрывный дефис (U+2011) → обычный дефис
    - Короткое тире (U+2013) → обычный дефис
    - Длинное тире (U+2014) оставляется (корректный символ для русского текста)
    - Непечатаемые символы → удаляются
    
    Args:
        text: Текст для очистки
        
    Returns:
        str: Очищенный текст
    """
    if not text:
        return text
    
    # Заменяем проблемные дефисы на обычный дефис
    text = text.replace('\u2011', '-')  # неразрывный дефис
    text = text.replace('\u2013', '-')  # короткое тире
    
    # Удаляем непечатаемые символы (кроме пробелов, переносов строк, табуляции)
    text = re.sub(r'[\x00-\x08\x0B-\x1F\x7F-\x9F]', '', text)
    
    return text


def load_post_topics_from_json(json_file: Path) -> List[Dict[str, Optional[str]]]:
    """
    Загружает темы из файла формата post_topics_*.json.
    
    Структура файла: массив объектов с полями:
    - topic (обязательное): тема публикации
    - tone (опциональное): тон публикации
    
    Args:
        json_file: Путь к JSON файлу
        
    Returns:
        list: Список словарей с ключами 'topic' и опциональным 'tone'
        
    Raises:
        ConfigurationError: Если файл не найден или имеет неверный формат
    """
    if not json_file.exists():
        raise ConfigurationError(f"Файл {json_file} не найден")
    
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Поддержка двух форматов:
        # 1) корневой массив объектов: [{...}, {...}]
        # 2) объект с ключом 'posts': {"posts": [{...}, {...}]}
        if isinstance(data, list):
            topics = data
        elif isinstance(data, dict) and 'posts' in data:
            topics = data['posts']
        else:
            keys = list(data.keys()) if isinstance(data, dict) else []
            raise ConfigurationError(
                f"В файле {json_file} ожидается корневой массив объектов или объект с ключом 'posts'. "
                f"Получен тип: {type(data).__name__}"
                + (f", найдены ключи: {keys}" if keys else "")
            )
        
        if not isinstance(topics, list):
            raise ConfigurationError(f"В файле {json_file} 'posts' должен быть массивом")
        
        # Валидация структуры
        validated_topics = []
        for i, item in enumerate(topics):
            if not isinstance(item, dict):
                logger.warning(f"Пропущен элемент {i}: не является словарем")
                continue
            
            # topic обязателен, tone опционален
            if 'topic' not in item:
                logger.warning(f"Пропущен элемент {i}: отсутствует обязательное поле 'topic'")
                continue
            
            if not item['topic']:
                logger.warning(f"Пропущен элемент {i}: пустое поле 'topic'")
                continue
            
            # Очистка и валидация topic
            topic_raw = str(item['topic']).strip()
            topic_cleaned = sanitize_text_for_openai(topic_raw)
            
            if topic_raw != topic_cleaned:
                logger.debug(f"Очищен topic в элементе {i}: заменены специальные символы")
            
            # Очистка и валидация tone (если есть)
            tone_cleaned = None
            if item.get('tone'):
                tone_raw = str(item['tone']).strip()
                tone_cleaned = sanitize_text_for_openai(tone_raw)
                if tone_raw != tone_cleaned:
                    logger.debug(f"Очищен tone в элементе {i}: заменены специальные символы")
            
            validated_topics.append({
                'topic': topic_cleaned,
                'tone': tone_cleaned
            })
        
        if not validated_topics:
            raise ConfigurationError(f"В файле {json_file} не найдено валидных тем")
        
        logger.info(f"Загружено {len(validated_topics)} тем из {json_file}")
        return validated_topics
        
    except json.JSONDecodeError as e:
        raise ConfigurationError(f"Ошибка парсинга JSON в файле {json_file}: {e}") from e
    except Exception as e:
        raise ConfigurationError(f"Ошибка при чтении файла {json_file}: {e}") from e


def load_post_tones_from_json(json_file: Path) -> List[str]:
    """
    Загружает список тонов из файла post_tones.json.
    
    Структура файла: объект с ключом 'tones', содержащий массив объектов с ключом 'tone'.
    Формат: {"tones": [{"tone": "тон1"}, {"tone": "тон2"}]}
    
    Args:
        json_file: Путь к JSON файлу
        
    Returns:
        list: Список тонов (строки)
        
    Raises:
        ConfigurationError: Если файл не найден или имеет неверный формат
    """
    if not json_file.exists():
        raise ConfigurationError(f"Файл {json_file} не найден")
    
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Ожидаем объект с ключом 'tones'
        if not isinstance(data, dict):
            raise ConfigurationError(
                f"В файле {json_file} ожидается объект с ключом 'tones'. "
                f"Получен тип: {type(data).__name__}"
            )
        
        if 'tones' not in data:
            raise ConfigurationError(
                f"В файле {json_file} отсутствует ключ 'tones'. "
                f"Найдены ключи: {list(data.keys())}"
            )
        
        tones = data['tones']
        
        if not isinstance(tones, list):
            raise ConfigurationError(f"В файле {json_file} 'tones' должен быть массивом")
        
        # Валидация и очистка тонов
        # Формат: массив объектов с ключом 'tone': [{"tone": "тон1"}, {"tone": "тон2"}]
        validated_tones = []
        for i, tone_item in enumerate(tones):
            # Ожидаем объект с ключом 'tone'
            if not isinstance(tone_item, dict):
                logger.warning(f"Пропущен элемент {i}: не является объектом. Тип: {type(tone_item).__name__}")
                continue
            
            if 'tone' not in tone_item:
                logger.warning(f"Пропущен элемент {i}: отсутствует ключ 'tone'. Найдены ключи: {list(tone_item.keys())}")
                continue
            
            tone_value = tone_item['tone']
            
            # Валидация и очистка
            if not isinstance(tone_value, str):
                logger.warning(f"Пропущен элемент {i}: значение тона не является строкой. Тип: {type(tone_value).__name__}")
                continue
            
            tone_raw = tone_value.strip()
            tone_cleaned = sanitize_text_for_openai(tone_raw)
            
            if tone_raw != tone_cleaned:
                logger.debug(f"Очищен tone в элементе {i}: заменены специальные символы")
            
            if not tone_cleaned:
                logger.warning(f"Пропущен элемент {i}: пустой тон")
                continue
            
            validated_tones.append(tone_cleaned)
        
        if not validated_tones:
            raise ConfigurationError(f"В файле {json_file} не найдено валидных тонов")
        
        logger.info(f"Загружено {len(validated_tones)} тонов из {json_file}")
        return validated_tones
        
    except json.JSONDecodeError as e:
        raise ConfigurationError(f"Ошибка парсинга JSON в файле {json_file}: {e}") from e
    except Exception as e:
        raise ConfigurationError(f"Ошибка при чтении файла {json_file}: {e}") from e


def get_random_tone(tones: List[str]) -> str:
    """
    Возвращает случайный тон из списка.
    
    Args:
        tones: Список тонов
        
    Returns:
        str: Случайный тон
    """
    return random.choice(tones)


def find_post_topics_files(directory: Path = Path('.')) -> List[Path]:
    """
    Находит все файлы формата post_topics_*.json в указанной директории.
    
    Args:
        directory: Директория для поиска (по умолчанию текущая)
        
    Returns:
        list: Список путей к найденным файлам, отсортированный по имени
    """
    pattern = 'post_topics_*.json'
    files = sorted(directory.glob(pattern))
    logger.info(f"Найдено {len(files)} файлов по паттерну '{pattern}' в {directory}")
    return files


# Обратная совместимость: старая функция для старого формата
def load_topics_from_json(json_file: Path) -> List[Dict[str, str]]:
    """
    Загружает темы и тона из JSON файла (старый формат для обратной совместимости).
    
    Args:
        json_file: Путь к JSON файлу
        
    Returns:
        list: Список словарей с ключами 'topic' и 'tone'
        
    Raises:
        ConfigurationError: Если файл не найден или имеет неверный формат
    """
    if not json_file.exists():
        raise ConfigurationError(f"Файл {json_file} не найден")
    
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Поддержка двух форматов:
        # 1) словарь с ключом 'posts'
        # 2) сразу список постов (корневой массив)
        if isinstance(data, list):
            posts = data
        elif 'posts' in data:
            posts = data['posts']
        else:
            keys = list(data.keys()) if hasattr(data, 'keys') else type(data).__name__
            raise ConfigurationError(
                f"В файле {json_file} отсутствует ключ 'posts' или файл должен содержать корневой массив. "
                f"Найдены ключи: {keys}"
            )
        if not isinstance(posts, list):
            raise ConfigurationError(f"В файле {json_file} 'posts' должен быть массивом")
        
        # Валидация структуры - только формат {topic, tone}
        validated_posts = []
        for i, post in enumerate(posts):
            if not isinstance(post, dict):
                logger.warning(f"Пропущен элемент {i}: не является словарем")
                continue
            
            # Только формат {topic, tone}
            if 'topic' not in post or 'tone' not in post:
                logger.warning(f"Пропущен элемент {i}: отсутствуют обязательные поля 'topic' и 'tone'")
                continue
            
            if not post['topic'] or not post['tone']:
                logger.warning(f"Пропущен элемент {i}: пустые 'topic' или 'tone'")
                continue
            
            validated_posts.append({
                'topic': str(post['topic']).strip(),
                'tone': str(post['tone']).strip()
            })
        
        if not validated_posts:
            raise ConfigurationError(f"В файле {json_file} не найдено валидных постов")
        
        logger.info(f"Загружено {len(validated_posts)} постов из {json_file}")
        return validated_posts
        
    except json.JSONDecodeError as e:
        raise ConfigurationError(f"Ошибка парсинга JSON в файле {json_file}: {e}") from e
    except Exception as e:
        raise ConfigurationError(f"Ошибка при чтении файла {json_file}: {e}") from e

