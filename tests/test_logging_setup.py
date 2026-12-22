import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest

from scraper_pipeline.config import get_settings
from scraper_pipeline.logging_setup import BACKUP_COUNT, LOGGER_NAME, MAX_LOG_BYTES, setup_logging


@pytest.fixture
def isolated_logging_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Isolate get_settings(), log directory, and scraper_pipeline logger handlers per test."""
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    get_settings.cache_clear()
    log_file = tmp_path / "nested" / "logs" / "pipeline.log"

    monkeypatch.setenv("LOG_LEVEL", "INFO")
    monkeypatch.setenv("LOG_FILE", str(log_file))
    get_settings.cache_clear()

    yield log_file

    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    get_settings.cache_clear()


def _console_handlers(logger: logging.Logger) -> list[logging.Handler]:
    return [h for h in logger.handlers if type(h) is logging.StreamHandler]


def _rotating_handlers(logger: logging.Logger) -> list[RotatingFileHandler]:
    return [h for h in logger.handlers if isinstance(h, RotatingFileHandler)]


def test_logger_configuration(isolated_logging_env: Path):
    setup_logging()
    logger = logging.getLogger(LOGGER_NAME)

    assert logger.name == LOGGER_NAME
    assert logger.propagate is False
    assert len(_console_handlers(logger)) == 1
    assert len(_rotating_handlers(logger)) == 1


def test_console_stream_handler_exists(isolated_logging_env: Path):
    setup_logging()
    logger = logging.getLogger(LOGGER_NAME)

    stream_handlers = _console_handlers(logger)
    assert len(stream_handlers) == 1
    assert isinstance(stream_handlers[0], logging.StreamHandler)


def test_rotating_file_handler_configured(isolated_logging_env: Path):
    setup_logging()
    logger = logging.getLogger(LOGGER_NAME)

    rotating_handlers = _rotating_handlers(logger)
    assert len(rotating_handlers) == 1

    handler = rotating_handlers[0]
    assert Path(handler.baseFilename) == isolated_logging_env
    assert handler.maxBytes == MAX_LOG_BYTES
    assert handler.backupCount == BACKUP_COUNT
    assert handler.encoding == "utf-8"


def test_log_level_configured_from_settings(monkeypatch: pytest.MonkeyPatch, isolated_logging_env: Path):
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    get_settings.cache_clear()

    setup_logging()
    logger = logging.getLogger(LOGGER_NAME)

    assert logger.level == logging.DEBUG
    for handler in logger.handlers:
        assert handler.level == logging.DEBUG


def test_log_directory_created_when_missing(isolated_logging_env: Path):
    assert not isolated_logging_env.parent.exists()

    setup_logging()

    assert isolated_logging_env.parent.exists()
    assert isolated_logging_env.parent.is_dir()


def test_log_output_written_to_file_with_expected_format(isolated_logging_env: Path):
    setup_logging()
    logger = logging.getLogger(LOGGER_NAME)

    logger.info("Pipeline started")
    for handler in logger.handlers:
        handler.flush()

    content = isolated_logging_env.read_text(encoding="utf-8")
    assert "| INFO     | scraper_pipeline | Pipeline started" in content


def test_repeated_setup_does_not_duplicate_handlers(isolated_logging_env: Path):
    setup_logging()
    setup_logging()
    setup_logging()

    logger = logging.getLogger(LOGGER_NAME)
    assert len(_console_handlers(logger)) == 1
    assert len(_rotating_handlers(logger)) == 1


def test_rotation_creates_backup_files_when_size_limit_reached(
    monkeypatch: pytest.MonkeyPatch, isolated_logging_env: Path
):
    monkeypatch.setattr("scraper_pipeline.logging_setup.MAX_LOG_BYTES", 120)
    monkeypatch.setattr("scraper_pipeline.logging_setup.BACKUP_COUNT", 3)

    setup_logging()
    logger = logging.getLogger(LOGGER_NAME)

    for idx in range(25):
        logger.info("Entry %02d - repeating payload to trigger log rotation quickly", idx)

    for handler in logger.handlers:
        handler.flush()

    backup_1 = Path(f"{isolated_logging_env}.1")
    assert isolated_logging_env.exists()
    assert backup_1.exists()


def test_unicode_log_messages_written_in_utf8(isolated_logging_env: Path):
    setup_logging()
    logger = logging.getLogger(LOGGER_NAME)

    unicode_msg = "Price update: KES 1,450 • Beddings & curtains — café ✨"
    logger.info(unicode_msg)
    for handler in logger.handlers:
        handler.flush()

    written = isolated_logging_env.read_text(encoding="utf-8")
    assert unicode_msg in written