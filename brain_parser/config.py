"""Network settings of the parser."""

from dataclasses import dataclass

BASE_URL = "https://brain.com.ua/"
DEFAULT_SEARCH_TERM = "Apple iPhone 15 128GB Black"


@dataclass(frozen=True)
class FetchConfig:
    timeout_ms: int = 60_000
    # How long to wait for an element that should already be on a loaded page.
    element_timeout_ms: int = 20_000
    attempts: int = 3
    # Pause before the second attempt; doubles for every following one.
    backoff_seconds: float = 5.0
    # Minimum interval between two requests that open a new page.
    request_delay_seconds: float = 3.0
