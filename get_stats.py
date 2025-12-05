"""
Скрипт для получения и отображения статистики постов сообщества.
"""
import sys
import io

# Исправление кодировки для Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from social_stats.vk_stats import VKStats
from config.settings import get_settings
from utils.logger import setup_logger
from pathlib import Path
from datetime import datetime
from exceptions import VKSMMError

def format_date(timestamp):
    """Форматирует timestamp в читаемую дату"""
    return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')

def print_posts_stats(posts_stats):
    """Красиво выводит статистику по постам"""
    if not posts_stats:
        print("Посты не найдены.")
        return
    
    print(f"\n{'='*80}")
    print(f"СТАТИСТИКА ПОСТОВ СООБЩЕСТВА")
    print(f"{'='*80}\n")
    
    total_views = 0
    total_likes = 0
    total_reposts = 0
    total_comments = 0
    
    for i, post in enumerate(posts_stats, 1):
        print(f"Пост #{i} (ID: {post['post_id']})")
        print(f"  Дата публикации: {format_date(post['date'])}")
        print(f"  Текст: {post['text']}")
        print(f"  Просмотры: {post['views']}")
        print(f"  Лайки: {post['likes']}")
        print(f"  Репосты: {post['reposts']}")
        print(f"  Комментарии: {post['comments']}")
        print(f"  Есть фото: {'Да' if post['has_photo'] else 'Нет'}")
        
        # Расчет вовлеченности (engagement rate)
        if post['views'] > 0:
            engagement = ((post['likes'] + post['reposts'] + post['comments']) / post['views']) * 100
            print(f"  Вовлеченность: {engagement:.2f}%")
        
        print()
        
        total_views += post['views']
        total_likes += post['likes']
        total_reposts += post['reposts']
        total_comments += post['comments']
    
    # Общая статистика
    print(f"{'='*80}")
    print(f"ОБЩАЯ СТАТИСТИКА ({len(posts_stats)} постов)")
    print(f"{'='*80}")
    print(f"Всего просмотров: {total_views}")
    print(f"Всего лайков: {total_likes}")
    print(f"Всего репостов: {total_reposts}")
    print(f"Всего комментариев: {total_comments}")
    
    if len(posts_stats) > 0:
        avg_views = total_views / len(posts_stats)
        avg_likes = total_likes / len(posts_stats)
        avg_engagement = ((total_likes + total_reposts + total_comments) / total_views * 100) if total_views > 0 else 0
        print(f"\nСредние показатели:")
        print(f"  Среднее просмотров на пост: {avg_views:.1f}")
        print(f"  Среднее лайков на пост: {avg_likes:.1f}")
        print(f"  Средняя вовлеченность: {avg_engagement:.2f}%")
    
    print(f"{'='*80}\n")

# Настройка логирования
logger = setup_logger(
    'get_stats',
    log_file=Path('logs/get_stats.log'),
    level=20  # INFO
)


def main():
    """Основная функция скрипта."""
    logger.info("Начало получения статистики")
    print("Получение статистики сообщества ВКонтакте...")
    
    try:
        # Загружаем настройки
        settings = get_settings()
        logger.info("Настройки загружены успешно")
        
        stats = VKStats(settings.vk_api_key, settings.vk_group_id)
        
        # Получаем количество подписчиков
        print("\nПолучение количества подписчиков...")
        followers = stats.get_followers()
        print(f"Количество подписчиков: {followers}")
        
        # Получаем статистику по постам
        print("\nПолучение статистики по постам...")
        posts_stats = stats.get_all_posts_stats(max_posts=20)  # Получаем последние 20 постов
        
        # Выводим статистику
        print_posts_stats(posts_stats)
        
        # Топ постов по просмотрам
        if posts_stats:
            print("\nТОП-5 ПОСТОВ ПО ПРОСМОТРАМ:")
            print("-" * 80)
            sorted_by_views = sorted(posts_stats, key=lambda x: x['views'], reverse=True)[:5]
            for i, post in enumerate(sorted_by_views, 1):
                print(f"{i}. Пост ID {post['post_id']}: {post['views']} просмотров, "
                      f"{post['likes']} лайков, {post['reposts']} репостов")
            
            # Топ постов по вовлеченности
            print("\nТОП-5 ПОСТОВ ПО ВОВЛЕЧЕННОСТИ:")
            print("-" * 80)
            posts_with_engagement = [
                {**post, 'engagement': ((post['likes'] + post['reposts'] + post['comments']) / post['views'] * 100) 
                 if post['views'] > 0 else 0}
                for post in posts_stats
            ]
            sorted_by_engagement = sorted(posts_with_engagement, key=lambda x: x['engagement'], reverse=True)[:5]
            for i, post in enumerate(sorted_by_engagement, 1):
                print(f"{i}. Пост ID {post['post_id']}: {post['engagement']:.2f}% вовлеченность "
                      f"({post['likes']} лайков, {post['reposts']} репостов, {post['comments']} комментариев)")
        
    except VKSMMError as e:
        logger.error(f"Ошибка VK_SMM: {e}", exc_info=True)
        print(f"Ошибка при получении статистики: {e}")
        return 1
    except Exception as e:
        logger.error(f"Неожиданная ошибка: {e}", exc_info=True)
        print(f"Неожиданная ошибка: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    main()

