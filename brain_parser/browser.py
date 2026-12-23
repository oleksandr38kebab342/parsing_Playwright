"""Browser session, page loading with retries and the site search."""

import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from urllib.parse import urljoin

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Response, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from brain_parser.config import BASE_URL, FetchConfig
from brain_parser.exceptions import BlockedError, PageLoadError, SearchError

logger = logging.getLogger(__name__)

SEARCH_INPUT = "input.quick-search-input:visible"
SEARCH_TOGGLE = "div.quick-search, form.quick-search-form, div.header-search, .quick-search"
FIRST_RESULT = ".br-pp.br-pp-ex.goods-block__item.br-pcg.br-series"
COOKIE_BUTTON = "button:has-text('Згоден'), button:has-text('Прийняти'), button:has-text('Accept')"
CHALLENGE_TITLE = "Just a moment"


class Throttle:
    """Keeps a minimum interval between requests."""

    def __init__(
        self,
        interval: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.interval = interval
        self._clock = clock
        self._sleep = sleep
        self._last: float | None = None

    def wait(self) -> None:
        if self._last is not None:
            remaining = self.interval - (self._clock() - self._last)
            if remaining > 0:
                self._sleep(remaining)
        self._last = self._clock()


@contextmanager
def open_page(config: FetchConfig, headless: bool = True) -> Iterator[Page]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=headless)
        try:
            context = browser.new_context(viewport={"width": 1366, "height": 900}, locale="uk-UA")
            context.set_default_timeout(config.element_timeout_ms)
            yield context.new_page()
        finally:
            browser.close()


def _ensure_not_blocked(page: Page, response: Response | None, url: str) -> None:
    status = response.status if response else None
    if status == 403 or page.title().startswith(CHALLENGE_TITLE):
        raise BlockedError(f"The site refused automated access to {url} (HTTP {status})")


def goto(
    page: Page,
    url: str,
    config: FetchConfig,
    throttle: Throttle,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Open ``url``, retrying timeouts, network errors, HTTP 429 and 5xx with backoff."""
    for attempt in range(1, config.attempts + 1):
        throttle.wait()
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=config.timeout_ms)
        except PlaywrightError as error:  # includes navigation timeouts
            problem = error.message.splitlines()[0]
        else:
            _ensure_not_blocked(page, response, url)
            status = response.status if response else None
            if status is None or status < 400:
                return
            if status != 429 and status < 500:
                raise PageLoadError(f"HTTP {status} for {url}")
            problem = f"HTTP {status}"

        if attempt == config.attempts:
            raise PageLoadError(f"Could not load {url} after {attempt} attempts: {problem}")
        delay = config.backoff_seconds * 2 ** (attempt - 1)
        logger.warning(
            "Attempt %d for %s failed (%s), retry in %.0fs", attempt, url, problem, delay
        )
        sleep(delay)


def wait_until_idle(page: Page, config: FetchConfig) -> None:
    """Give dynamic blocks a chance to render; a busy network is not an error."""
    try:
        page.wait_for_load_state("networkidle", timeout=config.element_timeout_ms)
    except PlaywrightTimeoutError:
        logger.warning("Network is still busy on %s, parsing what is already there", page.url)


def find_product_url(page: Page, term: str, config: FetchConfig, throttle: Throttle) -> str:
    """Search the site for ``term`` and return the URL of the first result."""
    goto(page, BASE_URL, config, throttle)
    wait_until_idle(page, config)

    # The cookie banner and the collapsed search box do not appear on every visit.
    for optional in (COOKIE_BUTTON, SEARCH_TOGGLE):
        element = page.locator(optional).first
        if element.is_visible():
            element.click()

    search_input = page.locator(SEARCH_INPUT).first
    try:
        search_input.fill(term)
    except PlaywrightTimeoutError as error:
        raise SearchError("Search input not found on the home page") from error

    throttle.wait()
    search_input.press("Enter")

    link = page.locator(FIRST_RESULT).first.locator("a").first
    try:
        link.wait_for(state="visible")
    except PlaywrightTimeoutError as error:
        _ensure_not_blocked(page, None, page.url)
        raise SearchError(f"No search results found for {term!r}") from error

    href = link.get_attribute("href")
    if not href:
        raise SearchError(f"The first result for {term!r} has no link")
    return urljoin(page.url, href)
