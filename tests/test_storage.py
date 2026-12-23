from decimal import Decimal

import pytest

from brain_parser.parsing import ProductData
from brain_parser.storage import save_product
from parser_app.models import Product, ProductImage

pytestmark = pytest.mark.django_db


def make_data(**changes):
    values = {
        "name": "ExamplePhone X",
        "product_url": "https://example.com/p1",
        "sku": "TEST-0001",
        "price_regular": Decimal("12345.00"),
        "images": ["https://example.com/1.jpg", "https://example.com/2.jpg"],
        "characteristics": {"Колір": "Синій"},
    }
    return ProductData(**(values | changes))


def test_saves_product_with_images():
    product = save_product(make_data())

    product.refresh_from_db()
    assert product.price_regular == Decimal("12345.00")
    assert product.characteristics == {"Колір": "Синій"}
    assert [image.position for image in product.images.all()] == [0, 1]


def test_second_save_updates_instead_of_duplicating():
    save_product(make_data())
    save_product(make_data(price_regular=Decimal("999"), images=["https://example.com/3.jpg"]))

    assert Product.objects.get().price_regular == Decimal("999")
    assert [image.url for image in ProductImage.objects.all()] == ["https://example.com/3.jpg"]


def test_missing_values_stay_empty():
    product = save_product(make_data(price_regular=None, rating_count=None))

    product.refresh_from_db()
    assert product.price_regular is None
    assert product.rating_count is None
    assert product.brand == ""


def test_name_is_the_key_when_there_is_no_sku():
    assert save_product(make_data(sku=None)).sku == "ExamplePhone X"
