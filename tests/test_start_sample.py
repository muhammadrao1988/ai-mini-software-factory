import pytest

import factory
from test_start_intent import folder_with_intent, planner  # noqa: F401  (planner is a fixture)


def test_sample_for(tmp_path):
    assert factory.sample_for(tmp_path / "missing") is None
    assert factory.sample_for(tmp_path) is None
    (tmp_path / "sample.md").write_bytes("  café\r\n\n".encode("utf-8"))
    assert factory.sample_for(tmp_path) == "  café\r\n\n"
    (tmp_path / "sample.md").write_text(" \n\n")
    with pytest.raises(ValueError, match="sample.md"):
        factory.sample_for(tmp_path)


def test_can_plan_into_with_sample(tmp_path):
    product = folder_with_intent(tmp_path)
    (product / "sample.md").write_text("s")
    (product / ".DS_Store").write_text("")
    assert factory.can_plan_into(product)
    (product / "other.md").write_text("x")
    assert not factory.can_plan_into(product)
    (product / "intent.md").unlink()
    (product / "other.md").unlink()
    assert not factory.can_plan_into(product)


def test_prompt_and_message_with_sample():
    assert "sample.md" in factory.SAMPLE_RULES
    for web in (False, True):
        assert factory.planner_prompt(web, False, True) == factory.planner_prompt(web) + factory.SAMPLE_RULES
        assert factory.planner_prompt(web, True, True).endswith(factory.SAMPLE_RULES)
        assert factory.planner_prompt(web, True) == factory.planner_prompt(web) + factory.INTENT_RULES
    base = factory.planner_message("x", 2, True, "I\n")
    assert factory.planner_message("x", 2, True, "I\n", None) == base
    assert factory.planner_message("x", 2, True, "I\n", "S\n") == base + "\n\nThe owner's confirmed sample.md:\n\nS\n"


def test_start_sends_sample_to_the_planner(tmp_path, planner, capsys):  # noqa: F811
    product = folder_with_intent(tmp_path, "THE INTENT\n")
    (product / "sample.md").write_bytes(b"THE SAMPLE\r\n")
    factory.start("rooms", "rooms", 1, web=True)
    args, kwargs = planner[0]
    assert kwargs["input"] == factory.planner_message("rooms", 1, True, "THE INTENT\n", "THE SAMPLE\r\n")
    assert args[args.index("--system-prompt") + 1] == factory.planner_prompt(True, True, True)
    assert f"The planner is using {product / 'sample.md'}" in capsys.readouterr().out


def test_start_stops_on_a_blank_sample(tmp_path, planner):  # noqa: F811
    product = folder_with_intent(tmp_path)
    (product / "sample.md").write_text("\n ")
    with pytest.raises(SystemExit) as stop:
        factory.start("rooms", "rooms", 1)
    assert str(stop.value.code).startswith(f"Cannot use {product / 'sample.md'}: ") and not planner
