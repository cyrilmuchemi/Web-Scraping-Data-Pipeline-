from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urljoin, urlsplit

ALLOWED_URL_SCHEMES: frozenset[str] = frozenset({"http", "https"})
MIN_RATING = 1
MAX_RATING = 5


class ProductTransformer:
    """Normalize parsed product dictionaries into consistent domain records."""

    def transform_catalogue_product(
        self,
        product: dict[str, Any],
        base_url: str,
    ) -> dict[str, Any]:
        """Transform a catalogue card dictionary into the normalized schema."""
        source = dict(product)
        resolved_base = self._normalize_base_url(base_url)

        return {
            "title": self._normalize_whitespace(source.get("title")),
            "product_url": self._resolve_url(source.get("product_url"), resolved_base),
            "price": self._parse_price(source.get("price")),
            "in_stock": self._normalize_availability(source.get("availability")),
            "rating": self._normalize_rating(source.get("rating")),
            "image_url": self._resolve_url(source.get("image_url"), resolved_base),
        }

    def transform_product_detail(
        self,
        product: dict[str, Any],
        base_url: str,
    ) -> dict[str, Any]:
        """Transform a product detail dictionary into the normalized schema."""
        source = dict(product)
        resolved_base = self._normalize_base_url(base_url)

        return {
            "title": self._normalize_whitespace(source.get("title")),
            "product_url": None,
            "price": self._parse_price(source.get("price")),
            "in_stock": self._normalize_availability(source.get("availability")),
            "rating": self._normalize_rating(source.get("rating")),
            "image_url": self._resolve_url(source.get("image_url"), resolved_base),
            "description": self._normalize_whitespace(source.get("description")),
            "category": self._normalize_whitespace(source.get("category")),
            "upc": self._normalize_upc(source.get("upc")),
            "number_of_reviews": self._normalize_review_count(source.get("number_of_reviews")),
        }

    @staticmethod
    def _normalize_whitespace(value: Any) -> str | None:
        if not isinstance(value, str):
            return None
        cleaned = " ".join(value.split())
        return cleaned or None

    @classmethod
    def _normalize_upc(cls, value: Any) -> str | None:
        if not isinstance(value, str):
            return None
        cleaned = value.strip()
        return cleaned or None

    @staticmethod
    def _parse_price(value: Any) -> Decimal | None:
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return None
        if not isinstance(value, str):
            return None

        cleaned = value.strip().removeprefix("£").strip()
        if not cleaned:
            return None

        try:
            amount = Decimal(cleaned)
        except InvalidOperation:
            return None

        if not amount.is_finite() or amount < Decimal("0"):
            return None
        return amount

    @classmethod
    def _normalize_availability(cls, value: Any) -> bool | None:
        cleaned = cls._normalize_whitespace(value)
        if cleaned is None:
            return None

        lowered = cleaned.lower()
        if lowered == "in stock" or lowered.startswith("in stock "):
            return True
        if lowered == "out of stock" or lowered.startswith("out of stock "):
            return False
        return None

    @staticmethod
    def _normalize_rating(value: Any) -> int | None:
        if isinstance(value, bool) or not isinstance(value, int):
            return None
        if MIN_RATING <= value <= MAX_RATING:
            return value
        return None

    @staticmethod
    def _normalize_review_count(value: Any) -> int | None:
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value if value >= 0 else None
        if isinstance(value, str):
            cleaned = value.strip().replace(",", "")
            if cleaned.isdigit():
                return int(cleaned)
        return None

    @staticmethod
    def _normalize_base_url(base_url: str) -> str:
        if not isinstance(base_url, str):
            return ""
        return base_url.strip()

    @staticmethod
    def _resolve_url(raw_url: Any, base_url: str) -> str | None:
        if not isinstance(raw_url, str):
            return None
        cleaned = raw_url.strip()
        if not cleaned:
            return None

        # Reject explicit non-HTTP(S) schemes before joining.
        raw_parts = urlsplit(cleaned)
        if raw_parts.scheme and raw_parts.scheme.lower() not in ALLOWED_URL_SCHEMES:
            return None

        resolved = urljoin(base_url, cleaned) if base_url else cleaned
        parts = urlsplit(resolved)
        if parts.scheme.lower() not in ALLOWED_URL_SCHEMES or not parts.netloc:
            return None
        return resolved