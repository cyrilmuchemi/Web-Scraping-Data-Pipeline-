from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from scraper_pipeline.transformer import ProductTransformer

BASE_URL = "https://books.toscrape.com/catalogue/"


@pytest.mark.parametrize(
    ("raw_title", "expected"),
    [
        ("  A Light   in the Attic  ", "A Light in the Attic"),
        ("Single", "Single"),
        ("   ", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_title(raw_title: str | None, expected: str | None) -> None:
    transformer = ProductTransformer()
    record = {"title": raw_title}
    result = transformer.transform_catalogue_product(record, BASE_URL)
    assert result["title"] == expected


@pytest.mark.parametrize(
    ("raw_price", "expected"),
    [
        ("£51.77", Decimal("51.77")),
        ("£0.50", Decimal("0.50")),
        (" £100.00 ", Decimal("100.00")),
        ("£0.00", Decimal("0.00")),
        ("N/A", None),
        ("", None),
        ("   ", None),
        ("£-5.00", None),
        ("NaN", None),
        (None, None),
    ],
)
def test_parse_price_decimal(raw_price: str | None, expected: Decimal | None) -> None:
    transformer = ProductTransformer()
    result = transformer.transform_catalogue_product({"price": raw_price}, BASE_URL)
    assert result["price"] == expected
    if result["price"] is not None:
        assert isinstance(result["price"], Decimal)


@pytest.mark.parametrize(
    ("raw_availability", "expected"),
    [
        ("In stock (22 available)", True),
        ("In stock", True),
        ("  in   stock  ", True),
        ("Out of stock", False),
        ("Out of stock (0 available)", False),
        ("Unknown status", None),
        ("Stocking soon", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_availability(raw_availability: str | None, expected: bool | None) -> None:
    transformer = ProductTransformer()
    result = transformer.transform_catalogue_product(
        {"availability": raw_availability},
        BASE_URL,
    )
    assert result["in_stock"] is expected


@pytest.mark.parametrize(
    ("raw_url", "base_url", "expected"),
    [
        (
            "a-light-in-the-attic_1000/index.html",
            "https://books.toscrape.com/catalogue/",
            "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
        ),
        (
            "https://cdn.example.com/book.html",
            "https://books.toscrape.com/catalogue/",
            "https://cdn.example.com/book.html",
        ),
        ("", "https://books.toscrape.com/catalogue/", None),
        (None, "https://books.toscrape.com/catalogue/", None),
        ("javascript:alert(1)", "https://books.toscrape.com/catalogue/", None),
        ("file:///etc/passwd", "https://books.toscrape.com/catalogue/", None),
    ],
)
def test_product_url_resolution_and_scheme_filtering(
    raw_url: str | None,
    base_url: str,
    expected: str | None,
) -> None:
    transformer = ProductTransformer()
    result = transformer.transform_catalogue_product({"product_url": raw_url}, base_url)
    assert result["product_url"] == expected


def test_image_url_resolution() -> None:
    transformer = ProductTransformer()
    result = transformer.transform_catalogue_product(
        {"image_url": "../../media/cache/example.jpg"},
        "https://books.toscrape.com/catalogue/book/index.html",
    )
    assert result["image_url"] == "https://books.toscrape.com/media/cache/example.jpg"


@pytest.mark.parametrize(
    ("raw_rating", "expected"),
    [
        (1, 1),
        (3, 3),
        (5, 5),
        (0, None),
        (6, None),
        (-1, None),
        ("Four", None),
        (True, None),
        (None, None),
    ],
)
def test_normalize_rating(raw_rating: Any, expected: int | None) -> None:
    transformer = ProductTransformer()
    result = transformer.transform_catalogue_product({"rating": raw_rating}, BASE_URL)
    assert result["rating"] == expected


def test_transform_catalogue_product_schema_and_immutability() -> None:
    transformer = ProductTransformer()
    original = {
        "title": "  A Light   in the Attic  ",
        "product_url": "a-light-in-the-attic_1000/index.html",
        "price": "£51.77",
        "availability": "In stock (22 available)",
        "rating": 3,
        "image_url": "../media/cache/thumb.jpg",
    }
    snapshot = dict(original)

    transformed = transformer.transform_catalogue_product(original, BASE_URL)

    assert original == snapshot
    assert set(transformed.keys()) == {
        "title",
        "product_url",
        "price",
        "in_stock",
        "rating",
        "image_url",
    }
    assert transformed["price"] == Decimal("51.77")
    assert transformed["in_stock"] is True
    assert transformed["rating"] == 3
    assert (
        transformed["product_url"]
        == "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"
    )
    assert transformed["image_url"] == "https://books.toscrape.com/media/cache/thumb.jpg"


def test_transform_product_detail_schema_and_immutability() -> None:
    transformer = ProductTransformer()
    original = {
        "title": "  Tipping   the Velvet ",
        "price": "£53.74",
        "availability": "In stock (20 available)",
        "rating": 1,
        "description": "  A novel   about  a girl. ",
        "category": "  Historical Fiction ",
        "upc": "  90fa61229261140a  ",
        "number_of_reviews": 0,
        "image_url": "../../media/cache/tipping.jpg",
    }
    snapshot = dict(original)

    transformed = transformer.transform_product_detail(original, BASE_URL)

    assert original == snapshot
    assert set(transformed.keys()) == {
        "title",
        "product_url",
        "price",
        "in_stock",
        "rating",
        "image_url",
        "description",
        "category",
        "upc",
        "number_of_reviews",
    }
    assert transformed["product_url"] is None
    assert transformed["title"] == "Tipping the Velvet"
    assert transformed["price"] == Decimal("53.74")
    assert transformed["in_stock"] is True
    assert transformed["rating"] == 1
    assert transformed["description"] == "A novel about a girl."
    assert transformed["category"] == "Historical Fiction"
    assert transformed["upc"] == "90fa61229261140a"
    assert transformed["number_of_reviews"] == 0
    assert transformed["image_url"] == "https://books.toscrape.com/media/cache/tipping.jpg"


@pytest.mark.parametrize("bad_reviews", ["N/A", "", -3, True, "3.5"])
def test_transform_product_detail_invalid_review_count_is_none(bad_reviews: Any) -> None:
    transformer = ProductTransformer()
    result = transformer.transform_product_detail(
        {"title": "Book", "number_of_reviews": bad_reviews},
        BASE_URL,
    )
    assert result["number_of_reviews"] is None


def test_transform_product_detail_missing_optional_fields() -> None:
    transformer = ProductTransformer()
    result = transformer.transform_product_detail({}, BASE_URL)

    assert result == {
        "title": None,
        "product_url": None,
        "price": None,
        "in_stock": None,
        "rating": None,
        "image_url": None,
        "description": None,
        "category": None,
        "upc": None,
        "number_of_reviews": None,
    }