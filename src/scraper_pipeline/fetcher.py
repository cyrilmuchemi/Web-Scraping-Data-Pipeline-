import logging
from types import TracebackType

import httpx

from scraper_pipeline.config import get_settings
from scraper_pipeline.exceptions import FetchError
from scraper_pipeline.logging_setup import LOGGER_NAME

logger = logging.getLogger(f"{LOGGER_NAME}.fetcher")


class HTTPFetcher:
    """Reusable HTTP client wrapper around httpx.Client configured via application settings."""

    def __init__(self) -> None:
        settings = get_settings()
        timeout = httpx.Timeout(settings.request_timeout_seconds)
        headers = {
            "User-Agent": settings.user_agent,
        }
        self._client = httpx.Client(
            timeout=timeout,
            headers=headers,
            follow_redirects=True,
        )
        self._closed = False

    def get(self, url: str) -> httpx.Response:
        """Send an HTTP GET request to url and return the response, or raise FetchError."""
        if self._closed:
            raise FetchError(
                f"Cannot send GET request on a closed HTTPFetcher for {url}",
                url=url,
                error_type="unexpected",
            )

        logger.info("Starting GET request to %s", url)

        try:
            response = self._client.get(url)
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            logger.error("Request timed out for %s: %s", url, exc)
            raise FetchError(
                f"Request timed out for {url}: {exc}",
                url=url,
                error_type="timeout",
            ) from exc
        except httpx.ConnectError as exc:
            logger.error("Connection error for %s: %s", url, exc)
            raise FetchError(
                f"Connection failed for {url}: {exc}",
                url=url,
                error_type="connection",
            ) from exc
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            logger.error(
                "HTTP status error %s for %s: %s",
                status_code,
                url,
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