from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

RATING_MAP: dict[str, int] = {
    "One": 1,
    "Two": 2,
    "Three": 3,
    "Four": 4,
    "Five": 5,
}


class ProductParser:
    """Reusable BeautifulSoup parser for Books to Scrape catalogue and detail pages."""

    def __init__(self, parser_features: str = "html.parser") -> None:
        self._parser_features = parser_features

    def parse_catalogue_page(self, html: str) -> list[dict[str, Any]]:
        """Parse all product cards on a catalogue HTML page."""
        if not html or not html.strip():
            return []

        soup = BeautifulSoup(html, self._parser_features)
        cards = soup.select("article.product_pod")
        return [self.parse_product_card(card) for card in cards]

    def parse_product_card(self, card: Tag | None) -> dict[str, Any]:
        """Extract structured fields from a single product card element."""
        if card is None:
            return self._empty_catalogue_product()

        link = card.select_one("h3 > a")
        title = self._clean_attr(link, "title")
        product_url = self._clean_attr(link, "href")

        price = self._clean_text(card.select_one("p.price_color"))
        availability = self._clean_text(card.select_one("p.instock.availability"))
        rating = self._extract_rating(card.select_one("p.star-rating"))
        image_url = self._clean_attr(card.select_one(".image_container img"), "src")

        return {
            "title": title,
            "product_url": product_url,
            "price": price,
            "availability": availability,
            "rating": rating,
            "image_url": image_url,
        }

    def extract_next_page_url(self, html: str) -> str | None:
        """Extract the raw relative/absolute next-page URL from pagination."""
        if not html or not html.strip():
            return None

        soup = BeautifulSoup(html, self._parser_features)
        next_link = soup.select_one("ul.pager li.next a")
        return self._clean_attr(next_link, "href")

    def parse_product_detail(self, html: str) -> dict[str, Any]:
        """Extract detailed fields from an individual product detail HTML page."""
        if not html or not html.strip():
            return self._empty_product_detail()

        soup = BeautifulSoup(html, self._parser_features)
        product_main = soup.select_one(".product_main")

        title = self._clean_text(
            product_main.select_one("h1") if product_main is not None else soup.select_one("h1")
        )
        price = self._clean_text(
            product_main.select_one("p.price_color")
            if product_main is not None
            else soup.select_one("p.price_color")
        )
        availability = self._clean_text(
            product_main.select_one("p.instock.availability")
            if product_main is not None
            else soup.select_one("p.instock.availability")
        )
        rating = self._extract_rating(
            product_main.select_one("p.star-rating")
            if product_main is not None
            else soup.select_one("p.star-rating")
        )

        description = self._extract_description(soup)
        category = self._extract_category(soup)
        spec_rows = self._extract_spec_table(soup)

        upc = self._clean_str(spec_rows.get("upc"))
        number_of_reviews = self._parse_int(spec_rows.get("number of reviews"))
        image_url = self._clean_attr(soup.select_one(".item.active img"), "src")

        return {
            "title": title,
            "price": price,
            "availability": availability,
            "rating": rating,
            "description": description,
            "category": category,
            "upc": upc,
            "number_of_reviews": number_of_reviews,
            "image_url": image_url,
        }

    @staticmethod
    def _empty_catalogue_product() -> dict[str, Any]:
        return {
            "title": None,
            "product_url": None,
            "price": None,
            "availability": None,
            "rating": None,
            "image_url": None,
        }

    @staticmethod
    def _empty_product_detail() -> dict[str, Any]:
        return {
            "title": None,
            "price": None,
            "availability": None,
            "rating": None,
            "description": None,
            "category": None,
            "upc": None,
            "number_of_reviews": None,
            "image_url": None,
        }

    @staticmethod
    def _clean_str(value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None

    @classmethod
    def _clean_text(cls, element: Tag | None) -> str | None:
        if element is None:
            return None
        return cls._clean_str(element.get_text(" ", strip=True))

    @classmethod
    def _clean_attr(cls, element: Tag | None, attr: str) -> str | None:
        if element is None:
            return None
        value = element.get(attr)
        if not isinstance(value, str):
            return None
        return cls._clean_str(value)

    @staticmethod
    def _extract_rating(rating_el: Tag | None) -> int | None:
        if rating_el is None:
            return None
        classes = rating_el.get("class")
        if not isinstance(classes, list):
            return None
        for cls in classes:
            if isinstance(cls, str) and cls in RATING_MAP:
                return RATING_MAP[cls]
        return None

    @classmethod
    def _extract_description(cls, soup: BeautifulSoup) -> str | None:
        heading = soup.select_one("#product_description")
        if heading is None:
            return None
        sibling = heading.find_next_sibling("p")
        return cls._clean_text(sibling)

    @classmethod
    def _extract_category(cls, soup: BeautifulSoup) -> str | None:
        breadcrumb_links = soup.select("ul.breadcrumb li a")
        # Books to Scrape breadcrumbs: Home (0) -> Books (1) -> Category (2) -> Active book (li.active)
        if len(breadcrumb_links) >= 3:
            return cls._clean_text(breadcrumb_links[2])
        active_crumb = soup.select_one("ul.breadcrumb li.active")
        if active_crumb is not None and active_crumb.find("a") is None:
            return None
        return None

    @classmethod
    def _extract_spec_table(cls, soup: BeautifulSoup) -> dict[str, str]:
        specs: dict[str, str] = {}
        rows = soup.select("table.table-striped tr")
        for row in rows:
            header = row.find("th")
            value = row.find("td")
            if header is None or value is None:
                continue
            key = cls._clean_text(header)
            val = cls._clean_text(value)
            if key and val is not None:
                specs[key.lower()] = val
        return specs

    @classmethod
    def _parse_int(cls, raw_value: str | None) -> int | None:
        cleaned = cls._clean_str(raw_value)
        if cleaned is None:
            return None
        digits_only = cleaned.replace(",", "")
        if not digits_only.isdigit():
            return None
        return int(digits_only)