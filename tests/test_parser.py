from __future__ import annotations

from pathlib import Path

from bs4 import BeautifulSoup

from scraper_pipeline.parser import ProductParser

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


def test_parse_catalogue_page_1_extracts_all_3_products() -> None:
    parser = ProductParser()
    html = _load_fixture("catalogue_page_1.html")

    products = parser.parse_catalogue_page(html)

    assert len(products) == 3
    assert set(products[0].keys()) == {
        "title",
        "product_url",
        "price",
        "availability",
        "rating",
        "image_url",
    }


def test_parse_catalogue_page_2_extracts_all_2_products() -> None:
    parser = ProductParser()
    html = _load_fixture("catalogue_page_2.html")

    products = parser.parse_catalogue_page(html)

    assert len(products) == 2


def test_extract_product_fields_happy_path() -> None:
    parser = ProductParser()
    soup = BeautifulSoup(_load_fixture("catalogue_page_1.html"), "html.parser")
    card = soup.select_one("article.product_pod")

    product = parser.parse_product_card(card)

    assert isinstance(product["title"], str) and product["title"]
    assert "..." not in product["title"]
    assert product["price"] is not None and product["price"].startswith("£")
    assert product["availability"] == "In stock"
    assert isinstance(product["rating"], int) and 1 <= product["rating"] <= 5
    assert product["product_url"] is not None and product["product_url"].endswith("index.html")
    assert product["image_url"] is not None and product["image_url"].strip()


def test_rating_conversion_order_independent_and_unrecognized() -> None:
    parser = ProductParser()

    for word, expected in [
        ("One", 1),
        ("Two", 2),
        ("Three", 3),
        ("Four", 4),
        ("Five", 5),
    ]:
        html = (
            f'<article class="product_pod">'
            f'<p class="foo star-rating {word} bar"></p>'
            f"</article>"
        )
        card = BeautifulSoup(html, "html.parser").select_one("article.product_pod")
        assert parser.parse_product_card(card)["rating"] == expected

    unknown_html = '<article class="product_pod"><p class="star-rating Zero"></p></article>'
    unknown_card = BeautifulSoup(unknown_html, "html.parser").select_one("article.product_pod")
    assert parser.parse_product_card(unknown_card)["rating"] is None


def test_missing_fields_return_none_without_crashing() -> None:
    parser = ProductParser()
    soup = BeautifulSoup(_load_fixture("malformed_catalogue.html"), "html.parser")
    cards = soup.select("article.product_pod")
    assert cards

    malformed_product = parser.parse_product_card(cards[0])
    assert malformed_product["title"] is None
    assert malformed_product["price"] is None
    assert malformed_product["availability"] is None
    assert malformed_product["rating"] is None
    assert malformed_product["image_url"] is None
    assert malformed_product["product_url"] is None


def test_ignores_elements_outside_product_card() -> None:
    parser = ProductParser()
    html = """
    <html>
      <body>
        <div class="outside">
          <h3><a href="outside.html" title="Outside Book">Outside</a></h3>
          <p class="price_color">£99.99</p>
          <p class="instock availability">In stock</p>
          <p class="star-rating Five"></p>
          <div class="image_container"><img src="outside.jpg" /></div>
        </div>
        <article class="product_pod">
          <h3><a href="inside.html" title="Inside Book">Inside</a></h3>
        </article>
      </body>
    </html>
    """
    products = parser.parse_catalogue_page(html)

    assert len(products) == 1
    assert products[0]["title"] == "Inside Book"
    assert products[0]["price"] is None
    assert products[0]["rating"] is None


def test_extract_next_page_url_present_and_absent() -> None:
    parser = ProductParser()
    page_1_html = _load_fixture("catalogue_page_1.html")
    next_url = parser.extract_next_page_url(page_1_html)
    assert next_url is not None
    assert "page-2.html" in next_url

    no_next_html = '<html><body><ul class="pager"><li class="current">Page 2 of 2</li></ul></body></html>'
    assert parser.extract_next_page_url(no_next_html) is None


def test_empty_catalogue_returns_empty_list() -> None:
    parser = ProductParser()

    assert parser.parse_catalogue_page("") == []
    assert parser.parse_catalogue_page("<html><body><p>No books</p></body></html>") == []
    assert parser.extract_next_page_url("") is None

def test_parse_product_detail_all_nine_fields() -> None:
    parser = ProductParser()
    html = _load_fixture("product_detail.html")

    detail = parser.parse_product_detail(html)

    assert set(detail.keys()) == {
        "title",
        "price",
        "availability",
        "rating",
        "description",
        "category",
        "upc",
        "number_of_reviews",
        "image_url",
    }
    assert detail["title"] is not None and detail["title"].strip()
    assert detail["price"] is not None and detail["price"].startswith("£")
    assert detail["availability"] is not None and "stock" in detail["availability"].lower()
    assert isinstance(detail["rating"], int) and 1 <= detail["rating"] <= 5
    assert detail["description"] is not None and detail["description"].strip()
    assert detail["category"] == "Fiction"
    assert detail["upc"] is not None and detail["upc"].strip()
    assert isinstance(detail["number_of_reviews"], int) and detail["number_of_reviews"] >= 0
    assert detail["image_url"] is not None and detail["image_url"].strip()


def test_parse_product_detail_missing_description_category_upc_and_image() -> None:
    parser = ProductParser()
    html = """
    <html>
      <body>
        <ul class="breadcrumb">
          <li><a href="#">Home</a></li>
          <li><a href="#">Books</a></li>
          <li class="active">Book Without Category Link</li>
        </ul>
        <div class="product_main">
          <h1>Minimal Book</h1>
          <p class="price_color">£12.50</p>
          <p class="instock availability">In stock</p>
          <p class="star-rating Four"></p>
        </div>
        <table class="table-striped">
          <tr><th>Availability</th><td>In stock (1 available)</td></tr>
          <tr><th>Number of reviews</th><td>7</td></tr>
        </table>
      </body>
    </html>
    """
    detail = parser.parse_product_detail(html)

    assert detail["title"] == "Minimal Book"
    assert detail["price"] == "£12.50"
    assert detail["rating"] == 4
    assert detail["description"] is None
    assert detail["category"] is None
    assert detail["upc"] is None
    assert detail["number_of_reviews"] == 7
    assert detail["image_url"] is None


def test_parse_product_detail_invalid_review_count_returns_none() -> None:
    parser = ProductParser()
    html = """
    <html>
      <body>
        <div class="product_main"><h1>Book</h1></div>
        <table class="table-striped">
          <tr><th>UPC</th><td>abc123</td></tr>
          <tr><th>Number of reviews</th><td>N/A</td></tr>
        </table>
      </body>
    </html>
    """
    detail = parser.parse_product_detail(html)

    assert detail["upc"] == "abc123"
    assert detail["number_of_reviews"] is None

def test_parse_product_detail_empty_and_malformed_html() -> None:
    parser = ProductParser()

    empty_detail = parser.parse_product_detail("")
    assert all(value is None for value in empty_detail.values())

    malformed_detail = parser.parse_product_detail("<html><body><div class='product_main'><p>broken")
    assert malformed_detail["title"] is None
    assert malformed_detail["number_of_reviews"] is None