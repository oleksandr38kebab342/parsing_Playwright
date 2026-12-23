"""Every browser page used in tests is offline: requests are answered locally or aborted."""

from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from brain_parser.browser import open_page
from brain_parser.config import FetchConfig

FIXTURES = Path(__file__).parent / "fixtures"
FAST = FetchConfig(element_timeout_ms=2_000, attempts=3, backoff_seconds=1)


def fixture_html(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture
def offline_page() -> Callable:
    """Context manager factory: a page whose URLs are served from ``{path: (status, html)}``."""

    @contextmanager
    def factory(routes: dict[str, tuple[int, str]]):
        def handle(route):
            answer = routes.get(urlsplit(route.request.url).path)
            if answer is None:
                route.abort()
            else:
                status, body = answer
                route.fulfill(status=status, content_type="text/html; charset=utf-8", body=body)

        with open_page(FAST) as page:
            page.route("**/*", handle)
            yield page

    return factory
