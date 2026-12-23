"""Extraction of product data from a loaded product page.

A field that is not found stays ``None`` (or empty) and is listed in ``missing_fields``.
A page without any product name raises ``NotAProductPageError``.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin

from playwright.sync_api import ElementHandle, Page

from brain_parser.exceptions import NotAProductPageError

logger = logging.getLogger(__name__)

JSON_LD = 'script[type="application/ld+json"]'
CHARACTERISTICS_BLOCKS = ("#br-pr-7", "#br-characteristics")
RATING_COUNT = "#fast-navigation-block-static div div a span"
GALLERY_IMAGES = ".product-gallery img, .product-card img"
SKU_NODE = "[data-product-sku], .product-code"

CHECKED_FIELDS = (
    "color",
    "memory",
    "brand",
    "description",
    "price_regular",
    "images",
    "sku",
    "rating_count",
    "screen_size",
    "resolution",
    "characteristics",
)


@dataclass
class ProductData:
    name: str
    product_url: str
    sku: str | None = None
    color: str | None = None
    memory: str | None = None
    brand: str | None = None
    description: str | None = None
    price_regular: Decimal | None = None
    price_sale: Decimal | None = None
    currency: str = "UAH"
    images: list[str] = field(default_factory=list)
    rating_count: int | None = None
    screen_size: str | None = None
    resolution: str | None = None
    characteristics: dict[str, str] = field(default_factory=dict)
    raw_data: dict = field(default_factory=dict)

    @property
    def missing_fields(self) -> list[str]:
        return [name for name in CHECKED_FIELDS if getattr(self, name) in (None, "", [], {})]


def _text(element: ElementHandle | None) -> str:
    return element.inner_text().strip() if element else ""


def parse_json_ld(page: Page) -> dict:
    """Return the first JSON-LD object of type Product, or an empty dict."""
    for script in page.query_selector_all(JSON_LD):
        try:
            data = json.loads(script.text_content() or "")
        except json.JSONDecodeError as error:
            logger.warning("Skipping invalid JSON-LD block: %s", error)
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get("@type") in ("Product", "product"):
                return item
    return {}


def parse_characteristics(page: Page) -> dict[str, str]:
    for selector in CHARACTERISTICS_BLOCKS:
        container = page.query_selector(selector)
        if container:
            break
    else:
        return {}

    characteristics = {}
    for row in container.query_selector_all("div"):
        key = _text(row.query_selector("span:nth-child(1)"))
        value = _text(row.query_selector("span:nth-child(2)"))
        if not value:
            links = (_text(link) for link in row.query_selector_all("a"))
            value = ", ".join(text for text in links if text)
        if key and value:
            characteristics[key] = value
    return characteristics


def parse_color_and_memory(name: str) -> tuple[str | None, str | None]:
    """Guess memory and color from a name like "... 128GB Black (CODE)"."""
    match = re.search(r"(\d+\s?(?:GB|TB|ГБ|ТБ))\b([^(,]*)", name, re.IGNORECASE)
    if not match:
        return None, None
    return match.group(2).strip() or None, match.group(1)


def normalize_price(value: object) -> Decimal | None:
    if value is None:
        return None
    try:
        price = Decimal(str(value).strip())
    except InvalidOperation:
        logger.warning("Unreadable price: %r", value)
        return None
    return price if price.is_finite() else None


def _find_by_key(characteristics: dict[str, str], *fragments: str) -> str | None:
    for key, value in characteristics.items():
        if any(fragment in key.lower() for fragment in fragments):
            return value
    return None


def _image_urls(page: Page, json_ld: dict) -> list[str]:
    images = json_ld.get("image") or []
    if isinstance(images, str):
        images = [images]
    if not images:
        nodes = page.query_selector_all(GALLERY_IMAGES)
        images = [node.get_attribute("src") for node in nodes]
    return [urljoin(page.url, url) for url in images if isinstance(url, str) and url]


def _sku(page: Page, json_ld: dict) -> str | None:
    if json_ld.get("sku"):
        return str(json_ld["sku"]).strip()
    node = page.query_selector(SKU_NODE)
    if not node:
        return None
    return (node.get_attribute("data-product-sku") or _text(node)).strip() or None


def parse_product(page: Page) -> ProductData:
    json_ld = parse_json_ld(page)
    characteristics = parse_characteristics(page)

    name = json_ld.get("name") or characteristics.get("Модель")
    if not name:
        raise NotAProductPageError(f"No product data found on {page.url}")

    guessed_color, guessed_memory = parse_color_and_memory(name)
    brand = json_ld.get("brand")
    offers = json_ld.get("offers")
    offers = offers if isinstance(offers, dict) else {}
    rating_text = _text(page.query_selector(RATING_COUNT))

    return ProductData(
        name=name,
        product_url=page.url,
        sku=_sku(page, json_ld),
        color=characteristics.get("Колір") or guessed_color,
        memory=characteristics.get("Вбудована пам'ять") or guessed_memory,
        brand=(brand.get("name") if isinstance(brand, dict) else None)
        or characteristics.get("Виробник"),
        description=json_ld.get("description"),
        price_regular=normalize_price(offers.get("price")),
        price_sale=normalize_price(offers.get("salePrice")),
        currency=offers.get("priceCurrency") or "UAH",
        images=_image_urls(page, json_ld),
        rating_count=int(rating_text) if rating_text.isdecimal() else None,
        screen_size=_find_by_key(characteristics, "діагональ", "диагональ"),
        resolution=_find_by_key(characteristics, "роздільна", "разрешение"),
        characteristics=characteristics,
        raw_data=json_ld,
    )
