"""Tests for check_plan(must_fail_first=True): hidden tests that already pass prove nothing."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import factory  # noqa: E402
from test_check_plan import GOOD, WEB_GOOD, make  # noqa: E402

PROVES_NOTHING = "all hidden tests already pass on the starting project, so they prove nothing."


def fake_runs(monkeypatch, *results):
    """Replace the judge with one that gives these results in turn. Returns the list of calls."""
    left, calls = list(results), []
    monkeypatch.setattr(factory, "pytest", lambda *a, **k: calls.append((a, k)) or left.pop(0))
    return calls


def test_each_task_is_judged_on_its_own_with_one_run_each(tmp_path, monkeypatch):
    calls = fake_runs(monkeypatch, (2, 0, []), (1, 1, ["test_x"]), (0, 1, ["test_x"]), (1, 0, []))
    product = make(tmp_path, *[WEB_GOOD] * 4, web=True)
    assert factory.check_plan(product, must_fail_first=True) == [f"01-t1: {PROVES_NOTHING}", f"04-t4: {PROVES_NOTHING}"]
    assert len(calls) == 4


def test_tests_that_could_not_run_keep_only_the_old_message(tmp_path, monkeypatch):
    fake_runs(monkeypatch, (0, 1, [factory.COULD_NOT_RUN]))
    problems = factory.check_plan(make(tmp_path, WEB_GOOD, web=True), must_fail_first=True)
    assert len(problems) == 1 and "could not run" in problems[0]


def test_by_default_passing_tests_are_not_a_problem(tmp_path, monkeypatch):
    fake_runs(monkeypatch, (1, 0, []))
    assert factory.check_plan(make(tmp_path, WEB_GOOD, web=True)) == []


def test_not_web_never_runs_tests(tmp_path, monkeypatch):
    calls = fake_runs(monkeypatch)
    assert factory.check_plan(make(tmp_path, GOOD), must_fail_first=True) == []
    assert calls == []


def test_the_check_command_asks_for_tests_that_fail_first(tmp_path, monkeypatch, capsys):
    fake_runs(monkeypatch, (1, 0, []))
    product = make(tmp_path, WEB_GOOD, web=True)
    monkeypatch.setattr(sys, "argv", ["factory.py", "check", str(product)])
    with pytest.raises(SystemExit) as stop:
        factory.main()
    assert stop.value.code == 1
    assert capsys.readouterr().out == f"01-t1: {PROVES_NOTHING}\n"
