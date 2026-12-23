import pytest
from playwright.sync_api import Error as PlaywrightError

from brain_parser.browser import Throttle, find_product_url, goto
from brain_parser.exceptions import BlockedError, PageLoadError, SearchError
from tests.conftest import FAST, fixture_html

URL = "https://brain.com.ua/page"


class FakeResponse:
    def __init__(self, status):
        self.status = status


class FakePage:
    """Plays back one outcome (status code or exception) per navigation."""

    def __init__(self, *outcomes, title="Product"):
        self.outcomes = list(outcomes)
        self.calls = 0
        self._title = title

    def goto(self, url, **kwargs):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return FakeResponse(outcome)

    def title(self):
        return self._title


def run_goto(page):
    delays = []
    goto(page, URL, FAST, Throttle(0), sleep=delays.append)
    return delays


def test_retries_with_growing_delay():
    page = FakePage(PlaywrightError("timeout"), 503, 200)

    assert run_goto(page) == [1, 2]
    assert page.calls == 3


def test_gives_up_after_the_last_attempt():
    page = FakePage(500, 429, 502)

    with pytest.raises(PageLoadError, match="after 3 attempts"):
        run_goto(page)
    assert page.calls == 3


@pytest.mark.parametrize(
    ("page", "error"),
    [
        (FakePage(404), PageLoadError),
        (FakePage(403), BlockedError),
        (FakePage(503, title="Just a moment..."), BlockedError),
    ],
)
def test_refusals_are_not_retried(page, error):
    with pytest.raises(error):
        run_goto(page)
    assert page.calls == 1


def test_throttle_waits_only_for_the_rest_of_the_interval():
    now = [100.0]
    sleeps = []
    throttle = Throttle(3, clock=lambda: now[0], sleep=sleeps.append)

    throttle.wait()
    now[0] += 1
    throttle.wait()
    now[0] += 10
    throttle.wait()

    assert sleeps == [2]


def test_search_returns_the_first_result(offline_page):
    routes = {
        "/": (200, fixture_html("home.html")),
        "/search": (200, fixture_html("search_results.html")),
    }
    with offline_page(routes) as page:
        url = find_product_url(page, "example", FAST, Throttle(0))

    assert url == "https://brain.com.ua/ukr/example-p1.html"


def test_search_without_results_is_an_error(offline_page):
    routes = {
        "/": (200, fixture_html("home.html")),
        "/search": (200, fixture_html("not_a_product.html")),
    }
    with offline_page(routes) as page, pytest.raises(SearchError):
        find_product_url(page, "example", FAST, Throttle(0))


def test_blocked_home_page(offline_page):
    with offline_page({"/": (403, "<title>Just a moment...</title>")}) as page:
        with pytest.raises(BlockedError):
            find_product_url(page, "example", FAST, Throttle(0))
