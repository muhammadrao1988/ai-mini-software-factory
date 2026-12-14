"""Tests for the HTTP checks that check_plan applies to the hidden tests of web products."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402
from test_check_plan import GOOD, WEB_GOOD, make  # noqa: E402

NO_HTTP = 'import os\n\n\ndef test_x():\n    """X."""\n    assert os.environ["PRODUCT_URL"]\n'
NO_HTTP_PROBLEM = "does not call the service over HTTP; use urllib.request or http.client."
HARD_CODED_PROBLEM = "hard-codes the address of the service; read it from PRODUCT_URL instead."


def problems_for(tmp_path, text, monkeypatch, web=True):
    monkeypatch.setattr(factory, "pytest", lambda *a, **k: (1, 0, []))
    return factory.check_plan(make(tmp_path, text, web=web))


def test_a_web_test_without_http_is_a_problem(tmp_path, monkeypatch):
    assert problems_for(tmp_path, NO_HTTP, monkeypatch) == [f"01-t1: test_hidden.py {NO_HTTP_PROBLEM}"]


def test_urllib_or_http_client_is_enough(tmp_path, monkeypatch):
    client = NO_HTTP.replace("import os", "import os, http.client")
    assert problems_for(tmp_path / "a", client, monkeypatch) == []
    assert problems_for(tmp_path / "b", WEB_GOOD, monkeypatch) == []


def test_a_hard_coded_address_is_a_problem(tmp_path, monkeypatch):
    for address in ("127.0.0.1", "localhost"):
        text = WEB_GOOD + f'\n\nURL = "http://{address}:8000"\n'
        assert problems_for(tmp_path / address, text, monkeypatch) == [f"01-t1: test_hidden.py {HARD_CODED_PROBLEM}"]


def test_both_checks_can_fire_once_each_for_one_file(tmp_path, monkeypatch):
    text = NO_HTTP + '\n\nURL = "localhost 127.0.0.1"\n'
    problems = problems_for(tmp_path, text, monkeypatch)
    assert problems == [f"01-t1: test_hidden.py {NO_HTTP_PROBLEM}", f"01-t1: test_hidden.py {HARD_CODED_PROBLEM}"]


def test_normal_products_are_not_changed(tmp_path, monkeypatch):
    text = GOOD + 'URL = "http://localhost"\n'
    assert problems_for(tmp_path, text, monkeypatch, web=False) == []


def test_invalid_python_gets_only_the_syntax_problem(tmp_path, monkeypatch):
    problems = problems_for(tmp_path, "def test_(:\n    localhost\n", monkeypatch)
    assert len(problems) == 1 and "not valid Python" in problems[0]
