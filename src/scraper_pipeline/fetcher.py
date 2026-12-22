from collections.abc import Callable
import logging
import time
from types import TracebackType
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

from scraper_pipeline.config import get_settings
from scraper_pipeline.exceptions import FetchError
from scraper_pipeline.logging_setup import LOGGER_NAME

logger = logging.getLogger(f"{LOGGER_NAME}.fetcher")

NextUrlExtractor = Callable[[httpx.Response], str | None]

DEFAULT_ACCEPT_HEADER = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"


def _is_retryable_status_code(status_code: int) -> bool:
    """Return True for HTTP 5xx server errors; 4xx client errors are never retried."""
    return 500 <= status_code < 600


def _normalize_url(url: str) -> str:
    """Normalize URL fragments and scheme/host casing for duplicate detection."""
    parts = urlsplit(url.strip())
    return urlunsplit(
        (
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path or "/",
            parts.query,
            "",
        )
    )


class HTTPFetcher:
    """Reusable HTTP client wrapper with retries, backoff, pacing, and pagination."""

    def __init__(self) -> None:
        settings = get_settings()
        self._max_retries = settings.max_retries
        self._retry_backoff_seconds = settings.retry_backoff_seconds
        self._request_delay_seconds = settings.request_delay_seconds
        self._max_pages = settings.max_pages

        timeout = httpx.Timeout(settings.request_timeout_seconds)
        headers = {
            "User-Agent": settings.user_agent,
            "Accept": DEFAULT_ACCEPT_HEADER,
        }
        self._client = httpx.Client(
            timeout=timeout,
            headers=headers,
            follow_redirects=True,
        )
        self._closed = False

    def _compute_backoff(self, retry_index: int) -> float:
        """Compute exponential backoff delay: d = b * (2 ** n)."""
        return self._retry_backoff_seconds * (2**retry_index)

    def _sleep_before_retry(self, retry_index: int, url: str, reason: str) -> None:
        delay = self._compute_backoff(retry_index)
        logger.warning(
            "Retry %d/%d for %s due to %s; sleeping %.2fs",
            retry_index + 1,
            self._max_retries,
            url,
            reason,
            delay,
        )
        time.sleep(delay)

    def _sleep_between_pages(self, next_url: str) -> None:
        """Pause between consecutive pagination requests without affecting retry backoff."""
        if self._request_delay_seconds > 0:
            logger.info(
                "Sleeping %.2fs before fetching next page %s",
                self._request_delay_seconds,
                next_url,
            )
            time.sleep(self._request_delay_seconds)

    def _resolve_page_limit(self, max_pages: int | None) -> int:
        """Resolve effective page limit without ever exceeding configured max_pages."""
        if max_pages is None:
            return self._max_pages
        if max_pages < 1:
            raise ValueError("max_pages must be at least 1")
        return min(max_pages, self._max_pages)

    def get(self, url: str) -> httpx.Response:
        """Send an HTTP GET request with retries on transient failures, or raise FetchError."""
        if self._closed:
            raise FetchError(
                f"Cannot send GET request on a closed HTTPFetcher for {url}",
                url=url,
                error_type="unexpected",
            )

        logger.info("Starting GET request to %s", url)
        total_attempts = self._max_retries + 1

        for attempt in range(total_attempts):
            try:
                response = self._client.get(url)
                response.raise_for_status()
            except httpx.TimeoutException as exc:
                if attempt < self._max_retries:
                    self._sleep_before_retry(attempt, url, "timeout")
                    continue
                logger.error(
                    "Request timed out for %s after %d attempts: %s",
                    url,
                    total_attempts,
                    exc,
                )
                raise FetchError(
                    f"Request timed out for {url} after {total_attempts} attempts: {exc}",
                    url=url,
                    error_type="timeout",
                ) from exc
            except httpx.ConnectError as exc:
                if attempt < self._max_retries:
                    self._sleep_before_retry(attempt, url, "connection error")
                    continue
                logger.error(
                    "Connection error for %s after %d attempts: %s",
                    url,
                    total_attempts,
                    exc,
                )
                raise FetchError(
                    f"Connection failed for {url} after {total_attempts} attempts: {exc}",
                    url=url,
                    error_type="connection",
                ) from exc
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                if _is_retryable_status_code(status_code) and attempt < self._max_retries:
                    self._sleep_before_retry(attempt, url, f"HTTP {status_code}")
                    continue
                logger.error(
                    "HTTP status error %s for %s after %d attempt(s): %s",
                    status_code,
                    url,
                    attempt + 1,
                    exc,
                )
                raise FetchError(
                    f"HTTP status {status_code} for {url}: {exc}",
                    url=url,
                    status_code=status_code,
                    error_type="http_status",
                ) from exc
            except httpx.RequestError as exc:
                logger.error("Request error for %s: %s", url, exc)
                raise FetchError(
                    f"Request failed for {url}: {exc}",
                    url=url,
                    error_type="unexpected",
                ) from exc
            except Exception as exc:
                logger.error("Unexpected error during GET request to %s: %s", url, exc)
                raise FetchError(
                    f"Unexpected error fetching {url}: {exc}",
                    url=url,
                    error_type="unexpected",
                ) from exc

            logger.info("Received successful response %s from %s", response.status_code, url)
            return response

        raise FetchError(f"Exhausted retries for {url}", url=url, error_type="unexpected")

    def fetch_pages(
        self,
        start_url: str,
        next_url_extractor: NextUrlExtractor,
        max_pages: int | None = None,
    ) -> list[httpx.Response]:
        """Fetch paginated responses starting from start_url using next_url_extractor."""
        page_limit = self._resolve_page_limit(max_pages)
        responses: list[httpx.Response] = []
        visited: set[str] = set()
        current_url: str | None = start_url

        while current_url is not None and len(responses) < page_limit:
            normalized_current = _normalize_url(current_url)
            if normalized_current in visited:
                logger.warning("Duplicate pagination URL detected; stopping: %s", current_url)
                break

            if responses:
                self._sleep_between_pages(current_url)

            page_number = len(responses) + 1
            logger.info("Fetching page %d/%d: %s", page_number, page_limit, current_url)

            response = self.get(current_url)
            visited.add(normalized_current)

            final_url = str(response.url) if response.url else ""
            if final_url:
                visited.add(_normalize_url(final_url))

            responses.append(response)

            if len(responses) >= page_limit:
                logger.info("Reached maximum page limit (%d); stopping pagination", page_limit)
                break

            raw_next = next_url_extractor(response)
            if not raw_next:
                logger.info("No next page link found after %s; stopping pagination", current_url)
                break

            base_url = final_url or current_url
            resolved_next = urljoin(base_url, raw_next.strip())
            if _normalize_url(resolved_next) in visited:
                logger.warning(
                    "Duplicate pagination URL detected; stopping before refetching: %s",
                    resolved_next,
                )
                break

            current_url = resolved_next

        return responses

    def close(self) -> None:
        """Close the underlying HTTPX client if not already closed."""
        if not self._closed:
            self._client.close()
            self._closed = True

    def __enter__(self) -> "HTTPFetcher":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()