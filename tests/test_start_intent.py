import json
import subprocess

import pytest

import factory

PLAN = {"summary": "Rooms.", "tasks": [{"name": "core", "task": "Do it.", "ticket": "Do it",
                                        "hidden_tests": 'def test_a():\n    """A."""\n'}]}


def folder_with_intent(tmp_path, text="# Intent\n"):
    product = tmp_path / "products" / "rooms"
    product.mkdir(parents=True)
    (product / "intent.md").write_bytes(text.encode("utf-8"))
    return product


@pytest.fixture
def planner(tmp_path, monkeypatch):
    """Stands in for `claude`, so the real one is never started. Returns the calls made."""
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, json.dumps({"structured_output": PLAN}), "")

    monkeypatch.setattr(factory, "HERE", tmp_path)
    monkeypatch.setattr(factory.subprocess, "run", fake_run)
    return calls


def test_intent_for(tmp_path):
    assert factory.intent_for(tmp_path / "missing") is None
    assert factory.intent_for(tmp_path) is None
    product = folder_with_intent(tmp_path, "  café\r\n\n")
    assert factory.intent_for(product) == "  café\r\n\n"
    (product / "intent.md").write_text(" \n\n")
    with pytest.raises(ValueError):
        factory.intent_for(product)


def test_can_plan_into(tmp_path):
    assert factory.can_plan_into(tmp_path / "new")
    empty = tmp_path / "empty"
    empty.mkdir()
    assert not factory.can_plan_into(empty)
    product = folder_with_intent(tmp_path)
    (product / ".DS_Store").write_text("")
    assert factory.can_plan_into(product)
    assert not factory.can_plan_into(product / "intent.md")
    (product / "other").mkdir()
    assert not factory.can_plan_into(product)


def test_write_plan_keeps_intent_and_refuses_other_content(tmp_path):
    product = folder_with_intent(tmp_path, "keep me\n")
    with pytest.raises(ValueError):
        factory.write_plan(product, {}, "rooms")
    assert [p.name for p in product.iterdir()] == ["intent.md"]
    factory.write_plan(product, PLAN, "rooms", web=True)
    assert (product / "intent.md").read_text() == "keep me\n"
    assert (product / "tasks" / "01-core" / "task.md").is_file()
    with pytest.raises(FileExistsError):
        factory.write_plan(product, PLAN, "rooms")


def test_prompt_and_message():
    for web in (False, True):
        plain = factory.planner_prompt(web)
        assert factory.planner_prompt(web, True) == plain + factory.INTENT_RULES
    for words in ("intent.md", "It must", "It must not", "It is done when", "Still unclear"):
        assert words in factory.INTENT_RULES
    assert factory.planner_message("x", 2) == "The product idea: x\n\nMake exactly 2 tasks."
    web = factory.planner_message("x", 2, True)
    assert web == ("The product idea: x It is a web API: a JSON service that answers over HTTP."
                   "\n\nMake exactly 2 tasks.")
    full = factory.planner_message("x", 2, True, "THE INTENT\n")
    assert full.startswith(web) and "intent.md" in full[len(web):] and full.endswith("THE INTENT\n")


@pytest.mark.parametrize("has_intent", [True, False])
def test_start_sends_intent_to_the_planner(tmp_path, planner, capsys, has_intent):
    if has_intent:
        folder_with_intent(tmp_path, "THE INTENT\n")
    factory.start("rooms", "rooms", 1, web=True)
    args, kwargs = planner[0]
    assert kwargs["input"] == factory.planner_message("rooms", 1, True, "THE INTENT\n" if has_intent else None)
    assert args[args.index("--system-prompt") + 1] == factory.planner_prompt(True, has_intent)
    assert ("is using" in capsys.readouterr().out) == has_intent
    assert (tmp_path / "products" / "rooms" / "idea.md").is_file()


@pytest.mark.parametrize("text, extra", [(" \n", None), ("ok\n", "idea.md")])
def test_start_stops_before_any_ai_call(tmp_path, planner, text, extra):
    product = folder_with_intent(tmp_path, text)
    if extra:
        (product / extra).write_text("x")
    with pytest.raises(SystemExit) as stop:
        factory.start("rooms", "rooms", 1)
    assert isinstance(stop.value.code, str) and not planner
