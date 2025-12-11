"""Playwright скрипт: пошук товару на brain.com.ua, збір даних і збереження в БД."""
from load_django import *
from parser_app.models import *
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

SEARCH_TERM = "Apple iPhone 15 128GB Black"
BASE_URL = "https://brain.com.ua/"


def _first_text(locator) -> str:
    try:
        return locator.inner_text().strip()
    except Exception:
        return ""


def parse_json_ld(page) -> Optional[Dict]:
    scripts = page.query_selector_all('script[type="application/ld+json"]')
    for script in scripts:
        try:
            data = json.loads(script.inner_text())
            if isinstance(data, dict) and data.get("@type") in {"Product", "product"}:
                return data
        except json.JSONDecodeError:
            continue
    return None


def parse_characteristics(page) -> Dict[str, str]:
    characteristics = {}

    # Основний блок характеристик на сторінці товару
    container = page.query_selector("#br-pr-7") or page.query_selector("#br-characteristics")
    if not container:
        return characteristics

    rows = container.query_selector_all("div")
    for row in rows:
        key_el = row.query_selector("span:nth-child(1)")
        val_el = row.query_selector("span:nth-child(2)")
        key = _first_text(key_el)
        value = _first_text(val_el)
        if not value:
            link_texts = [link.inner_text().strip() for link in row.query_selector_all("a")]
            value = ", ".join([t for t in link_texts if t])
        if key:
            characteristics[key] = value

    return characteristics


def parse_color_and_memory(name: str) -> (str, str):
    memory_match = re.search(r"(\d+\s?GB)", name, re.IGNORECASE)
    memory = memory_match.group(1) if memory_match else ""
    color_part = name.replace(memory, "").split()
    color = color_part[-1] if color_part else ""
    return color.strip(", "), memory.strip()


def normalize_price(value) -> Optional[Decimal]:
    try:
        return Decimal(str(value))
    except Exception:
        return None


def scrape_product_page(page) -> Dict:
    data = {
        "name": "",
        "color": "",
        "memory": "",
        "brand": "",
        "description": "",
        "price_regular": None,
        "price_sale": None,
        "currency": "UAH",
        "images": [],
        "sku": "",
        "product_url": page.url,
        "rating_count": 0,
        "screen_size": "",
        "resolution": "",
        "characteristics": {},
        "raw_data": {},
        "missing_fields": [],
    }

    missing: List[str] = []

    json_ld = parse_json_ld(page)
    if json_ld:
        data["raw_data"] = json_ld
        data["name"] = json_ld.get("name", data["name"])
        data["description"] = json_ld.get("description", "")
        data["sku"] = json_ld.get("sku", "")
        brand = json_ld.get("brand", {})
        if isinstance(brand, dict):
            data["brand"] = brand.get("name", "")
        offers = json_ld.get("offers", {}) if isinstance(json_ld, dict) else {}
        if isinstance(offers, dict):
            data["price_regular"] = normalize_price(offers.get("price"))
            data["price_sale"] = normalize_price(offers.get("salePrice"))
            data["currency"] = offers.get("priceCurrency", data["currency"])
        images = json_ld.get("image", [])
        if isinstance(images, list):
            data["images"] = images
    
    if data["name"]:
        color, memory = parse_color_and_memory(data["name"])
        data["color"] = color
        data["memory"] = memory

    rating_locator = page.query_selector("#fast-navigation-block-static div div a span")
    rating_text = _first_text(rating_locator)
    if rating_text.isdigit():
        data["rating_count"] = int(rating_text)

    characteristics = parse_characteristics(page)
    data["characteristics"] = characteristics

    # Перевага значенням з характеристик (українські підписи)
    if characteristics:
        data["color"] = characteristics.get("Колір", data["color"])
        data["memory"] = characteristics.get("Вбудована пам'ять", data["memory"])
        data["screen_size"] = characteristics.get("Діагональ екрану", data["screen_size"])
        data["resolution"] = characteristics.get("Роздільна здатність екрану", data["resolution"])
        if not data["brand"]:
            data["brand"] = characteristics.get("Виробник", "")
        # Якщо назва ще англійська, можна взяти з характеристики "Модель" або комбінувати
        if characteristics.get("Модель"):
            data["name"] = characteristics.get("Модель")

    for key, value in characteristics.items():
        lowered = key.lower()
        if "діагональ" in lowered or "диагональ" in lowered:
            data["screen_size"] = value
        if "розділь" in lowered or "разреш" in lowered:
            data["resolution"] = value

    if not data["images"]:
        gallery = page.query_selector_all(".product-gallery img, .product-card img")
        data["images"] = [img.get_attribute("src") for img in gallery if img.get_attribute("src")]

    if not data["sku"]:
        sku_node = page.query_selector("[data-product-sku], .product-code")
        if sku_node:
            candidate = sku_node.get_attribute("data-product-sku") or _first_text(sku_node)
            data["sku"] = (candidate or "").strip()

    def mark_missing(field: str, condition: bool):
        if condition:
            missing.append(field)

    mark_missing("name", not data["name"])
    mark_missing("color", not data["color"])
    mark_missing("memory", not data["memory"])
    mark_missing("brand", not data["brand"])
    mark_missing("price_regular", data["price_regular"] is None)
    mark_missing("images", not data["images"])
    mark_missing("sku", not data["sku"])
    mark_missing("screen_size", not data["screen_size"])
    mark_missing("resolution", not data["resolution"])
    mark_missing("characteristics", not data["characteristics"])

    data["missing_fields"] = missing
    return data


def save_product(data: Dict) -> Product:
    from django.db import ProgrammingError
    try:
        product, _ = Product.objects.update_or_create(
            sku=data.get("sku") or data.get("name") or "unknown",
            defaults={
                "name": data.get("name") or data.get("sku") or "unknown",
                "color": data.get("color", ""),
                "memory": data.get("memory", ""),
                "brand": data.get("brand", ""),
                "description": data.get("description", ""),
                "price_regular": data.get("price_regular"),
                "price_sale": data.get("price_sale"),
                "currency": data.get("currency", "UAH"),
                "product_url": data.get("product_url", ""),
                "rating_count": data.get("rating_count", 0),
                "screen_size": data.get("screen_size", ""),
                "resolution": data.get("resolution", ""),
                "characteristics": data.get("characteristics", {}),
                "raw_data": data.get("raw_data", {}),
            },
        )
    except ProgrammingError:
        print("ERROR таблиці не знайдено. Запустіть міграції: python initialize_db.py")
        raise

    product.images.all().delete()
    for idx, url in enumerate(data.get("images", [])):
        ProductImage.objects.create(product=product, url=url, position=idx)

    return product


def run() -> Dict:
    headless = False  # показати браузер
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 900},
            locale="uk-UA",
        )
        page = context.new_page()

        # Robust navigation with retries and extended timeout
        goto_timeout_ms = 90000
        for attempt in range(3):
            try:
                page.goto(BASE_URL, wait_until="domcontentloaded", timeout=goto_timeout_ms)
                page.wait_for_load_state("networkidle", timeout=30000)
                page.wait_for_timeout(1500)  # невеликий таймсліп щоб домалювалися динамічні елементи
                break
            except PlaywrightTimeoutError:
                print(f"WARN attempt {attempt+1}/3: timeout loading {BASE_URL}, retrying…")
                if attempt == 2:
                    raise


        # Try to close cookie banners if present
        try:
            page.locator("button:has-text('Згоден'), button:has-text('Прийняти'), button:has-text('Accept')").click(timeout=2000)
        except PlaywrightTimeoutError:
            pass

        # Ensure search box is opened (some variants keep it hidden until click)
        try:
            page.locator("div.quick-search, form.quick-search-form, div.header-search, .quick-search").first.click(timeout=2000, force=True)
        except PlaywrightTimeoutError:
            pass

        search_input = page.locator("input.quick-search-input:visible").first
        try:
            search_input.wait_for(state="visible", timeout=20000)
        except PlaywrightTimeoutError:
            # Fallback: open search via keyboard shortcut or focus
            page.keyboard.press("/")
            page.wait_for_timeout(500)
        search_input.click(force=True)
        search_input.fill(SEARCH_TERM)
        try:
            page.click("xpath=/html/body/header/div[2]/div/div/div[3]/div[1]/form/input[2]")
        except PlaywrightTimeoutError:
            page.keyboard.press("Enter")

        # Дати час підвантажити результати перед кліком
        page.wait_for_timeout(4000)

        # Знайти першу картку товару і перейти за першим посиланням усередині
        try:
            card = page.locator(".br-pp.br-pp-ex.goods-block__item.br-pcg.br-series").first
            card.wait_for(state="visible", timeout=15000)
            link = card.locator("a").first
            link.wait_for(state="visible", timeout=15000)
            href = link.get_attribute("href")
            if href:
                print(f"Open product link: {href}")
                page.goto(href, wait_until="domcontentloaded", timeout=60000)
            else:
                print("WARN href not found, clicking link directly")
                link.click(timeout=15000, force=True)
        except PlaywrightTimeoutError:
            print("WARN could not click first search result")

        page.wait_for_timeout(2000)

        try:
            page.wait_for_load_state("domcontentloaded", timeout=30000)
            page.wait_for_load_state("networkidle", timeout=30000)
        except PlaywrightTimeoutError:
            print("WARN product page loading slowly, continuing data collection…")
        data = scrape_product_page(page)
        browser.close()

    product = save_product(data)
    printable = {
        "name": product.name,
        "color": product.color,
        "memory": product.memory,
        "brand": product.brand,
        "price_regular": str(product.price_regular) if product.price_regular else None,
        "price_sale": str(product.price_sale) if product.price_sale else None,
        "currency": product.currency,
        "images": [img.url for img in product.images.all()],
        "sku": product.sku,
        "rating_count": product.rating_count,
        "screen_size": product.screen_size,
        "resolution": product.resolution,
        "characteristics": product.characteristics,
        "product_url": product.product_url,
        "missing_fields": data.get("missing_fields", []),
    }

    print(json.dumps(printable, ensure_ascii=False, indent=2))
    if printable["missing_fields"]:
            print("WARN missing fields:", ", ".join(printable["missing_fields"]))
    else:
            print("OK all key fields collected")
    return printable


if __name__ == "__main__":
    run()
