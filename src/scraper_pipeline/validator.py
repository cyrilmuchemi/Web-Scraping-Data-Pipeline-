from __future__ import annotations

from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit

ALLOWED_HTTP_SCHEMES: frozenset[str] = frozenset({"http", "https"})
MIN_RATING = 1
MAX_RATING = 5


class ProductValidator:
    """Validate transformed catalogue and product detail records before persistence."""

    def validate_catalogue_product(self, product: dict[str, Any]) -> list[str]:
        """Validate a transformed catalogue product record and return all errors."""
        errors: list[str] = []

        self._validate_required_non_empty_str(product, "title", errors)
        self._validate_required_url(product, "product_url", errors)
        self._validate_price(product, errors)
        self._validate_required_bool(product, "in_stock", errors)
        self._validate_optional_rating(product, errors)
        self._validate_optional_url(product, "image_url", errors)

        return errors

    def validate_product_detail(self, product: dict[str, Any]) -> list[str]:
        """Validate a transformed product detail record and return all errors."""
        errors: list[str] = []

        self._validate_required_non_empty_str(product, "title", errors)
        self._validate_price(product, errors)
        self._validate_required_bool(product, "in_stock", errors)
        self._validate_optional_rating(product, errors)
        self._validate_optional_url(product, "image_url", errors)
        self._validate_optional_non_empty_str(product, "description", errors)
        self._validate_required_non_empty_str(product, "category", errors)
        self._validate_required_non_empty_str(product, "upc", errors)
        self._validate_review_count(product, errors)

        return errors

    def _is_valid_http_url(self, value: str) -> bool:
        """Return True if value is a valid HTTP/HTTPS URL with host and valid port."""
        if not value or any(ch.isspace() for ch in value):
            return False

        try:
            parts = urlsplit(value)
            port = parts.port
        except ValueError:
            return False

        if parts.scheme.lower() not in ALLOWED_HTTP_SCHEMES:
            return False
        if not parts.hostname:
            return False
        if port is not None and not (1 <= port <= 65535):
            return False
        return True

    @staticmethod
    def _validate_required_non_empty_str(
        product: dict[str, Any],
        field: str,
        errors: list[str],
    ) -> None:
        if field not in product:
            errors.append(f"{field}: required field is missing")
            return
        value = product[field]
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field}: must be a non-empty string")

    @staticmethod
    def _validate_optional_non_empty_str(
        product: dict[str, Any],
        field: str,
        errors: list[str],
    ) -> None:
        if field not in product or product[field] is None:
            return
        value = product[field]
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field}: must be a non-empty string")

    def _validate_required_url(
        self,
        product: dict[str, Any],
        field: str,
        errors: list[str],
    ) -> None:
        if field not in product:
            errors.append(f"{field}: required field is missing")
            return
        value = product[field]
        if not isinstance(value, str) or not self._is_valid_http_url(value):
            errors.append(f"{field}: must be a valid HTTP or HTTPS URL")

    def _validate_optional_url(
        self,
        product: dict[str, Any],
        field: str,
        errors: list[str],
    ) -> None:
        if field not in product or product[field] is None:
            return
        value = product[field]
        if not isinstance(value, str) or not self._is_valid_http_url(value):
            errors.append(f"{field}: must be a valid HTTP or HTTPS URL")

    @staticmethod
    def _validate_price(product: dict[str, Any], errors: list[str]) -> None:
        if "price" not in product:
            errors.append("price: required field is missing")
            return
        value = product["price"]
        if not isinstance(value, Decimal) or not value.is_finite() or value < Decimal("0"):
            errors.append("price: must be a finite, non-negative Decimal")

    @staticmethod
    def _validate_required_bool(
        product: dict[str, Any],
        field: str,
        errors: list[str],
    ) -> None:
        if field not in product:
            errors.append(f"{field}: required field is missing")
            return
        if not isinstance(product[field], bool):
            errors.append(f"{field}: must be a boolean")

    @staticmethod
    def _validate_optional_rating(product: dict[str, Any], errors: list[str]) -> None:
        if "rating" not in product or product["rating"] is None:
            return
        value = product["rating"]
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append("rating: must be an integer between 1 and 5")
            return
        if not (MIN_RATING <= value <= MAX_RATING):
            errors.append("rating: must be an integer between 1 and 5")

    @staticmethod
    def _validate_review_count(product: dict[str, Any], errors: list[str]) -> None:
        if "number_of_reviews" not in product:
            errors.append("number_of_reviews: required field is missing")
            return
        value = product["number_of_reviews"]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            errors.append("number_of_reviews: must be a non-negative integer")