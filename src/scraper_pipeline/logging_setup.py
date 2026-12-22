import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from scraper_pipeline.config import get_settings

LOGGER_NAME = "scraper_pipeline"
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_LOG_BYTES = 5 * 1024 * 1024 
BACKUP_COUNT = 3


def _has_console_handler(logger: logging.Logger) -> bool:
    """Return True if logger already has a plain console StreamHandler attached."""
    return any(type(handler) is logging.StreamHandler for handler in logger.handlers)


def _has_rotating_file_handler(logger: logging.Logger, log_path: Path) -> bool:
    """Return True if logger already has a RotatingFileHandler targeting log_path."""
    resolved_target = log_path.resolve()
    for handler in logger.handlers:
        if isinstance(handler, RotatingFileHandler):
            try:
                if Path(handler.baseFilename).resolve() == resolved_target:
                    return True
            except OSError:
                continue
    return False


def setup_logging() -> None:
    """Configure console and rotating file logging for the scraper_pipeline logger."""
    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    log_path = Path(settings.log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)

    if not _has_console_handler(logger):
        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    if not _has_rotating_file_handler(logger, log_path):
        file_handler = RotatingFileHandler(
            filename=log_path,
            maxBytes=MAX_LOG_BYTES,
            backupCount=BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    # Keep existing handler levels and formatters aligned when re-invoked
    for handler in logger.handlers:
        handler.setLevel(level)
        handler.setFormatter(formatter)