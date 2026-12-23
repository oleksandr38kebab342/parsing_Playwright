import json

import pytest

from brain_parser import cli
from brain_parser.exceptions import BlockedError, NotAProductPageError, SearchError
from brain_parser.parsing import ProductData


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (BlockedError("blocked"), cli.EXIT_PAGE_FAILED),
        (SearchError("no results"), cli.EXIT_PAGE_FAILED),
        (NotAProductPageError("empty"), cli.EXIT_NO_PRODUCT),
    ],
)
def test_failures_have_exit_codes_and_save_nothing(monkeypatch, capsys, error, code):
    def fail(args, config):
        raise error

    monkeypatch.setattr(cli, "collect", fail)
    monkeypatch.setattr(cli, "save", lambda data: pytest.fail("must not save"))

    assert cli.main([]) == code
    assert capsys.readouterr().out == ""


def test_prints_json_with_missing_fields(monkeypatch, capsys):
    data = ProductData(name="ExamplePhone X", product_url="https://example.com/p1")
    monkeypatch.setattr(cli, "collect", lambda args, config: data)

    assert cli.main(["--no-save"]) == cli.EXIT_OK

    output = json.loads(capsys.readouterr().out)
    assert output["price_regular"] is None
    assert "price_regular" in output["missing_fields"]
