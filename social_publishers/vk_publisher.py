"""
Модуль публикации постов в ВКонтакте.
"""
from typing import Optional, Dict, Any
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from utils.logger import get_logger
from utils.validators import VKPublisherConfig
from exceptions import VKAPIError, ValidationError, NetworkError
from config.constants import VK_MAX_POST_LENGTH
from config.constants import VK_API_VERSION, VK_API_BASE_URL, DEFAULT_TIMEOUT, MAX_RETRIES, RETRY_BACKOFF_FACTOR

logger = get_logger(__name__)


class VKPublisher:
    """
    Публикатор постов в ВКонтакте.
    """
    
    def __init__(self, vk_api_key: str, group_id: int) -> None:
        """
        Инициализирует публикатор.
        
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
        
        logger.debug(f"VKPublisher инициализирован: group_id={self.group_id}")

    def _make_request(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Выполняет запрос к VK API с обработкой ошибок.
        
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
            if method == 'wall.post':
                # Для wall.post используем POST с данными в теле запроса (form-data)
                # VK API принимает POST с form-data, что позволяет избежать ошибки 414
                response = self.session.post(
                    url,
                    data=params,
                    headers={'Content-Type': 'application/x-www-form-urlencoded'},
                    timeout=DEFAULT_TIMEOUT
                )
            else:
                response = self.session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
            
            response.raise_for_status()
            data: Dict[str, Any] = response.json()
            
            if 'error' in data:
                error_msg = data['error'].get('error_msg', 'Unknown error')
                error_code = data['error'].get('error_code', 0)
                logger.error(f"Ошибка VK API: {error_msg} (код: {error_code})")
                raise VKAPIError(f"VK API error {error_code}: {error_msg}")
            
            return data
            
        except requests.exceptions.Timeout as e:
            logger.error(f"Таймаут при запросе к VK API: {e}")
            raise NetworkError(f"Таймаут запроса к VK API: {e}") from e
        except requests.exceptions.RequestException as e:
            logger.error(f"Сетевая ошибка при запросе к VK API: {e}")
            raise NetworkError(f"Сетевая ошибка: {e}") from e
        except Exception as e:
            logger.error(f"Неожиданная ошибка при запросе к VK API: {e}", exc_info=True)
            raise VKAPIError(f"Неожиданная ошибка: {e}") from e

    def upload_photo(self, image_url: str) -> str:
        """
        Загружает изображение на сервер ВКонтакте.
        
        Args:
            image_url: URL изображения для загрузки
            
        Returns:
            str: Строка attachment в формате 'photo{owner_id}_{photo_id}'
            
        Raises:
            ValidationError: Если URL невалиден
            VKAPIError: При ошибках VK API
            NetworkError: При сетевых ошибках
        """
        if not image_url or len(image_url.strip()) == 0:
            raise ValidationError("image_url не может быть пустым")
        
        image_url = image_url.strip()
        logger.info(f"Загрузка изображения: {image_url[:100]}...")
        
        try:
            # Получаем URL для загрузки
            upload_url_response = self._make_request('photos.getWallUploadServer', {
                'group_id': self.group_id
            })
            
            upload_url: str = upload_url_response['response']['upload_url']
            logger.debug("Получен URL для загрузки изображения")
            
            # Загружаем изображение
            logger.debug("Загрузка изображения на сервер VK...")
            image_data = self.session.get(image_url, timeout=DEFAULT_TIMEOUT).content
            
            upload_response = self.session.post(
                upload_url,
                files={'photo': ('image.jpg', image_data)},
                timeout=DEFAULT_TIMEOUT
            ).json()
            
            if 'error' in upload_response:
                raise VKAPIError(f"Ошибка загрузки изображения: {upload_response['error']}")
            
            # Сохраняем фото
            save_response = self._make_request('photos.saveWallPhoto', {
                'group_id': self.group_id,
                'photo': upload_response['photo'],
                'server': upload_response['server'],
                'hash': upload_response['hash']
            })
            
            photo_data = save_response['response'][0]
            photo_id: int = photo_data['id']
            owner_id: int = photo_data['owner_id']
            
            attachment = f'photo{owner_id}_{photo_id}'
            logger.info(f"Изображение успешно загружено: {attachment}")
            return attachment
            
        except (VKAPIError, NetworkError, ValidationError):
            raise
        except Exception as e:
            logger.error(f"Неожиданная ошибка при загрузке изображения: {e}", exc_info=True)
            raise VKAPIError(f"Ошибка загрузки изображения: {e}") from e

    def publish_post(self, content: str, image_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Публикует пост в сообщество ВКонтакте.
        
        Args:
            content: Текст поста
            image_url: URL изображения (опционально)
            
        Returns:
            dict: Ответ API с информацией о публикации
            
        Raises:
            ValidationError: Если контент пустой
            VKAPIError: При ошибках VK API
        """
        if not content or len(content.strip()) == 0:
            raise ValidationError("content не может быть пустым")
        
        content = content.strip()
        
        # Валидация и ограничение длины текста (максимум VK_MAX_POST_LENGTH символов для избежания ошибки 414)
        original_length = len(content)
        
        if original_length > VK_MAX_POST_LENGTH:
            logger.warning(
                f"Текст поста превышает максимальную длину ({original_length} > {VK_MAX_POST_LENGTH} символов). "
                f"Текст будет обрезан до {VK_MAX_POST_LENGTH} символов."
            )
            # Обрезаем текст до максимальной длины, стараясь не обрывать на середине предложения
            content = content[:VK_MAX_POST_LENGTH]
            # Пытаемся найти последнюю точку, восклицательный или вопросительный знак
            last_sentence_end = max(
                content.rfind('.'),
                content.rfind('!'),
                content.rfind('?')
            )
            if last_sentence_end > VK_MAX_POST_LENGTH * 0.8:  # Если нашли в последних 20% текста
                content = content[:last_sentence_end + 1]
            else:
                # Если не нашли, просто обрезаем и добавляем многоточие
                content = content.rstrip() + "..."
        
        logger.info(
            f"Публикация поста: длина текста={len(content)} символов "
            f"{f'(обрезан с {original_length})' if original_length > VK_MAX_POST_LENGTH else ''}, "
            f"есть изображение={image_url is not None}"
        )
        
        params: Dict[str, Any] = {
            'from_group': 1,
            'owner_id': f'-{self.group_id}',
            'message': content
        }
        
        if image_url:
            try:
                attachment = self.upload_photo(image_url)
                params['attachments'] = attachment
            except Exception as e:
                logger.warning(f"Не удалось загрузить изображение, публикуем без него: {e}")
                # Продолжаем публикацию без изображения
        
        try:
            response = self._make_request('wall.post', params)
            post_id = response.get('response', {}).get('post_id', 'N/A')
            logger.info(f"Пост успешно опубликован: post_id={post_id}")
            return response
        except (VKAPIError, NetworkError):
            raise
        except Exception as e:
            logger.error(f"Неожиданная ошибка при публикации поста: {e}", exc_info=True)
            raise VKAPIError(f"Ошибка публикации поста: {e}") from e


