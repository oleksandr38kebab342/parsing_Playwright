# brain.com.ua product parser

Parses one product page of [brain.com.ua](https://brain.com.ua/) with Playwright and saves the
result through the Django ORM into PostgreSQL.

## What it does

- Opens a product page given by URL, or searches the site for a text and takes the first result.
- Reads the name, SKU, brand, description, prices, images, rating count and characteristics from
  the JSON-LD block and the page markup.
- Prints the result as JSON and creates or updates the product by SKU.
- Keeps "a field is missing" apart from "the page failed": a missing field is `null` (or empty) and
  listed in `missing_fields`; a page that cannot be loaded or has no product data is an error and
  nothing is saved.
- Retries timeouts, network errors, HTTP 429 and 5xx with exponential backoff, and waits a few
  seconds between requests.

**Access to the live site.** The site is behind bot protection. On the last check (December 2026)
an automated headless request to a product page got HTTP 403 with a "Just a moment..." challenge.
The parser reports this as an error and does not try to bypass it. For that reason the current
selectors are **not verified against the live site**; the tests run on small hand-written pages.

## Stack

Python 3.12+, Playwright (Chromium), Django 5.2 ORM, PostgreSQL 16 (SQLite as a local option),
pytest, Ruff, GitHub Actions.

## Structure

```
brain_parser/
  browser.py     page loading, retries, request delay, site search
  parsing.py     product data extraction
  storage.py     saving through the ORM
  cli.py         command line entry point
  config.py      timeouts, attempts, delays
  exceptions.py  error types
parser_app/      Django settings, models, migrations
tests/           tests and HTML fixtures
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
cp .env.example .env
docker compose up -d postgres      # or set USE_SQLITE=1 in .env
python manage.py migrate
```

## Run

```bash
python -m brain_parser                              # search for the default product
python -m brain_parser --search "iPhone 15 128GB"
python -m brain_parser --url "<product page URL>"
python -m brain_parser --url "<product page URL>" --no-save --headed
```

Exit codes: `0` success, `2` page or search failed (including a refusal by the site),
`3` no product data on the page, `4` database error.

## Sample output

The data below is made up and only shows the format.

```json
{
  "name": "ExamplePhone X 128GB Blue",
  "product_url": "https://example.com/examplephone-x",
  "sku": "TEST-0001",
  "color": "Blue",
  "memory": "128GB",
  "brand": "ExampleBrand",
  "description": "A made-up phone.",
  "price_regular": "12345.00",
  "price_sale": null,
  "currency": "UAH",
  "images": ["https://example.com/front.jpg"],
  "rating_count": null,
  "screen_size": "6.1\"",
  "resolution": "2000x1000",
  "characteristics": {"Колір": "Blue"},
  "missing_fields": ["rating_count"]
}
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium
pytest
ruff check .
ruff format --check .
```

The tests use an in-memory SQLite database. Browser pages in tests are served from local fixtures
or aborted, so nothing is requested from the live site. CI runs the same checks on every push and
pull request.
