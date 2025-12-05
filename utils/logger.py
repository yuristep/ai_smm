"""
Модуль для настройки логирования.
"""
import logging
import sys
from pathlib import Path
from typing import Optional
from logging.handlers import RotatingFileHandler

from config.constants import LOG_FORMAT, LOG_DATE_FORMAT, LOG_MAX_BYTES, LOG_BACKUP_COUNT


def setup_logger(
    name: str,
    log_file: Optional[Path] = None,
    level: int = logging.INFO,
    console: bool = True
) -> logging.Logger:
    """
    Настраивает и возвращает logger.
    
    Args:
        name: Имя logger'а
        log_file: Путь к файлу логов (опционально)
        level: Уровень логирования
        console: Выводить ли логи в консоль
        
    Returns:
        logging.Logger: Настроенный logger
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Удаляем существующие handlers, чтобы избежать дублирования
    logger.handlers.clear()
    
    # Форматтер
    formatter = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)
    
    # Консольный handler
    if console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    # Файловый handler с ротацией
    if log_file:
        # Создаем директорию для логов, если её нет
        log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding='utf-8'
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Получает существующий logger или создает новый.
    
    Args:
        name: Имя logger'а
        
    Returns:
        logging.Logger: Logger
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        # Если logger еще не настроен, настраиваем его
        return setup_logger(name)
    return logger

