from django.db import models


class Product(models.Model):
    sku = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    color = models.CharField(max_length=64, blank=True)
    memory = models.CharField(max_length=64, blank=True)
    brand = models.CharField(max_length=128, blank=True)
    description = models.TextField(blank=True)
    price_regular = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    price_sale = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=16, default="UAH")
    product_url = models.URLField(blank=True)
    rating_count = models.PositiveIntegerField(null=True, blank=True)
    screen_size = models.CharField(max_length=64, blank=True)
    resolution = models.CharField(max_length=64, blank=True)
    characteristics = models.JSONField(default=dict, blank=True)
    raw_data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.sku})"


class ProductImage(models.Model):
    product = models.ForeignKey(Product, related_name="images", on_delete=models.CASCADE)
    url = models.URLField()
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"Image for {self.product.sku} #{self.position}"
