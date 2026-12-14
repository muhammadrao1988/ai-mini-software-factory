import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory


def test_accepts(monkeypatch):
    monkeypatch.setattr(factory, "judge_selftest", lambda p, s: [])
    said = []
    assert factory.run_selftest(Path("a"), Path("b"), said.append) == 0
    assert said == ["The hidden tests accept the solution."]


def test_problems(monkeypatch):
    monkeypatch.setattr(factory, "judge_selftest", lambda p, s: ["one", "two"])
    said = []
    assert factory.run_selftest(Path("a"), Path("b"), said.append) == 1
    assert said == ["one", "two"]


@pytest.mark.parametrize("error", [FileNotFoundError("gone"), ValueError("bad")])
def test_bad_folders(monkeypatch, error):
    def fail(p, s):
        raise error
    monkeypatch.setattr(factory, "judge_selftest", fail)
    said = []
    assert factory.run_selftest(Path("a"), Path("b"), said.append) == 2
    assert said == [str(error)]


def test_other_errors_pass_through(monkeypatch):
    def fail(p, s):
        raise RuntimeError("boom")
    monkeypatch.setattr(factory, "judge_selftest", fail)
    with pytest.raises(RuntimeError):
        factory.run_selftest(Path("a"), Path("b"), print)


def test_main_needs_arguments(monkeypatch):
    for argv in (["selftest"], ["selftest", "products/x"]):
        monkeypatch.setattr(sys, "argv", ["factory.py"] + argv)
        with pytest.raises(SystemExit) as stop:
            factory.main()
        assert stop.value.code and isinstance(stop.value.code, str)


def test_main_exit_codes(monkeypatch):
    monkeypatch.setattr(factory.shutil, "which", lambda name: None)   # works without claude
    monkeypatch.setattr(sys, "argv", ["factory.py", "selftest", "p", "--solution", "s"])
    monkeypatch.setattr(factory, "run_selftest", lambda p, s: 0)
    factory.main()
    monkeypatch.setattr(factory, "run_selftest", lambda p, s: 1)
    with pytest.raises(SystemExit) as stop:
        factory.main()
    assert stop.value.code == 1
