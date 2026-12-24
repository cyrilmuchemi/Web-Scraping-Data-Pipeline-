from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
from typing import Any

import pytest

from scraper_pipeline.validator import ProductValidator


def _valid_catalogue_record() -> dict[str, Any]:
    return {
        "title": "A Light in the Attic",
        "product_url": "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
        "price": Decimal("51.77"),
        "in_stock": True,
        "rating": 3,
        "image_url": "https://books.toscrape.com/media/cache/example.jpg",
    }


def _valid_detail_record() -> dict[str, Any]:
    return {
        "title": "A Light in the Attic",
        "product_url": None,
        "price": Decimal("51.77"),
        "in_stock": True,
        "rating": 3,
        "image_url": "https://books.toscrape.com/media/cache/example.jpg",
        "description": "A beautiful book description.",
        "category": "Poetry",
        "upc": "a897fe39b1053632",
        "number_of_reviews": 0,
    }


def test_ac01_valid_catalogue_product_returns_empty_errors() -> None:
    validator = ProductValidator()
    assert validator.validate_catalogue_product(_valid_catalogue_record()) == []


def test_ac02_missing_catalogue_title_rejected() -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    del record["title"]

    errors = validator.validate_catalogue_product(record)
    assert any("title" in err for err in errors)


@pytest.mark.parametrize("bad_title", ["", "   ", "\t\n", None, 123, ["Book"]])
def test_ac03_empty_or_invalid_title_rejected(bad_title: Any) -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    record["title"] = bad_title

    errors = validator.validate_catalogue_product(record)
    assert any("title" in err for err in errors)


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        None,
        123,
        "not-a-url",
        "ftp://example.com/book.html",
        "javascript:alert(1)",
        "file:///etc/passwd",
        "https:///missing-host",
        "https://example.com/book .html",
        "https://example.com:abc/book.html",
        "https://example.com:70000/book.html",
    ],
)
def test_ac04_invalid_product_url_rejected(bad_url: Any) -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    record["product_url"] = bad_url

    errors = validator.validate_catalogue_product(record)
    assert any("product_url" in err for err in errors)


@pytest.mark.parametrize("bad_price", [None, "51.77", 51.77, True, "N/A", {}])
def test_ac05_missing_or_invalid_price_rejected(bad_price: Any) -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    if bad_price is None:
        del record["price"]
    else:
        record["price"] = bad_price

    errors = validator.validate_catalogue_product(record)
    assert any("price" in err for err in errors)


@pytest.mark.parametrize(
    "bad_decimal",
    [Decimal("-0.01"), Decimal("-10"), Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")],
)
def test_ac06_negative_nan_and_infinite_prices_rejected(bad_decimal: Decimal) -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    record["price"] = bad_decimal

    errors = validator.validate_catalogue_product(record)
    assert any("price" in err for err in errors)


@pytest.mark.parametrize("bad_stock", [None, "true", 1, 0])
def test_ac07_missing_or_non_boolean_availability_rejected(bad_stock: Any) -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    if bad_stock is None:
        del record["in_stock"]
    else:
        record["in_stock"] = bad_stock

    errors = validator.validate_catalogue_product(record)
    assert any("in_stock" in err for err in errors)


@pytest.mark.parametrize("rating", [1, 2, 3, 4, 5])
def test_ac08_valid_ratings_accepted(rating: int) -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    record["rating"] = rating

    assert validator.validate_catalogue_product(record) == []


@pytest.mark.parametrize("bad_rating", [0, 6, -1, True, False, "3", 3.5])
def test_ac09_invalid_ratings_including_booleans_rejected(bad_rating: Any) -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    record["rating"] = bad_rating

    errors = validator.validate_catalogue_product(record)
    assert any("rating" in err for err in errors)


def test_ac10_missing_optional_rating_accepted() -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    record["rating"] = None

    assert validator.validate_catalogue_product(record) == []


@pytest.mark.parametrize("bad_img", ["relative.jpg", "javascript:void(0)", "https://bad host/a.jpg", 42])
def test_ac11_invalid_optional_image_url_rejected(bad_img: Any) -> None:
    validator = ProductValidator()
    record = _valid_catalogue_record()
    record["image_url"] = bad_img

    errors = validator.validate_catalogue_product(record)
    assert any("image_url" in err for err in errors)


def test_ac12_valid_product_detail_returns_empty_errors() -> None:
    validator = ProductValidator()
    assert validator.validate_product_detail(_valid_detail_record()) == []


@pytest.mark.parametrize("missing_field", ["title", "price", "in_stock", "category", "upc", "number_of_reviews"])
def test_ac13_missing_required_detail_fields_rejected(missing_field: str) -> None:
    validator = ProductValidator()
    record = _valid_detail_record()
    del record[missing_field]

    errors = validator.validate_product_detail(record)
    assert any(missing_field in err for err in errors)


@pytest.mark.parametrize("bad_val", ["", "   ", None, 99])
def test_ac14_empty_category_and_upc_rejected(bad_val: Any) -> None:
    validator = ProductValidator()
    record = _valid_detail_record()
    record["category"] = bad_val
    record["upc"] = bad_val

    errors = validator.validate_product_detail(record)
    assert any("category" in err for err in errors)
    assert any("upc" in err for err in errors)


@pytest.mark.parametrize("bad_reviews", [-1, -100, True, False, "0", 1.5])
def test_ac15_negative_invalid_and_boolean_review_counts_rejected(bad_reviews: Any) -> None:
    validator = ProductValidator()
    record = _valid_detail_record()
    record["number_of_reviews"] = bad_reviews

    errors = validator.validate_product_detail(record)
    assert any("number_of_reviews" in err for err in errors)


def test_ac16_zero_reviews_accepted() -> None:
    validator = ProductValidator()
    record = _valid_detail_record()
    record["number_of_reviews"] = 0

    assert validator.validate_product_detail(record) == []


@pytest.mark.parametrize("desc", [None, "A valid description."])
def test_ac17_optional_description_accepted(desc: str | None) -> None:
    validator = ProductValidator()
    record = _valid_detail_record()
    record["description"] = desc

    assert validator.validate_product_detail(record) == []


@pytest.mark.parametrize("bad_desc", ["", "   ", 123, ["desc"]])
def test_ac18_invalid_description_values_rejected(bad_desc: Any) -> None:
    validator = ProductValidator()
    record = _valid_detail_record()
    record["description"] = bad_desc

    errors = validator.validate_product_detail(record)
    assert any("description" in err for err in errors)


def test_ac19_all_applicable_errors_collected() -> None:
    validator = ProductValidator()
    broken = {
        "title": "",
        "product_url": "ftp://invalid",
        "price": Decimal("-1.00"),
        "in_stock": "yes",
        "rating": True,
        "image_url": "not a url",
    }

    errors = validator.validate_catalogue_product(broken)
    for field in ("title", "product_url", "price", "in_stock", "rating", "image_url"):
        assert any(field in err for err in errors)


def test_ac20_original_input_dictionary_unchanged() -> None:
    validator = ProductValidator()
    original = _valid_detail_record()
    snapshot = deepcopy(original)

    validator.validate_product_detail(original)
    assert original == snapshot

    empty_input: dict[str, Any] = {}
    validator.validate_catalogue_product(empty_input)
    assert empty_input == {}