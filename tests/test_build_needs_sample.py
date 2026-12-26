"""Tests for the sample lock: build does nothing before the owner has confirmed a sample."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import factory  # noqa: E402


def make_product(tmp_path: Path, intent: bool = True) -> Path:
    product = tmp_path / "rooms"
    (product / "project").mkdir(parents=True)
    task = product / "tasks" / "01-first"
    task.mkdir(parents=True)
    (task / "task.md").write_text("do it")
    if intent:
        (product / "intent.md").write_text("rooms")
    return product


def fake_run_task(calls):
    def run_task(task, text, hidden=None, serve=None):
        calls.append(task.name)
        workspace = task.parent.parent / "ws"
        workspace.mkdir(exist_ok=True)
        return {"passed": True, "workspace": str(workspace)}
    return run_task


def test_gate_without_intent_does_nothing(tmp_path):
    assert factory.sample_gate(tmp_path) is None


@pytest.mark.parametrize("content", [None, b"", b" \n\t ", "folder"])
def test_gate_blocks_missing_or_blank_sample(tmp_path, content):
    (tmp_path / "intent.md").write_text("x")
    if content == "folder":
        (tmp_path / "sample.md").mkdir()
    elif content is not None:
        (tmp_path / "sample.md").write_bytes(content)
    with pytest.raises(ValueError) as error:
        factory.sample_gate(tmp_path)
    assert "sample.md" in str(error.value)
    assert f"uv run factory.py sample {tmp_path}" in str(error.value)


def test_gate_accepts_text_and_bad_bytes(tmp_path):
    (tmp_path / "intent.md").write_text("x")
    (tmp_path / "sample.md").write_bytes(b"hello \xff\xfe")
    assert factory.sample_gate(tmp_path) is None


@pytest.mark.parametrize("blank", [False, True])
def test_blocked_build_does_nothing(tmp_path, monkeypatch, blank):
    product = make_product(tmp_path)
    if blank:
        (product / "sample.md").write_text("  \n")
    calls = []
    monkeypatch.setattr(factory, "run_task", fake_run_task(calls))
    before = factory.PROJECT
    with pytest.raises(SystemExit) as stop:
        factory.build(product, "text")
    assert "uv run factory.py sample" in str(stop.value)
    assert calls == []
    assert factory.PROJECT == before
    assert not (product / "RESULT.md").exists()
    assert not (product / "logs").exists()


def test_blocked_build_with_no_tasks_gives_the_sample_message(tmp_path):
    (tmp_path / "intent.md").write_text("x")
    with pytest.raises(SystemExit) as stop:
        factory.build(tmp_path, "text")
    assert "sample.md" in str(stop.value)


def test_build_runs_with_a_sample(tmp_path, monkeypatch):
    product = make_product(tmp_path)
    (product / "sample.md").write_text("example")
    calls = []
    monkeypatch.setattr(factory, "run_task", fake_run_task(calls))
    monkeypatch.setattr(factory, "PROJECT", factory.PROJECT)
    factory.build(product, "text")
    assert calls == ["01-first"]
    assert (product / "RESULT.md").exists()


def test_old_product_without_intent_builds(tmp_path, monkeypatch):
    product = make_product(tmp_path, intent=False)
    calls = []
    monkeypatch.setattr(factory, "run_task", fake_run_task(calls))
    monkeypatch.setattr(factory, "PROJECT", factory.PROJECT)
    factory.build(product, "text")
    assert calls == ["01-first"]
