"""Tests for judge_selftest."""
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402
from test_verify import BAD, GOOD, files_in, make  # noqa: E402

IMPORTING = 'import mod\n\n\ndef test_value():\n    """The value must be 1."""\n    assert mod.VALUE == 1\n'


def solution(tmp_path, text="VALUE = 1\n"):
    folder = tmp_path / "sol"
    folder.mkdir()
    (folder / "mod.py").write_text(text)
    return folder


def test_good_solution_gives_no_problems_and_product_is_unchanged(tmp_path):
    product = make(tmp_path, IMPORTING)
    before = files_in(product)
    assert factory.judge_selftest(product, solution(tmp_path)) == []
    assert files_in(product) == before and not (product / "logs").exists()


def test_failing_tests_are_named(tmp_path):
    product = make(tmp_path, GOOD, BAD)
    assert factory.judge_selftest(product, solution(tmp_path)) == ["the reference solution fails: test_two"]


def test_missing_solution_folder(tmp_path):
    with pytest.raises(FileNotFoundError, match="nothing"):
        factory.judge_selftest(make(tmp_path, GOOD), tmp_path / "nothing")


def test_not_a_product_raises_and_leaves_no_copy(tmp_path, monkeypatch):
    temp = tmp_path / "tmp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    (tmp_path / "bad").mkdir()
    sol = solution(tmp_path)
    with pytest.raises(ValueError):
        factory.judge_selftest(tmp_path / "bad", sol)
    with pytest.raises(ValueError):
        factory.judge_selftest(tmp_path / "gone", sol)
    assert list(temp.iterdir()) == []
