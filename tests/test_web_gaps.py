"""Tests for web_gaps and its use in the check command."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402
from test_check_plan import GOOD, WEB_GOOD, make  # noqa: E402

SENTENCE = "no hidden test checks that bad input is refused; catch urllib.error.HTTPError and check a 4xx status code."
NO_REFUSAL = WEB_GOOD.replace("HTTPError", "Exception").replace("404", "200")


def test_a_web_product_without_a_refusal_check_has_one_gap(tmp_path):
    assert factory.web_gaps(make(tmp_path, NO_REFUSAL, NO_REFUSAL, web=True)) == [SENTENCE]


def test_one_file_with_httperror_and_a_4xx_number_is_enough(tmp_path):
    assert factory.web_gaps(make(tmp_path, NO_REFUSAL, WEB_GOOD, web=True)) == []


def test_httperror_alone_or_a_number_alone_is_not_enough(tmp_path):
    only_error = NO_REFUSAL + "# HTTPError\n"
    only_number = NO_REFUSAL + "# 404\n"
    assert factory.web_gaps(make(tmp_path, only_error, only_number, web=True)) == [SENTENCE]


def test_the_number_must_be_a_whole_number_from_400_to_499(tmp_path):
    text = NO_REFUSAL + "# HTTPError 1404 500 4000\n"
    assert factory.web_gaps(make(tmp_path, text, web=True)) == [SENTENCE]


def test_not_a_web_product_has_no_gaps(tmp_path):
    assert factory.web_gaps(make(tmp_path, GOOD)) == []


def test_not_a_product_folder_raises(tmp_path):
    with pytest.raises(ValueError, match="is not a product folder"):
        factory.web_gaps(tmp_path)


def test_the_check_command_adds_the_gap(tmp_path, monkeypatch, capsys):
    product = make(tmp_path, WEB_GOOD, web=True)
    monkeypatch.setattr(factory, "check_plan", lambda *a, **k: [])
    monkeypatch.setattr(factory, "web_gaps", lambda p: [SENTENCE])
    monkeypatch.setattr(sys, "argv", ["factory.py", "check", str(product)])
    with pytest.raises(SystemExit) as stop:
        factory.main()
    assert stop.value.code == 1 and capsys.readouterr().out == SENTENCE + "\n"
