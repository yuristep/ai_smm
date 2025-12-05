"""
Утилиты для обработки повторных попыток при ошибках OpenAI API.
"""
import time
from typing import Callable, TypeVar, Optional
from openai import APIError, RateLimitError, BadRequestError

from utils.logger import get_logger
from config.constants import (
    OPENAI_MAX_RETRIES,
    OPENAI_RETRY_DELAY_BASE,
    OPENAI_RETRY_DELAY_MAX,
    OPENAI_RATE_LIMIT_DELAY,
    OPENAI_BILLING_LIMIT_DELAY
)

logger = get_logger(__name__)

T = TypeVar('T')


def is_rate_limit_error(error: APIError) -> bool:
    """
    Проверяет, является ли ошибка ошибкой лимита запросов (429).
    
    Args:
        error: Ошибка OpenAI API
        
    Returns:
        bool: True если это ошибка 429
    """
    if isinstance(error, RateLimitError):
        return True
    
    # Проверяем по коду ошибки
    if hasattr(error, 'status_code') and error.status_code == 429:
        return True
    
    # Проверяем по сообщению
    error_str = str(error).lower()
    if '429' in error_str or 'rate limit' in error_str or 'quota' in error_str:
        return True
    
    return False


def is_billing_limit_error(error: APIError) -> bool:
    """
    Проверяет, является ли ошибка ошибкой лимита биллинга (400 billing_hard_limit_reached).
    
    Args:
        error: Ошибка OpenAI API
        
    Returns:
        bool: True если это ошибка billing limit
    """
    if isinstance(error, BadRequestError):
        error_str = str(error).lower()
        if 'billing' in error_str and 'limit' in error_str:
            return True
    
    # Проверяем по коду ошибки и сообщению
    if hasattr(error, 'status_code') and error.status_code == 400:
        error_str = str(error).lower()
        if 'billing' in error_str and 'limit' in error_str:
            return True
    
    return False


def retry_openai_call(
    func: Callable[[], T],
    operation_name: str = "OpenAI API call",
    max_retries: Optional[int] = None,
    base_delay: Optional[float] = None,
    max_delay: Optional[float] = None
) -> T:
    """
    Выполняет функцию с повторными попытками при ошибках OpenAI API.
    
    Обрабатывает:
    - 429 (Rate Limit): задержка OPENAI_RATE_LIMIT_DELAY
    - 400 (Billing Limit): задержка OPENAI_BILLING_LIMIT_DELAY
    - Другие ошибки: экспоненциальная задержка
    
    Args:
        func: Функция для выполнения
        operation_name: Название операции для логирования
        max_retries: Максимальное количество попыток (по умолчанию OPENAI_MAX_RETRIES)
        base_delay: Базовая задержка (по умолчанию OPENAI_RETRY_DELAY_BASE)
        max_delay: Максимальная задержка (по умолчанию OPENAI_RETRY_DELAY_MAX)
        
    Returns:
        Результат выполнения функции
        
    Raises:
        APIError: Если все попытки исчерпаны
    """
    if max_retries is None:
        max_retries = OPENAI_MAX_RETRIES
    if base_delay is None:
        base_delay = OPENAI_RETRY_DELAY_BASE
    if max_delay is None:
        max_delay = OPENAI_RETRY_DELAY_MAX
    
    last_error: Optional[APIError] = None
    
    for attempt in range(max_retries + 1):
        try:
            return func()
            
        except APIError as e:
            last_error = e
            
            # Если это последняя попытка, пробрасываем ошибку
            if attempt >= max_retries:
                logger.error(
                    f"{operation_name}: все попытки исчерпаны ({max_retries + 1}). "
                    f"Последняя ошибка: {e}"
                )
                raise
            
            # Определяем тип ошибки и задержку
            if is_rate_limit_error(e):
                delay = OPENAI_RATE_LIMIT_DELAY
                error_type = "429 (Rate Limit)"
            elif is_billing_limit_error(e):
                delay = OPENAI_BILLING_LIMIT_DELAY
                error_type = "400 (Billing Limit)"
            else:
                # Экспоненциальная задержка для других ошибок
                delay = min(base_delay * (2 ** attempt), max_delay)
                error_type = f"{getattr(e, 'status_code', 'Unknown')}"
            
            logger.warning(
                f"{operation_name}: ошибка {error_type} (попытка {attempt + 1}/{max_retries + 1}). "
                f"Повтор через {delay}с. Ошибка: {e}"
            )
            
            time.sleep(delay)
            
        except Exception as e:
            # Для не-API ошибок не делаем retry
            logger.error(f"{operation_name}: неожиданная ошибка: {e}")
            raise
    
    # Этот код не должен выполняться, но на всякий случай
    if last_error:
        raise last_error
    raise RuntimeError(f"{operation_name}: все попытки исчерпаны без ошибки")

