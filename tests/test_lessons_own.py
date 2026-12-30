import pytest

import factory
from test_start_intent import folder_with_intent, planner  # noqa: F401  (planner is a fixture)


def test_lessons_for(tmp_path):
    assert factory.lessons_for(tmp_path / "missing") is None
    assert factory.lessons_for(tmp_path) is None
    (tmp_path / "lessons.md").mkdir()
    assert factory.lessons_for(tmp_path) is None    # a folder is not a file
    (tmp_path / "lessons.md").rmdir()
    (tmp_path / "lessons.md").write_bytes("  café\r\n\n".encode("utf-8"))
    assert factory.lessons_for(tmp_path) == "  café\r\n\n"
    (tmp_path / "lessons.md").write_text(" \n\n")
    with pytest.raises(ValueError) as error:
        factory.lessons_for(tmp_path)
    assert str(tmp_path / "lessons.md") in str(error.value) and "Delete it" in str(error.value)


def test_lessons_rules():
    assert factory.LESSONS_RULES.startswith("\nRules for lessons.md:")
    assert "lessons.md" in factory.LESSONS_RULES and "information" in factory.LESSONS_RULES


def test_prompt_and_message_with_lessons():
    for web in (False, True):
        for intent, sample in ((False, False), (True, True)):
            base = factory.planner_prompt(web, intent, sample)
            assert factory.planner_prompt(web, intent, sample, with_lessons=False) == base
            assert factory.planner_prompt(web, intent, sample, True) == base + factory.LESSONS_RULES
    base = factory.planner_message("x", 2, True, "I\n", "S\n")
    assert factory.planner_message("x", 2, True, "I\n", "S\n", None) == base
    assert factory.planner_message("x", 2, True, "I\n", "S\n", "L\n") == base + "\n\nLessons from an earlier build, in lessons.md:\n\nL\n"


def test_can_plan_into_with_lessons(tmp_path):
    product = folder_with_intent(tmp_path)
    (product / "lessons.md").write_text("l")
    assert factory.can_plan_into(product)
    (product / "intent.md").unlink()
    assert not factory.can_plan_into(product)


def test_start_sends_lessons_to_the_planner(tmp_path, planner, capsys):  # noqa: F811
    product = folder_with_intent(tmp_path, "THE INTENT\n")
    (product / "lessons.md").write_bytes(b"THE LESSONS\r\n")
    factory.start("rooms", "rooms", 1, web=True)
    args, kwargs = planner[0]
    assert kwargs["input"] == factory.planner_message("rooms", 1, True, "THE INTENT\n", None, "THE LESSONS\r\n")
    assert args[args.index("--system-prompt") + 1] == factory.planner_prompt(True, True, False, True)
    assert f"The planner is using {product / 'lessons.md'}" in capsys.readouterr().out
    assert (product / "lessons.md").read_bytes() == b"THE LESSONS\r\n"


def test_start_stops_on_blank_lessons(tmp_path, planner):  # noqa: F811
    product = folder_with_intent(tmp_path)
    (product / "lessons.md").write_text("\n ")
    with pytest.raises(SystemExit) as stop:
        factory.start("rooms", "rooms", 1)
    assert str(stop.value.code).startswith(f"Cannot use {product / 'lessons.md'}: ") and not planner
