"""Tests for the bad input and saved data rules in the planner prompt."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402


def test_web_test_rules_are_seven_lines():
    lines = factory.WEB_TEST_RULES.splitlines()
    assert len(lines) == 7 and lines[0] == "Rules for bad input and saved data:"
    assert all(line.startswith("- ") for line in lines[1:])
    assert factory.WEB_TEST_RULES.endswith("\n")


def test_web_prompt_has_the_test_rules_once_between_web_rules_and_task_rules():
    for with_intent in (False, True):
        text = factory.planner_prompt(True, with_intent)
        assert text.count(factory.WEB_TEST_RULES) == 1
        end_of_web_rules = text.index(factory.WEB_RULES) + len(factory.WEB_RULES)
        assert end_of_web_rules <= text.index(factory.WEB_TEST_RULES) < text.index("\nRules for each task:\n")


def test_prompt_without_web_has_no_test_rules():
    assert factory.planner_prompt(False) == factory.PLANNER
    assert factory.planner_prompt(False, True) == factory.PLANNER + factory.INTENT_RULES
