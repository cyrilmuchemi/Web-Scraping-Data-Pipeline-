from typing import Literal

FetchFailureType = Literal["connection", "timeout", "http_status", "unexpected"]

class PipelineError(Exception):
    """Base exception for all data pipeline errors."""

class FetchError(PipelineError):
    """Raised when an HTTP request fails after retries or returns an invalid status."""

    def __init__(self, message: str, url: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.url = url
        self.status_code = status_code

class ParseError(PipelineError):
    """Raised when HTML structure cannot be parsed or yields unexpected empty results."""
    def __init__(self, message: str, url: str | None = None):
        super().__init__(message)
        self.url = url

class TransformError(PipelineError):
    """Raised when Pandas cleaning or normalization fails fatally."""

class StorageError(PipelineError):
    """Raised when database connection, transaction, or upsert operations fail."""

class FetchError(PipelineError):
    """Raised when an HTTP request fails due to network, timeout, status, or unexpected errors."""

    def __init__(
            self,
            message: str,
            url: str | None = None,
            status_code: int | None = None,
            error_type: FetchFailureType = "unexpected"
        ) -> None:
        super().__init__(message)
        self.url = url
        self.status_code = status_code
        self.error_type = error_type