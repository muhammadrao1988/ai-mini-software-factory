"""Tests for web_read_back_gaps and its use in the check command."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402
from test_check_plan import WEB_GOOD, make  # noqa: E402

BAD = "# POST /items\n"
SENTENCE = "0{0}-t{0}: hidden tests send data with POST, PUT or PATCH but never read it back with GET."


def test_a_write_without_a_read_is_reported_in_task_order(tmp_path):
    product = make(tmp_path, BAD, "# GET /items\n", "# PATCH /items\n", web=True)
    assert factory.web_read_back_gaps(product) == [SENTENCE.format(1), SENTENCE.format(3)]


@pytest.mark.parametrize("word", ["POST", "PUT", "PATCH"])
def test_each_write_word_counts(tmp_path, word):
    assert factory.web_read_back_gaps(make(tmp_path, f"# {word}\n", web=True)) == [SENTENCE.format(1)]


def test_a_write_with_a_get_or_no_write_adds_nothing(tmp_path):
    product = make(tmp_path, "# POST\n# GET\n", "# nothing\n", web=True)
    assert factory.web_read_back_gaps(product) == []


def test_only_whole_words_count(tmp_path):
    product = make(tmp_path, "# POSTER\n", "# POST TARGET\n", web=True)
    assert factory.web_read_back_gaps(product) == [SENTENCE.format(2)]


def test_the_get_may_be_in_another_file_of_the_same_task(tmp_path):
    product = make(tmp_path, BAD, web=True)
    (product / "tasks" / "01-t1" / "hidden" / "test_b.py").write_text("# GET\n")
    assert factory.web_read_back_gaps(product) == []


def test_not_a_web_product_has_no_gaps(tmp_path):
    assert factory.web_read_back_gaps(make(tmp_path, BAD)) == []


def test_a_missing_or_empty_folder_gives_an_empty_list(tmp_path):
    assert factory.web_read_back_gaps(tmp_path / "nope") == []
    assert factory.web_read_back_gaps(tmp_path) == []


def test_the_check_command_adds_the_gap(tmp_path, monkeypatch, capsys):
    product = make(tmp_path, WEB_GOOD, web=True)
    monkeypatch.setattr(factory, "check_plan", lambda *a, **k: [])
    monkeypatch.setattr(factory, "web_gaps", lambda p: [])
    monkeypatch.setattr(factory, "web_read_back_gaps", lambda p: ["x"])
    monkeypatch.setattr(sys, "argv", ["factory.py", "check", str(product)])
    with pytest.raises(SystemExit) as stop:
        factory.main()
    assert stop.value.code == 1 and capsys.readouterr().out == "x\n"
