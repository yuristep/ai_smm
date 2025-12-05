"""
Модуль получения статистики из ВКонтакте.
"""
from typing import Dict, Any, List, Optional
import requests
import datetime
import time
import warnings
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from urllib3.exceptions import InsecureRequestWarning

from utils.logger import get_logger
from utils.validators import safe_get_count, VKPublisherConfig
from exceptions import VKAPIError, ValidationError, NetworkError
from config.constants import VK_API_VERSION, VK_API_BASE_URL, DEFAULT_TIMEOUT, MAX_RETRIES, RETRY_BACKOFF_FACTOR

logger = get_logger(__name__)


class VKStats:
    """
    Класс для получения статистики сообщества ВКонтакте.
    """
    
    def __init__(self, vk_api_key: str, group_id: int) -> None:
        """
        Инициализирует объект статистики.
        
        Args:
            vk_api_key: Токен доступа VK API
            group_id: ID сообщества ВКонтакте
            
        Raises:
            ValidationError: Если параметры невалидны
        """
        # Валидация через Pydantic
        try:
            config = VKPublisherConfig(vk_api_key=vk_api_key, group_id=group_id)
        except Exception as e:
            raise ValidationError(f"Ошибка валидации параметров: {e}") from e
        
        self.vk_api_key: str = config.vk_api_key
        self.group_id: int = config.group_id
        
        # Создаем сессию с повторными попытками
        self.session: requests.Session = requests.Session()
        retry_strategy = Retry(
            total=MAX_RETRIES,
            backoff_factor=RETRY_BACKOFF_FACTOR,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        logger.debug(f"VKStats инициализирован: group_id={self.group_id}")

    def _make_request(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Выполняет запрос к VK API с обработкой ошибок и SSL проблем.
        
        Args:
            method: Название метода API
            params: Параметры запроса
            
        Returns:
            dict: Ответ API
            
        Raises:
            VKAPIError: При ошибках API
            NetworkError: При сетевых ошибках
        """
        url = f"{VK_API_BASE_URL}/{method}"
        params['access_token'] = self.vk_api_key
        params['v'] = VK_API_VERSION
        
        logger.debug(f"Запрос к VK API: {method}")
        
        try:
            response = self.session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
            response.raise_for_status()
            data: Dict[str, Any] = response.json()
            
        except requests.exceptions.SSLError as e:
            # Обработка SSL ошибок с предупреждением
            logger.warning(f"SSL ошибка, повторная попытка без проверки сертификата: {e}")
            time.sleep(2)
            
            # Подавляем предупреждение только для этого запроса
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", InsecureRequestWarning)
                try:
                    response = self.session.get(url, params=params, timeout=DEFAULT_TIMEOUT, verify=False)
                    response.raise_for_status()
                    data = response.json()
                except Exception as retry_e:
                    logger.error(f"Ошибка при повторной попытке SSL запроса: {retry_e}")
                    raise NetworkError(f"SSL ошибка при запросе к VK API: {retry_e}") from retry_e
                    
        except requests.exceptions.Timeout as e:
            logger.error(f"Таймаут при запросе к VK API: {e}")
            raise NetworkError(f"Таймаут запроса к VK API: {e}") from e
        except requests.exceptions.RequestException as e:
            logger.error(f"Сетевая ошибка при запросе к VK API: {e}")
            raise NetworkError(f"Сетевая ошибка: {e}") from e
        except Exception as e:
            logger.error(f"Неожиданная ошибка при запросе к VK API: {e}", exc_info=True)
            raise VKAPIError(f"Неожиданная ошибка: {e}") from e
        
        if 'error' in data:
            error_msg = data['error'].get('error_msg', 'Unknown error')
            error_code = data['error'].get('error_code', 0)
            logger.error(f"Ошибка VK API: {error_msg} (код: {error_code})")
            raise VKAPIError(f"VK API error {error_code}: {error_msg}")
        
        return data

    def get_stats(self, start_date: str, end_date: str) -> Dict[str, Any]:
        """
        Получает общую статистику сообщества за период.
        
        Args:
            start_date: Начальная дата в формате YYYY-MM-DD
            end_date: Конечная дата в формате YYYY-MM-DD
            
        Returns:
            dict: Статистика сообщества
            
        Raises:
            ValidationError: Если даты невалидны
            VKAPIError: При ошибках VK API
        """
        try:
            start_dt = datetime.datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError as e:
            raise ValidationError(f"Неверный формат даты. Ожидается YYYY-MM-DD: {e}")
        
        if start_dt > end_dt:
            raise ValidationError("start_date не может быть позже end_date")
        
        start_dt = start_dt.replace(tzinfo=datetime.timezone.utc)
        end_dt = end_dt.replace(tzinfo=datetime.timezone.utc)
        
        start_unix_time = int(start_dt.timestamp())
        end_unix_time = int(end_dt.timestamp())
        
        logger.info(f"Получение статистики: {start_date} - {end_date}")
        
        response = self._make_request('stats.get', {
            'group_id': self.group_id,
            'timestamp_from': start_unix_time,
            'timestamp_to': end_unix_time
        })
        
        return response['response'][0]

    def get_followers(self) -> int:
        """
        Получает количество подписчиков сообщества.
        
        Returns:
            int: Количество подписчиков
            
        Raises:
            VKAPIError: При ошибках VK API
        """
        logger.info("Получение количества подписчиков")
        
        response = self._make_request('groups.getMembers', {
            'group_id': self.group_id
        })
        
        count: int = response['response']['count']
        logger.info(f"Количество подписчиков: {count}")
        return count

    def get_posts_stats(self, count: int = 10, offset: int = 0) -> List[Dict[str, Any]]:
        """
        Получает статистику по постам сообщества.
        
        Args:
            count: Количество постов для получения (максимум 100)
            offset: Смещение для пагинации
            
        Returns:
            list: Список постов с их статистикой
            
        Raises:
            ValidationError: Если параметры невалидны
            VKAPIError: При ошибках VK API
        """
        if count < 1 or count > 100:
            raise ValidationError("count должен быть от 1 до 100")
        if offset < 0:
            raise ValidationError("offset не может быть отрицательным")
        
        logger.info(f"Получение статистики постов: count={count}, offset={offset}")
        
        response = self._make_request('wall.get', {
            'owner_id': f'-{self.group_id}',
            'count': count,
            'offset': offset,
            'extended': 0
        })
        
        posts: List[Dict[str, Any]] = response['response']['items']
        posts_stats: List[Dict[str, Any]] = []
        
        for post in posts:
            post_text = post.get('text', '')
            post_stat: Dict[str, Any] = {
                'post_id': post.get('id'),
                'date': post.get('date'),
                'text': post_text[:100] + '...' if len(post_text) > 100 else post_text,
                'views': safe_get_count(post, 'views'),
                'likes': safe_get_count(post, 'likes'),
                'reposts': safe_get_count(post, 'reposts'),
                'comments': safe_get_count(post, 'comments'),
                'has_photo': 'attachments' in post and any(
                    att.get('type') == 'photo' for att in post.get('attachments', [])
                )
            }
            posts_stats.append(post_stat)
        
        logger.info(f"Получено {len(posts_stats)} постов")
        return posts_stats

    def get_all_posts_stats(self, max_posts: int = 100) -> List[Dict[str, Any]]:
        """
        Получает статистику по всем постам (с пагинацией).
        
        Args:
            max_posts: Максимальное количество постов для получения
            
        Returns:
            list: Список всех постов с их статистикой
            
        Raises:
            ValidationError: Если max_posts невалиден
        """
        if max_posts < 1:
            raise ValidationError("max_posts должен быть положительным числом")
        
        logger.info(f"Получение статистики по всем постам: max_posts={max_posts}")
        
        all_posts: List[Dict[str, Any]] = []
        offset: int = 0
        count_per_request: int = 100
        
        while len(all_posts) < max_posts:
            remaining = max_posts - len(all_posts)
            current_count = min(count_per_request, remaining)
            
            try:
                posts = self.get_posts_stats(count=current_count, offset=offset)
            except VKAPIError as e:
                logger.error(f"Ошибка при получении постов: {e}")
                break
            
            if not posts:
                break
            
            all_posts.extend(posts)
            offset += len(posts)
            
            if len(posts) < current_count:
                break
        
        logger.info(f"Всего получено {len(all_posts)} постов")
        return all_posts[:max_posts]