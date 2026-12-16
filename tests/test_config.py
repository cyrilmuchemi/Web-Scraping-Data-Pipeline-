import pytest
from pydantic import ValidationError

from scraper_pipeline.config import Settings, get_settings


@pytest.fixture
def isolated_settings(monkeypatch: pytest.MonkeyPatch):
    """Build isolated Settings instances unaffected by local .env or host env vars."""
    for env_key in (
        "APP_ENV",
        "TARGET_BASE_URL",
        "MAX_PAGES",
        "REQUEST_TIMEOUT_SECONDS",
        "MAX_RETRIES",
        "RETRY_BACKOFF_SECONDS",
        "REQUEST_DELAY_SECONDS",
        "USER_AGENT",
        "DATABASE_URL",
        "LOG_LEVEL",
        "LOG_FILE",
        "SCHEDULE_INTERVAL_MINUTES",
    ):
        monkeypatch.delenv(env_key, raising=False)

    def _build(**kwargs) -> Settings:
        return Settings(_env_file=None, **kwargs)

    return _build


def test_default_configuration(isolated_settings):
    settings = isolated_settings()
    assert settings.app_env == "dev"
    assert settings.target_base_url == "https://books.toscrape.com/"
    assert settings.max_pages == 3
    assert settings.request_timeout_seconds == 10.0
    assert settings.max_retries == 3
    assert settings.retry_backoff_seconds == 1.0
    assert settings.request_delay_seconds == 0.5
    assert settings.log_level == "INFO"
    assert settings.schedule_interval_minutes == 60


def test_valid_custom_configuration(isolated_settings):
    settings = isolated_settings(
        app_env="prod",
        target_base_url="https://example.org/catalog/",
        max_pages=25,
        request_timeout_seconds=15.5,
        max_retries=5,
        retry_backoff_seconds=0.25,
        request_delay_seconds=0.0,
        log_level="WARNING",
        schedule_interval_minutes=30,
    )
    assert settings.app_env == "prod"
    assert settings.target_base_url == "https://example.org/catalog/"
    assert settings.max_pages == 25
    assert settings.request_timeout_seconds == 15.5
    assert settings.max_retries == 5
    assert settings.retry_backoff_seconds == 0.25
    assert settings.request_delay_seconds == 0.0
    assert settings.log_level == "WARNING"
    assert settings.schedule_interval_minutes == 30


@pytest.mark.parametrize("invalid_env", ["staging", "production", "DEV", ""])
def test_invalid_application_environment(isolated_settings, invalid_env: str):
    with pytest.raises(ValidationError):
        isolated_settings(app_env=invalid_env)


@pytest.mark.parametrize("invalid_url", ["ftp://example.com", "example.com", "file:///tmp/test"])
def test_invalid_url_scheme(isolated_settings, invalid_url: str):
    with pytest.raises(ValidationError):
        isolated_settings(target_base_url=invalid_url)


@pytest.mark.parametrize("no_host_url", ["https:///", "http://", "https:///path/only"])
def test_url_without_hostname_raises_validation_error(isolated_settings, no_host_url: str):
    with pytest.raises(ValidationError):
        isolated_settings(target_base_url=no_host_url)


@pytest.mark.parametrize("bad_port_url", ["https://example.com:abc/", "http://localhost:99999/test"])
def test_invalid_url_port_raises_validation_error(isolated_settings, bad_port_url: str):
    with pytest.raises(ValidationError):
        isolated_settings(target_base_url=bad_port_url)


def test_url_with_surrounding_whitespace_is_normalized(isolated_settings):
    settings = isolated_settings(target_base_url="   https://example.com/catalog   ")
    assert settings.target_base_url == "https://example.com/catalog/"


def test_url_without_trailing_slash_is_normalized(isolated_settings):
    settings = isolated_settings(target_base_url="https://example.com/books")
    assert settings.target_base_url == "https://example.com/books/"


def test_max_pages_zero_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(max_pages=0)


def test_max_pages_101_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(max_pages=101)


def test_max_retries_negative_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(max_retries=-1)


def test_max_retries_11_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(max_retries=11)


def test_retry_backoff_zero_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(retry_backoff_seconds=0)


def test_schedule_interval_zero_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(schedule_interval_minutes=0)


def test_timeout_of_zero_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(request_timeout_seconds=0)


def test_negative_timeout_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(request_timeout_seconds=-5.0)


def test_negative_request_delay_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(request_delay_seconds=-0.1)


def test_unsupported_log_level_raises_validation_error(isolated_settings):
    with pytest.raises(ValidationError):
        isolated_settings(log_level="TRACE")


def test_log_level_in_lowercase_normalized_to_uppercase(isolated_settings):
    settings = isolated_settings(log_level="debug")
    assert settings.log_level == "DEBUG"


def test_environment_variables_override_defaults(isolated_settings, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("MAX_PAGES", "5")
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "22.5")
    monkeypatch.setenv("TARGET_BASE_URL", "http://localhost:8000")
    monkeypatch.setenv("LOG_LEVEL", "error")

    settings = isolated_settings()
    assert settings.app_env == "prod"
    assert settings.max_pages == 5
    assert settings.request_timeout_seconds == 22.5
    assert settings.target_base_url == "http://localhost:8000/"
    assert settings.log_level == "ERROR"


def test_get_settings_caches_instance_and_cache_clear_resets(
    isolated_settings, monkeypatch: pytest.MonkeyPatch
):
    get_settings.cache_clear()
    try:
        monkeypatch.setenv("MAX_PAGES", "4")
        first = get_settings()
        second = get_settings()
        assert first is second
        assert first.max_pages == 4

        monkeypatch.setenv("MAX_PAGES", "8")
        still_cached = get_settings()
        assert still_cached is first
        assert still_cached.max_pages == 4

        get_settings.cache_clear()
        reloaded = get_settings()
        assert reloaded is not first
        assert reloaded.max_pages == 8
    finally:
        get_settings.cache_clear()