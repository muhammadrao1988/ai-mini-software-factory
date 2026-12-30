import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import factory

LINE = "sample.md shows a web API, so this is planned as a web API."


def test_wants_web(tmp_path):
    assert factory.wants_web(tmp_path / "missing", False) is False
    assert factory.wants_web(tmp_path / "missing", True) is True
    assert factory.wants_web(tmp_path, False) is False
    (tmp_path / "sample.md").mkdir()
    assert factory.wants_web(tmp_path, False) is False
    (tmp_path / "sample.md").rmdir()
    (tmp_path / "sample.md").write_text("GET /rooms")
    assert factory.wants_web(tmp_path, False) is True


@pytest.mark.parametrize("sample, flag, web, told", [
    (False, False, False, False),
    (False, True, True, False),
    (True, False, True, True),
    (True, True, True, False),
])
def test_start_command(tmp_path, monkeypatch, capsys, sample, flag, web, told):
    product = tmp_path / "products" / "my-rooms"
    product.mkdir(parents=True)
    if sample:
        (product / "sample.md").write_text("GET /rooms")
    calls = []

    def fake_start(*args):
        print("start called")
        calls.append(args)

    monkeypatch.setattr(factory, "HERE", tmp_path)
    monkeypatch.setattr(factory, "start", fake_start)
    monkeypatch.setattr(factory.shutil, "which", lambda name: "/fake/claude")
    argv = ["factory.py", "start", "rooms", "--name", "My Rooms"] + (["--web"] if flag else [])
    monkeypatch.setattr(sys, "argv", argv)

    factory.main()

    assert calls == [("rooms", "my-rooms", 5, web)]
    assert capsys.readouterr().out.splitlines() == ([LINE] if told else []) + ["start called"]
