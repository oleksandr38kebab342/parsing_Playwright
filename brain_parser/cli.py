"""Command line entry point: ``python -m brain_parser``."""

import argparse
import json
import logging
import os
from dataclasses import asdict

import django
from django.db import DatabaseError

from brain_parser.browser import Throttle, find_product_url, goto, open_page, wait_until_idle
from brain_parser.config import DEFAULT_SEARCH_TERM, FetchConfig
from brain_parser.exceptions import NotAProductPageError, PageLoadError, ParserError
from brain_parser.parsing import ProductData, parse_product

logger = logging.getLogger(__name__)

EXIT_OK = 0
EXIT_PAGE_FAILED = 2
EXIT_NO_PRODUCT = 3
EXIT_DATABASE = 4


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="brain_parser", description="Parse one product.")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--url", help="product page to parse")
    target.add_argument(
        "--search",
        default=DEFAULT_SEARCH_TERM,
        help="take the first search result for this text (default: %(default)r)",
    )
    parser.add_argument("--headed", action="store_true", help="show the browser window")
    parser.add_argument("--no-save", action="store_true", help="print only, no database")
    return parser.parse_args(argv)


def collect(args: argparse.Namespace, config: FetchConfig) -> ProductData:
    throttle = Throttle(config.request_delay_seconds)
    with open_page(config, headless=not args.headed) as page:
        url = args.url or find_product_url(page, args.search, config, throttle)
        logger.info("Opening %s", url)
        goto(page, url, config, throttle)
        wait_until_idle(page, config)
        return parse_product(page)


def save(data: ProductData) -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "parser_app.settings")
    django.setup()
    from brain_parser.storage import save_product  # models need a configured Django

    product = save_product(data)
    logger.info("Saved product id=%s sku=%s", product.pk, product.sku)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = parse_args(argv)

    try:
        data = collect(args, FetchConfig())
    except PageLoadError as error:
        logger.error("Page load failed: %s", error)
        return EXIT_PAGE_FAILED
    except NotAProductPageError as error:
        logger.error("%s", error)
        return EXIT_NO_PRODUCT
    except ParserError as error:
        logger.error("%s", error)
        return EXIT_PAGE_FAILED

    output = asdict(data)
    del output["raw_data"]
    output["missing_fields"] = data.missing_fields
    print(json.dumps(output, ensure_ascii=False, indent=2, default=str))
    if data.missing_fields:
        logger.warning("Missing fields: %s", ", ".join(data.missing_fields))

    if not args.no_save:
        try:
            save(data)
        except DatabaseError:
            logger.exception("Could not save. Is the database up and `manage.py migrate` done?")
            return EXIT_DATABASE
    return EXIT_OK
