"""Saving parsed products. Import only after ``django.setup()``."""

from django.db import transaction

from brain_parser.parsing import ProductData
from parser_app.models import Product, ProductImage


@transaction.atomic
def save_product(data: ProductData) -> Product:
    """Create or update a product by SKU (by name if the page had no SKU)."""
    product, _ = Product.objects.update_or_create(
        sku=data.sku or data.name[:64],
        defaults={
            "name": data.name,
            "color": data.color or "",
            "memory": data.memory or "",
            "brand": data.brand or "",
            "description": data.description or "",
            "price_regular": data.price_regular,
            "price_sale": data.price_sale,
            "currency": data.currency,
            "product_url": data.product_url,
            "rating_count": data.rating_count,
            "screen_size": data.screen_size or "",
            "resolution": data.resolution or "",
            "characteristics": data.characteristics,
            "raw_data": data.raw_data,
        },
    )
    product.images.all().delete()
    ProductImage.objects.bulk_create(
        ProductImage(product=product, url=url, position=position)
        for position, url in enumerate(data.images)
    )
    return product
