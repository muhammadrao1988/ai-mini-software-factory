"""Tests for run_sample and the sample command. No test starts the real claude."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402


def fake_sample(result):
    def sample(product, think=None, ask=None, say=print):
        if isinstance(result, BaseException):
            raise result
        return result
    return sample


def test_run_sample_saved(monkeypatch, tmp_path):
    said = []
    monkeypatch.setattr(factory, "sample", fake_sample(tmp_path / "sample.md"))
    assert factory.run_sample(tmp_path, say=said.append) == 0
    assert said == [f"Saved in {tmp_path / 'sample.md'}"]


@pytest.mark.parametrize("error, message", [
    (FileNotFoundError("no intent"), "no intent"), (FileExistsError("exists"), "exists"),
    (RuntimeError("broke"), "broke"), (ValueError("bad"), "bad"),
    (KeyboardInterrupt(), "Stopped. Nothing was saved."), (EOFError(), "Stopped. Nothing was saved.")])
def test_run_sample_errors(monkeypatch, tmp_path, error, message):
    said = []
    monkeypatch.setattr(factory, "sample", fake_sample(error))
    assert factory.run_sample(tmp_path, say=said.append) == 1
    assert said == [message] and list(tmp_path.iterdir()) == []


def command(monkeypatch, *words):
    monkeypatch.setattr(factory, "USE_API_KEY", False)
    monkeypatch.setattr(factory.shutil, "which", lambda name: "/bin/claude")
    monkeypatch.setattr(sys, "argv", ["factory.py", *words])
    factory.main()


def test_the_sample_command(monkeypatch, tmp_path, capsys):
    calls = []
    monkeypatch.setattr(factory, "run_sample", lambda product: calls.append(product) or 0)
    command(monkeypatch, "sample", str(tmp_path))
    assert calls == [tmp_path.resolve()]
    assert "Say yes, or write what is wrong." in capsys.readouterr().out


def test_the_sample_command_exits_with_the_number(monkeypatch, tmp_path):
    monkeypatch.setattr(factory, "run_sample", lambda product: 1)
    with pytest.raises(SystemExit) as stopped:
        command(monkeypatch, "sample", str(tmp_path))
    assert stopped.value.code == 1


def test_the_sample_command_needs_a_folder(monkeypatch):
    monkeypatch.setattr(factory, "run_sample", lambda product: pytest.fail("called"))
    with pytest.raises(SystemExit) as stopped:
        command(monkeypatch, "sample")
    assert "factory.py sample products/rooms" in str(stopped.value)
