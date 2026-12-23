from pathlib import Path

from bs4 import BeautifulSoup

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
DOCS_PATH = Path(__file__).resolve().parents[1] / "docs" / "html_structure.md"


def _load_soup(filename: str) -> BeautifulSoup:
    html = (FIXTURES_DIR / filename).read_text(encoding="utf-8")
    return BeautifulSoup(html, "html.parser")


def test_ac01_catalogue_page_1_exists_and_has_at_least_3_products():
    path = FIXTURES_DIR / "catalogue_page_1.html"
    assert path.is_file()

    soup = _load_soup("catalogue_page_1.html")
    cards = soup.select("article.product_pod")
    assert len(cards) >= 3

    for card in cards:
        link = card.select_one("h3 a")
        assert link is not None and link.get("title")
        assert link.get("href")
        assert card.select_one("p.price_color") is not None
        assert card.select_one("p.availability") is not None
        assert card.select_one("p.star-rating") is not None
        img = card.select_one("img")
        assert img is not None and img.get("src")

    next_link = soup.select_one("ul.pager li.next a")
    assert next_link is not None and next_link.get("href")


def test_ac02_catalogue_page_2_exists_and_has_at_least_2_products():
    path = FIXTURES_DIR / "catalogue_page_2.html"
    assert path.is_file()

    soup = _load_soup("catalogue_page_2.html")
    cards = soup.select("article.product_pod")
    assert len(cards) >= 2
    assert soup.select_one("ul.pager li.previous a") is not None
    assert soup.select_one("ul.pager li.next a") is None


def test_ac03_product_detail_fixture_contains_expected_fields():
    path = FIXTURES_DIR / "product_detail.html"
    assert path.is_file()

    soup = _load_soup("product_detail.html")
    assert soup.select_one(".product_main h1") is not None
    assert soup.select_one(".product_main p.price_color") is not None
    assert soup.select_one(".product_main p.availability") is not None
    assert soup.select_one(".product_main p.star-rating") is not None
    breadcrumb_text = " ".join(el.get_text(" ", strip=True) for el in soup.select("ul.breadcrumb li"))
    assert len(soup.select("ul.breadcrumb li")) >= 2
    assert "Fiction" in breadcrumb_text

    desc_heading = soup.select_one("#product_description")
    assert desc_heading is not None
    desc_para = desc_heading.find_next_sibling("p")
    assert desc_para is not None and desc_para.get_text(strip=True)

    detail_img = soup.select_one("article.product_page img")
    assert detail_img is not None
    assert (detail_img.get("src") or "").strip()


def test_ac04_malformed_catalogue_has_missing_and_broken_fields():
    path = FIXTURES_DIR / "malformed_catalogue.html"
    assert path.is_file()

    soup = _load_soup("malformed_catalogue.html")
    cards = soup.select("article.product_pod")
    assert len(cards) >= 2

    first_link = cards[0].select_one("h3 a")
    assert first_link is not None
    assert not first_link.get("title")
    assert cards[0].select_one("p.price_color") is None
    assert cards[0].select_one("p.availability") is None
    assert cards[0].select_one("p.star-rating") is None

    first_img = cards[0].select_one("img")
    assert first_img is not None and not first_img.get("src")


def test_ac05_to_ac13_html_structure_doc_covers_required_sections():
    assert DOCS_PATH.is_file()
    content = DOCS_PATH.read_text(encoding="utf-8")

    for heading in (
        "Catalogue Page Structure",
        "Product Card Structure",
        "Product Detail Page Structure",
        "Pagination Structure",
        "Field-to-HTML Mapping",
        "Potential Parsing Challenges",
    ):
        assert heading in content

    for token in ("product_pod", "price_color", "availability", "star-rating", "title", "href", "src", "next", "urljoin"):
        assert token in content