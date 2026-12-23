from decimal import Decimal

import pytest

from brain_parser.exceptions import NotAProductPageError
from brain_parser.parsing import normalize_price, parse_color_and_memory, parse_product
from tests.conftest import fixture_html

PRODUCT_URL = "https://brain.com.ua/ukr/example-p1.html"


@pytest.fixture
def parse(offline_page):
    def parse_fixture(name):
        with offline_page({"/ukr/example-p1.html": (200, fixture_html(name))}) as page:
            page.goto(PRODUCT_URL)
            return parse_product(page)

    return parse_fixture


def test_full_page(parse):
    data = parse("product_full.html")

    assert data.name == "ExamplePhone X 128GB Blue (TEST1)"
    assert data.sku == "TEST-0001"
    assert data.brand == "ExampleBrand"
    assert data.price_regular == Decimal("12345.00")
    assert data.price_sale is None
    assert data.color == "Синій"
    assert data.memory == "128 ГБ"
    assert data.screen_size == '6.1"'
    assert data.resolution == "2000x1000"
    assert data.rating_count == 7
    assert data.characteristics["Інтерфейси"] == "Wi-Fi"
    assert data.images == ["https://example.com/front.jpg", "https://example.com/back.jpg"]
    assert data.product_url == PRODUCT_URL
    assert data.missing_fields == []


def test_missing_fields_are_reported_not_invented(parse):
    data = parse("product_sparse.html")

    assert data.sku == "TEST-0002"
    assert data.color == "Gray"
    assert data.memory == "64GB"
    assert data.images == ["https://brain.com.ua/img/tab.jpg"]
    assert data.price_regular is None
    assert data.rating_count is None
    assert data.missing_fields == [
        "brand",
        "description",
        "price_regular",
        "rating_count",
        "screen_size",
        "resolution",
        "characteristics",
    ]


def test_page_without_product_is_an_error(parse):
    with pytest.raises(NotAProductPageError):
        parse("not_a_product.html")


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Phone 128GB Black (ABC1)", ("Black", "128GB")),
        ("Phone 1 TB Deep Blue", ("Deep Blue", "1 TB")),
        ("Phone 256GB", (None, "256GB")),
        ("Headphones White", (None, None)),
    ],
)
def test_color_and_memory_from_name(name, expected):
    assert parse_color_and_memory(name) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [("100.50", Decimal("100.50")), (99, Decimal(99)), (None, None), ("", None), ("NaN", None)],
)
def test_normalize_price(value, expected):
    assert normalize_price(value) == expected
