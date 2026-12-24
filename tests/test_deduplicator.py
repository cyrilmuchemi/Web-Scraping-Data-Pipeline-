from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from scraper_pipeline.deduplicator import ProductDeduplicator


def test_ac01_empty_list_returns_two_empty_lists() -> None:
    deduplicator = ProductDeduplicator()

    unique_cat, dup_cat = deduplicator.deduplicate_catalogue_products([])
    unique_det, dup_det = deduplicator.deduplicate_product_details([])

    assert unique_cat == []
    assert dup_cat == []
    assert unique_det == []
    assert dup_det == []


def test_ac02_and_ac06_unique_catalogue_products_retained_in_order() -> None:
    deduplicator = ProductDeduplicator()
    products = [
        {"title": "Book 1", "product_url": "https://example.com/b1"},
        {"title": "Book 2", "product_url": "https://example.com/b2"},
        {"title": "Book 3", "product_url": "https://example.com/b3"},
    ]

    unique, duplicates = deduplicator.deduplicate_catalogue_products(products)

    assert [p["title"] for p in unique] == ["Book 1", "Book 2", "Book 3"]
    assert duplicates == []


def test_ac03_ac04_ac05_and_ac17_catalogue_duplicates_keep_first_and_order() -> None:
    deduplicator = ProductDeduplicator()
    products = [
        {"title": "Book A", "product_url": "https://example.com/book-a"},
        {"title": "Book B", "product_url": "https://example.com/book-b"},
        {"title": "Book A Again", "product_url": "https://example.com/book-a"},
        {"title": "Book C", "product_url": "https://example.com/book-c"},
        {"title": "Book B Again", "product_url": "https://example.com/book-b"},
    ]

    unique, duplicates = deduplicator.deduplicate_catalogue_products(products)

    assert unique == [
        {"title": "Book A", "product_url": "https://example.com/book-a"},
        {"title": "Book B", "product_url": "https://example.com/book-b"},
        {"title": "Book C", "product_url": "https://example.com/book-c"},
    ]
    assert duplicates == [
        {"title": "Book A Again", "product_url": "https://example.com/book-a"},
        {"title": "Book B Again", "product_url": "https://example.com/book-b"},
    ]


def test_ac07_ac08_and_ac10_detail_upc_duplicates_case_and_whitespace_insensitive() -> None:
    deduplicator = ProductDeduplicator()
    products = [
        {"title": "First", "upc": "  ABC123 "},
        {"title": "Second", "upc": "abc123"},
        {"title": "Third", "upc": "AbC123"},
        {"title": "Unique", "upc": "XYZ999"},
    ]

    unique, duplicates = deduplicator.deduplicate_product_details(products)

    assert [p["title"] for p in unique] == ["First", "Unique"]
    assert [p["title"] for p in duplicates] == ["Second", "Third"]


def test_ac09_and_ac10_catalogue_url_comparison_ignores_case_and_whitespace() -> None:
    deduplicator = ProductDeduplicator()
    products = [
        {"title": "Original", "product_url": "  HTTPS://Books.ToScrape.COM/Book-1  "},
        {"title": "Duplicate", "product_url": "https://books.toscrape.com/book-1"},
    ]

    unique, duplicates = deduplicator.deduplicate_catalogue_products(products)

    assert [p["title"] for p in unique] == ["Original"]
    assert [p["title"] for p in duplicates] == ["Duplicate"]


@pytest.mark.parametrize(
    "identifiers",
    [
        [None, None, None],
        ["", "", "   "],
        [None, "", "  \t\n  "],
    ],
)
def test_ac11_ac12_ac13_missing_and_empty_identifiers_are_all_retained(
    identifiers: list[str | None],
) -> None:
    deduplicator = ProductDeduplicator()
    records = [{"title": f"Book {i}", "upc": ident} for i, ident in enumerate(identifiers)]

    unique, duplicates = deduplicator.deduplicate_product_details(records)

    assert len(unique) == len(records)
    assert duplicates == []


def test_ac14_original_dictionaries_and_input_list_not_mutated() -> None:
    deduplicator = ProductDeduplicator()
    original = [
        {"title": "Book A", "product_url": "  HTTPS://EXAMPLE.COM/A  "},
        {"title": "Book A Dup", "product_url": "https://example.com/a"},
    ]
    snapshot = deepcopy(original)

    unique, duplicates = deduplicator.deduplicate_catalogue_products(original)

    assert original == snapshot
    assert unique[0]["product_url"] == "  HTTPS://EXAMPLE.COM/A  "
    assert duplicates[0]["product_url"] == "https://example.com/a"


@pytest.mark.parametrize("bad_input", [None, "not-a-list", {"product_url": "a"}, 42, ("a",)])
def test_ac15_non_list_input_raises_type_error(bad_input: Any) -> None:
    deduplicator = ProductDeduplicator()

    with pytest.raises(TypeError):
        deduplicator.deduplicate_catalogue_products(bad_input)  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        deduplicator.deduplicate_product_details(bad_input)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad_items",
    [
        [{"product_url": "https://example.com/a"}, "not-a-dict"],
        [123],
        [None],
    ],
)
def test_ac16_list_containing_non_dict_raises_type_error(bad_items: list[Any]) -> None:
    deduplicator = ProductDeduplicator()

    with pytest.raises(TypeError):
        deduplicator.deduplicate_catalogue_products(bad_items)  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        deduplicator.deduplicate_product_details(bad_items)  # type: ignore[arg-type]