import logging
from unittest.mock import MagicMock

import httpx
import pytest

from scraper_pipeline.config import get_settings
from scraper_pipeline.exceptions import FetchError
from scraper_pipeline.fetcher import DEFAULT_ACCEPT_HEADER, HTTPFetcher


@pytest.fixture
def isolated_fetcher_settings(monkeypatch: pytest.MonkeyPatch):
    """Set isolated settings via env vars and clear get_settings() cache around each test."""

    def _apply(
        max_retries: int = 3,
        backoff: float = 1.0,
        timeout: float = 7.5,
        delay: float = 0.0,
        max_pages: int = 10,
        user_agent: str = "CustomTestAgent/1.0",
    ) -> None:
        get_settings.cache_clear()
        monkeypatch.setenv("MAX_RETRIES", str(max_retries))
        monkeypatch.setenv("RETRY_BACKOFF_SECONDS", str(backoff))
        monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", str(timeout))
        monkeypatch.setenv("REQUEST_DELAY_SECONDS", str(delay))
        monkeypatch.setenv("MAX_PAGES", str(max_pages))
        monkeypatch.setenv("USER_AGENT", user_agent)
        get_settings.cache_clear()

    _apply()
    yield _apply
    get_settings.cache_clear()


def _attach_transport(fetcher: HTTPFetcher, monkeypatch: pytest.MonkeyPatch, handler) -> None:
    monkeypatch.setattr(fetcher._client, "_transport", httpx.MockTransport(handler))


# --- Assignment 4 regression tests ---


def test_a4_ac01_fetcher_initializes_successfully(isolated_fetcher_settings):
    fetcher = HTTPFetcher()
    try:
        assert isinstance(fetcher._client, httpx.Client)
        assert fetcher._closed is False
    finally:
        fetcher.close()


def test_a4_ac02_configured_timeout_passed_to_httpx(isolated_fetcher_settings):
    fetcher = HTTPFetcher()
    try:
        assert fetcher._client.timeout.connect == 7.5
        assert fetcher._client.timeout.read == 7.5
    finally:
        fetcher.close()


def test_a4_ac03_configured_user_agent_and_accept_included(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch
):
    captured_headers: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_headers.append(dict(request.headers))
        return httpx.Response(200, text="<html>ok</html>", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        response = fetcher.get("https://books.toscrape.com/")

    assert response.status_code == 200
    assert captured_headers[0].get("user-agent") == "CustomTestAgent/1.0"
    assert captured_headers[0].get("accept") == DEFAULT_ACCEPT_HEADER


def test_a4_ac04_successful_get_returns_response(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    with HTTPFetcher() as fetcher:
        _attach_transport(
            fetcher,
            monkeypatch,
            lambda r: httpx.Response(200, text="<html><body>Catalog</body></html>", request=r),
        )
        response = fetcher.get("https://books.toscrape.com/")

    assert response.status_code == 200
    assert "Catalog" in response.text


@pytest.mark.parametrize("status_code", [403, 404, 500])
def test_a4_ac05_http_status_errors_raise_fetch_error(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch, status_code: int
):
    isolated_fetcher_settings(max_retries=0)
    url = f"https://books.toscrape.com/status-{status_code}"

    with HTTPFetcher() as fetcher:
        _attach_transport(
            fetcher,
            monkeypatch,
            lambda r: httpx.Response(status_code, text="Error body", request=r),
        )
        with pytest.raises(FetchError) as exc_info:
            fetcher.get(url)

    assert exc_info.value.url == url
    assert exc_info.value.status_code == status_code
    assert exc_info.value.error_type == "http_status"


def test_a4_ac06_connection_errors_raise_fetch_error(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=0)
    url = "https://books.toscrape.com/unreachable"

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        with pytest.raises(FetchError) as exc_info:
            fetcher.get(url)

    assert exc_info.value.url == url
    assert exc_info.value.error_type == "connection"
    assert isinstance(exc_info.value.__cause__, httpx.ConnectError)


def test_a4_ac07_timeout_errors_raise_fetch_error(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=0)
    url = "https://books.toscrape.com/slow"

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Read timed out", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        with pytest.raises(FetchError) as exc_info:
            fetcher.get(url)

    assert exc_info.value.url == url
    assert exc_info.value.error_type == "timeout"
    assert isinstance(exc_info.value.__cause__, httpx.ReadTimeout)


def test_a4_ac08_client_closes_and_repeated_close_safe(isolated_fetcher_settings):
    fetcher = HTTPFetcher()
    fetcher.close()
    assert fetcher._closed is True
    assert fetcher._client.is_closed is True
    fetcher.close()
    assert fetcher._closed is True


def test_a4_get_on_closed_client_raises_fetch_error(isolated_fetcher_settings):
    fetcher = HTTPFetcher()
    fetcher.close()
    with pytest.raises(FetchError) as exc_info:
        fetcher.get("https://books.toscrape.com/")
    assert exc_info.value.error_type == "unexpected"


def test_a4_ac09_context_manager_closes_on_normal_and_exception_exit(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch
):
    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, lambda r: httpx.Response(200, text="ok", request=r))
        assert fetcher.get("https://books.toscrape.com/").status_code == 200
    assert fetcher._closed is True
    assert fetcher._client.is_closed is True

    with pytest.raises(RuntimeError, match="boom"):
        with HTTPFetcher() as err_fetcher:
            raise RuntimeError("boom")
    assert err_fetcher._closed is True
    assert err_fetcher._client.is_closed is True


def test_a4_ac10_fetching_events_logged(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    isolated_fetcher_settings(max_retries=0)
    caplog.set_level(logging.INFO, logger="scraper_pipeline.fetcher")

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, lambda r: httpx.Response(200, text="ok", request=r))
        fetcher.get("https://books.toscrape.com/")

    assert any("Starting GET request" in rec.message for rec in caplog.records)
    assert any("successful response 200" in rec.message for rec in caplog.records)


def test_a4_unexpected_error_raises_fetch_error(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise ValueError("Bad internal state")

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        with pytest.raises(FetchError) as exc_info:
            fetcher.get("https://books.toscrape.com/unexpected")
    assert exc_info.value.error_type == "unexpected"
    assert isinstance(exc_info.value.__cause__, ValueError)


# --- Assignment 5 regression tests (AC-11 through AC-21) ---


def test_a5_ac11_first_request_succeeds_without_sleep(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    sleep_mock = MagicMock()
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleep_mock)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(200, text="ok", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        assert fetcher.get("https://books.toscrape.com/").status_code == 200
    assert attempts == 1
    sleep_mock.assert_not_called()


def test_a5_ac12_connection_fails_once_then_succeeds(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=2, backoff=0.5)
    sleeps: list[float] = []
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleeps.append)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectError("reset", request=request)
        return httpx.Response(200, text="ok", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        assert fetcher.get("https://books.toscrape.com/").status_code == 200
    assert attempts == 2
    assert sleeps == [0.5]


def test_a5_ac13_timeout_fails_once_then_succeeds(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=2, backoff=0.5)
    sleeps: list[float] = []
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleeps.append)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ReadTimeout("timeout", request=request)
        return httpx.Response(200, text="ok", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        assert fetcher.get("https://books.toscrape.com/").status_code == 200
    assert attempts == 2
    assert sleeps == [0.5]


def test_a5_ac14_503_fails_once_then_succeeds(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=2, backoff=1.0)
    sleeps: list[float] = []
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleeps.append)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503, text="busy", request=request)
        return httpx.Response(200, text="ok", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        assert fetcher.get("https://books.toscrape.com/").status_code == 200
    assert attempts == 2
    assert sleeps == [1.0]


def test_a5_ac15_404_not_retried(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    sleep_mock = MagicMock()
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleep_mock)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(404, text="missing", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        with pytest.raises(FetchError) as exc_info:
            fetcher.get("https://books.toscrape.com/missing")
    assert attempts == 1
    assert exc_info.value.status_code == 404
    sleep_mock.assert_not_called()


def test_a5_ac16_connection_exhausts_retries(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=2, backoff=0.25)
    sleeps: list[float] = []
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleeps.append)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError("down", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        with pytest.raises(FetchError) as exc_info:
            fetcher.get("https://books.toscrape.com/down")
    assert attempts == 3
    assert sleeps == [0.25, 0.5]
    assert exc_info.value.error_type == "connection"
    assert isinstance(exc_info.value.__cause__, httpx.ConnectError)


def test_a5_ac17_timeout_exhausts_retries(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=2, backoff=0.25)
    sleeps: list[float] = []
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleeps.append)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout("slow", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        with pytest.raises(FetchError) as exc_info:
            fetcher.get("https://books.toscrape.com/slow")
    assert attempts == 3
    assert sleeps == [0.25, 0.5]
    assert exc_info.value.error_type == "timeout"
    assert isinstance(exc_info.value.__cause__, httpx.ReadTimeout)


def test_a5_ac18_503_exhausts_retries(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=3, backoff=1.0)
    sleeps: list[float] = []
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleeps.append)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(503, text="busy", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        with pytest.raises(FetchError) as exc_info:
            fetcher.get("https://books.toscrape.com/busy")
    assert attempts == 4
    assert sleeps == [1.0, 2.0, 4.0]
    assert exc_info.value.status_code == 503
    assert isinstance(exc_info.value.__cause__, httpx.HTTPStatusError)


def test_a5_ac19_exponential_backoff_sequence(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=3, backoff=1.0)
    sleeps: list[float] = []
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleeps.append)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, lambda r: httpx.Response(502, request=r))
        with pytest.raises(FetchError):
            fetcher.get("https://books.toscrape.com/gateway")
    assert sleeps == [1.0, 2.0, 4.0]


def test_a5_ac20_max_retries_zero_single_attempt(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_retries=0, backoff=1.0)
    sleep_mock = MagicMock()
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleep_mock)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(500, text="err", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        with pytest.raises(FetchError):
            fetcher.get("https://books.toscrape.com/err")
    assert attempts == 1
    sleep_mock.assert_not_called()


def test_a5_ac21_retry_events_logged(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    isolated_fetcher_settings(max_retries=2, backoff=0.5)
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", lambda _: None)
    caplog.set_level(logging.WARNING, logger="scraper_pipeline.fetcher")
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(503, text="busy", request=request)
        return httpx.Response(200, text="ok", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        fetcher.get("https://books.toscrape.com/")

    retry_logs = [rec.message for rec in caplog.records if "Retry " in rec.message]
    assert len(retry_logs) == 2
    assert "sleeping 0.50s" in retry_logs[0]
    assert "sleeping 1.00s" in retry_logs[1]


# --- Assignment 6 acceptance tests ---


def test_a6_ac01_ac02_ac03_page_delays_applied_after_first_page(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch
):
    isolated_fetcher_settings(delay=2.0, max_pages=5)
    sleeps: list[float] = []
    requested_urls: list[str] = []
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleeps.append)

    pages = {
        "https://books.toscrape.com/": ("p1", "catalogue/page-2.html"),
        "https://books.toscrape.com/catalogue/page-2.html": ("p2", "page-3.html"),
        "https://books.toscrape.com/catalogue/page-3.html": ("p3", "page-4.html"),
        "https://books.toscrape.com/catalogue/page-4.html": ("p4", None),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        body, _ = pages[str(request.url)]
        return httpx.Response(200, text=body, request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        results = fetcher.fetch_pages(
            "https://books.toscrape.com/",
            lambda r: pages[str(r.url)][1],
        )

    assert [r.text for r in results] == ["p1", "p2", "p3", "p4"]
    assert requested_urls == list(pages.keys())
    assert sleeps == [2.0, 2.0, 2.0]


def test_a6_ac04_zero_request_delay_no_sleep(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(delay=0.0, max_pages=3)
    sleep_mock = MagicMock()
    monkeypatch.setattr("scraper_pipeline.fetcher.time.sleep", sleep_mock)

    def handler(request: httpx.Request) -> httpx.Response:
        nxt = "page-2.html" if str(request.url).endswith("/") else ""
        return httpx.Response(200, text=nxt, request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        pages = fetcher.fetch_pages("https://books.toscrape.com/", lambda r: r.text or None)

    assert len(pages) == 2
    sleep_mock.assert_not_called()


def test_a6_ac05_ac06_headers_consistent_across_requests_and_redirects(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch
):
    isolated_fetcher_settings(user_agent="HouseDoorBot/1.0", max_pages=3)
    seen_headers: list[tuple[str | None, str | None]] = []
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append((request.headers.get("user-agent"), request.headers.get("accept")))
        url = str(request.url)
        seen_urls.append(url)
        if url == "https://books.toscrape.com/":
            return httpx.Response(
                301,
                headers={"Location": "https://books.toscrape.com/catalogue/page-1.html"},
                request=request,
            )
        if url.endswith("page-1.html"):
            return httpx.Response(200, text="page-2.html", request=request)
        return httpx.Response(200, text="", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        pages = fetcher.fetch_pages("https://books.toscrape.com/", lambda r: r.text or None)

    assert len(pages) == 2
    assert seen_urls == [
        "https://books.toscrape.com/",
        "https://books.toscrape.com/catalogue/page-1.html",
        "https://books.toscrape.com/catalogue/page-2.html",
    ]
    expected_headers = ("HouseDoorBot/1.0", DEFAULT_ACCEPT_HEADER)
    assert seen_headers == [expected_headers, expected_headers, expected_headers]


def test_a6_redirect_target_recorded_in_visited_prevents_refetch(
    isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    isolated_fetcher_settings(max_pages=5)
    caplog.set_level(logging.WARNING, logger="scraper_pipeline.fetcher")
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        seen_urls.append(url)
        if url == "https://books.toscrape.com/":
            return httpx.Response(
                301,
                headers={"Location": "https://books.toscrape.com/catalogue/page-1.html"},
                request=request,
            )
        return httpx.Response(200, text="ok", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        pages = fetcher.fetch_pages(
            "https://books.toscrape.com/",
            lambda r: "/catalogue/page-1.html",
        )

    assert len(pages) == 1
    assert seen_urls == [
        "https://books.toscrape.com/",
        "https://books.toscrape.com/catalogue/page-1.html",
    ]
    assert any("Duplicate pagination URL" in rec.message for rec in caplog.records)


def test_a6_ac07_single_page_website(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, lambda r: httpx.Response(200, text="solo", request=r))
        pages = fetcher.fetch_pages("https://books.toscrape.com/", lambda r: None)
    assert [p.text for p in pages] == ["solo"]


def test_a6_ac08_two_page_website_in_order(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    def handler(request: httpx.Request) -> httpx.Response:
        body = "one" if str(request.url).endswith("/") else "two"
        return httpx.Response(200, text=body, request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        pages = fetcher.fetch_pages(
            "https://books.toscrape.com/",
            lambda r: "catalogue/page-2.html" if r.text == "one" else None,
        )
    assert [p.text for p in pages] == ["one", "two"]


def test_a6_ac09_multi_page_website(isolated_fetcher_settings, monkeypatch: pytest.MonkeyPatch):
    isolated_fetcher_settings(max_pages=5)
    order: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        order.append(url)
        if url.endswith("/"):
            return httpx.Response(200, text="catalogue/page-2.html", request=request)
        if url.endswith("page-2.html"):
            return httpx.Response(200, text="page-3.html", request=request)
        return httpx.Response(200, text="", request=request)

    with HTTPFetcher() as fetcher:
        _attach_transport(fetcher, monkeypatch, handler)
        pages = fetcher.fetch_pages("https://books.toscrape.com/", lambda r: r.text or None)

    assert len(pages) == 3
    assert order == [
        "https://books.toscrape.com/",
        "https://books.toscrape.com/catalogue/page-2.html",
        "https://books.toscrape.com/catalogue/page-3.html",
    ]