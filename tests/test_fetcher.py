import logging

import httpx
import pytest

from scraper_pipeline.config import get_settings
from scraper_pipeline.exceptions import FetchError
from scraper_pipeline.fetcher import HTTPFetcher


@pytest.fixture
def isolated_fetcher_settings(monkeypatch: pytest.MonkeyPatch):
    """Set isolated settings via env vars and clear get_settings() cache around each test."""
    get_settings.cache_clear()
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "7.5")
    monkeypatch.setenv("USER_AGENT", "CustomTestAgent/1.0")
    get_settings.cache_clear()

    yield

    get_settings.cache_clear()


def test_ac01_fetcher_initializes_successfully(isolated_fetcher_settings):
    fetcher = HTTPFetcher()
    try:
        assert isinstance(fetcher._client, httpx.Client)
        assert fetcher._closed is False
    finally:
        fetcher.close()


def test_ac02_configured_timeout_passed_to_httpx(isolated_fetcher_settings):
    fetcher = HTTPFetcher()
    try:
        assert fetcher._client.timeout.connect == 7.5
        assert fetcher._client.timeout.read == 7.5
    finally:
        fetcher.close()


def test_ac03_configured_user_agent_included(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    captured_headers: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(request.headers))
        return httpx.Response(200, text="<html>ok</html>", request=request)

    fetcher = HTTPFetcher()
    monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(handler))
    try:
        response = fetcher.get("https://books.toscrape.com/")
        assert response.status_code == 200
        assert captured_headers.get("user-agent") == "CustomTestAgent/1.0"
    finally:
        fetcher.close()


def test_ac04_successful_get_returns_response(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html><body>Catalog</body></html>", request=request)

    with HTTPFetcher() as fetcher:
        monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(handler))
        response = fetcher.get("https://books.toscrape.com/")

    assert isinstance(response, httpx.Response)
    assert response.status_code == 200
    assert "Catalog" in response.text


@pytest.mark.parametrize("status_code", [403, 404, 500])
def test_ac05_http_status_errors_raise_fetch_error(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch, status_code: int
):
    url = f"https://books.toscrape.com/status-{status_code}"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, text="Error body", request=request)

    with HTTPFetcher() as fetcher:
        monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(handler))
        with pytest.raises(FetchError) as exc_info:
            fetcher.get(url)

    assert exc_info.value.url == url
    assert exc_info.value.status_code == status_code
    assert exc_info.value.error_type == "http_status"


def test_ac06_connection_errors_raise_fetch_error(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    url = "https://books.toscrape.com/unreachable"

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    with HTTPFetcher() as fetcher:
        monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(handler))
        with pytest.raises(FetchError) as exc_info:
            fetcher.get(url)

    assert exc_info.value.url == url
    assert exc_info.value.status_code is None
    assert exc_info.value.error_type == "connection"


def test_ac07_timeout_errors_raise_fetch_error(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    url = "https://books.toscrape.com/slow"

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Read timed out", request=request)

    with HTTPFetcher() as fetcher:
        monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(handler))
        with pytest.raises(FetchError) as exc_info:
            fetcher.get(url)

    assert exc_info.value.url == url
    assert exc_info.value.status_code is None
    assert exc_info.value.error_type == "timeout"


def test_ac08_client_closes_when_close_called_and_supports_repeated_close(isolated_fetcher_settings):
    fetcher = HTTPFetcher()
    assert fetcher._client.is_closed is False

    fetcher.close()
    assert fetcher._closed is True
    assert fetcher._client.is_closed is True

    # Calling close() again should be safe and idempotent
    fetcher.close()
    assert fetcher._closed is True
    assert fetcher._client.is_closed is True


def test_ac09_context_manager_closes_client_on_normal_and_error_exit(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch
):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="ok", request=request)

    with HTTPFetcher() as fetcher:
        monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(handler))
        resp = fetcher.get("https://books.toscrape.com/")
        assert resp.status_code == 200
        assert fetcher._client.is_closed is False

    assert fetcher._closed is True
    assert fetcher._client.is_closed is True

    with pytest.raises(RuntimeError, match="boom"):
        with HTTPFetcher() as err_fetcher:
            assert err_fetcher._client.is_closed is False
            raise RuntimeError("boom")

    assert err_fetcher._closed is True
    assert err_fetcher._client.is_closed is True


def test_ac10_fetching_events_are_logged(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.INFO, logger="scraper_pipeline.fetcher")

    def ok_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>ok</html>", request=request)

    with HTTPFetcher() as fetcher:
        monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(ok_handler))
        fetcher.get("https://books.toscrape.com/")

    messages = [rec.message for rec in caplog.records]
    assert any("Starting GET request" in m and "books.toscrape.com" in m for m in messages)
    assert any("successful response 200" in m for m in messages)

    caplog.clear()

    def fail_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Network unreachable", request=request)

    with HTTPFetcher() as fetcher:
        monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(fail_handler))
        with pytest.raises(FetchError):
            fetcher.get("https://books.toscrape.com/down")

    error_records = [rec for rec in caplog.records if rec.levelno >= logging.ERROR]
    assert len(error_records) >= 1
    assert any("Connection error" in rec.message for rec in error_records)


def test_unexpected_error_raises_fetch_error(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    url = "https://books.toscrape.com/unexpected"

    def handler(request: httpx.Request) -> httpx.Response:
        raise ValueError("Bad internal state")

    with HTTPFetcher() as fetcher:
        monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(handler))
        with pytest.raises(FetchError) as exc_info:
            fetcher.get(url)

    assert exc_info.value.url == url
    assert exc_info.value.error_type == "unexpected"