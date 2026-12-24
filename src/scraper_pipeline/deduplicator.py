from __future__ import annotations

from typing import Any


class ProductDeduplicator:
    """Deterministic, order-preserving deduplicator for product records."""

    def deduplicate_catalogue_products(
        self,
        products: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Deduplicate catalogue products by normalized ``product_url``."""
        return self._deduplicate_by_key(products, key_field="product_url")

    def deduplicate_product_details(
        self,
        products: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Deduplicate product detail records by normalized ``upc``."""
        return self._deduplicate_by_key(products, key_field="upc")

    def _deduplicate_by_key(
        self,
        products: list[dict[str, Any]],
        key_field: str,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        self._validate_input_list(products)

        seen_keys: set[str] = set()
        unique_products: list[dict[str, Any]] = []
        duplicate_products: list[dict[str, Any]] = []

        for product in products:
            normalized_key = self._normalize_identifier(product.get(key_field))
            if normalized_key is None:
                unique_products.append(product)
                continue

            if normalized_key in seen_keys:
                duplicate_products.append(product)
            else:
                seen_keys.add(normalized_key)
                unique_products.append(product)

        return unique_products, duplicate_products

    @staticmethod
    def _validate_input_list(products: Any) -> None:
        if not isinstance(products, list):
            raise TypeError(
                f"products must be a list of dictionaries, got {type(products).__name__}."
            )
        for index, item in enumerate(products):
            if not isinstance(item, dict):
                raise TypeError(
                    f"products[{index}] must be a dictionary, got {type(item).__name__}."
                )

    @staticmethod
    def _normalize_identifier(value: Any) -> str | None:
        if not isinstance(value, str):
            return None
        cleaned = value.strip().lower()
        return cleaned or None