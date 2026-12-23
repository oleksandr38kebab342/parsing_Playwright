"""Errors that mean "there is no product data", as opposed to a single missing field."""


class ParserError(Exception):
    """Base class for all parser errors."""


class PageLoadError(ParserError):
    """The page could not be loaded."""


class BlockedError(PageLoadError):
    """The site refused automated access. The parser does not try to get around it."""


class SearchError(ParserError):
    """The search box or a search result was not found."""


class NotAProductPageError(ParserError):
    """The page loaded, but no product data was found on it."""
