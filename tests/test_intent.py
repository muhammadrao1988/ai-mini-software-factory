"""Tests for the intent step. No test starts the real claude."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402


def reply(question="", **changes):
    return {"question": question, "who": "Staff", "why": "Rooms get double booked", "must": ["book a room"],
            "must_not": [], "done_when": ["a clash is refused"], "unclear": [], "cost": 0.01, **changes}


FIELDS = {key: value for key, value in reply().items() if key != "cost"}


class Fake:
    """Plays the AI and the creator. The last reply and the last answer repeat."""

    def __init__(self, replies, answers):
        self.replies, self.answers = list(replies), list(answers)
        self.prompts, self.asked, self.said = [], [], []

    def think(self, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]

    def ask(self, text):
        self.asked.append(text)
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]

    def interview(self, documents=()):
        return factory.interview("a booking tool", list(documents), self.think, self.ask, self.said.append)


def test_no_question_means_only_the_confirmation():
    fake = Fake([reply()], ["yes"])
    result = fake.interview()
    assert fake.asked == [factory.CONFIRM] and fake.said == [result["summary"]]
    assert (result["questions"], result["calls"], result["talk"]) == (0, 1, [])
    headings = ["Idea: a booking tool", "## Who will use it", "## Why", "## It must\n", "## It must not",
                "## It is done when", "## Still unclear"]
    places = [result["summary"].index(h) for h in headings]
    assert places == sorted(places)
    assert "## It must not\n\n- nothing" in result["summary"] and "- book a room" in result["summary"]


def test_every_prompt_holds_idea_documents_and_the_talk_so_far():
    fake = Fake([reply(" Who books? "), reply("How long?"), reply()], ["staff", "  ", "also guests", "Y."])
    result = fake.interview([("notes.md", "line one\nline two")])
    assert fake.asked == ["Who books?", "How long?", factory.CONFIRM, factory.CONFIRM]
    for prompt in fake.prompts:
        assert "a booking tool" in prompt and "notes.md" in prompt and "line one\nline two" in prompt
    assert "Who books?" in fake.prompts[1] and "staff" in fake.prompts[1]
    assert "(no answer)" in fake.prompts[2] and "also guests" in fake.prompts[3]
    assert result["talk"] == [("Who books?", "staff"), ("How long?", "(no answer)"), (factory.CONFIRM, "also guests")]
    assert (result["questions"], result["calls"]) == (2, 4)
    assert result["cost"] == pytest.approx(0.04)


def test_a_correction_may_lead_to_a_follow_up_question():
    fake = Fake([reply(), reply("Which guests?"), reply()], ["add guests", "hotel guests", "yes"])
    result = fake.interview()
    assert fake.asked == [factory.CONFIRM, "Which guests?", factory.CONFIRM]
    assert (result["questions"], result["calls"]) == (1, 3)


@pytest.mark.parametrize("word", ["enough", " ENOUGH! ", "Enough, go on."])
def test_enough_stops_the_questions_for_good(word):
    fake = Fake([reply("Who books?"), reply("And when?")], [word, "add guests", "yes"])
    result = fake.interview()
    assert fake.asked == ["Who books?", factory.CONFIRM, factory.CONFIRM]
    assert result["calls"] == 2 and result["questions"] == 0
    assert "- Who books?" in fake.said[0] and "- And when?" in result["summary"]


def test_the_question_limit(monkeypatch):
    monkeypatch.setattr(factory, "MAX_QUESTIONS", 2)
    fake = Fake([reply("More?")], ["a", "b", "yes"])
    result = fake.interview()
    assert fake.asked == ["More?", "More?", factory.CONFIRM]
    assert (result["questions"], result["calls"]) == (2, 3) and "- More?" in result["summary"]


def test_empty_or_enough_at_the_confirmation_asks_again_without_the_ai():
    fake = Fake([reply()], ["", "enough", "yes!"])
    assert fake.interview()["calls"] == 1
    assert fake.asked == [factory.CONFIRM] * 3


@pytest.mark.parametrize("answer", ["no, wrong", ""])
def test_too_many_corrections_raise(monkeypatch, answer):
    monkeypatch.setattr(factory, "MAX_CORRECTIONS", 2)
    fake = Fake([reply()], [answer])
    with pytest.raises(RuntimeError):
        fake.interview()
    assert len(fake.asked) == 3


def test_intent_writes_the_file(tmp_path):
    doc = tmp_path / "notes.md"
    doc.write_text("Café rooms only", encoding="utf-8")
    fake = Fake([reply("Who?"), reply("How long?"), reply()], ["staff", "1 hour", "yes"])
    product = tmp_path / "products" / "rooms"
    file = factory.intent("a booking tool", product, [str(doc)], fake.think, fake.ask, fake.said.append)
    assert file == product / "intent.md"
    text = file.read_text(encoding="utf-8")
    line = "Interview: 2 questions, 3 AI calls, $0.0300 at API prices."
    assert text.startswith("# Intent\n\nIdea: a booking tool") and line in text.splitlines()
    for piece in ("## Questions and answers", "Who?", "staff", "How long?", "1 hour",
                  "## Documents from the creator", "summary wins", "notes.md", "Café rooms only"):
        assert piece in text
    assert line in fake.said and str(file) in fake.said[-1]


def test_intent_checks_everything_before_the_first_call(tmp_path, monkeypatch):
    def never(prompt):
        raise AssertionError("the AI was called")

    product = tmp_path / "p"
    with pytest.raises(ValueError):
        factory.intent("  ", product, think=never)
    with pytest.raises(FileNotFoundError):
        factory.intent("idea", product, [tmp_path / "missing.md"], think=never)
    monkeypatch.setattr(factory, "MAX_DOCUMENT_CHARS", 5)
    for name in ("a", "b"):
        (tmp_path / name).write_text("abc")
    with pytest.raises(ValueError):
        factory.intent("idea", product, [tmp_path / "a", tmp_path / "b"], think=never)
    assert not product.exists()
    product.mkdir()
    (product / "intent.md").write_text("old")
    with pytest.raises(FileExistsError):
        factory.intent("idea", product, think=never)
    assert (product / "intent.md").read_text() == "old"


def test_a_failed_interview_writes_nothing(tmp_path):
    def broken(prompt):
        raise RuntimeError("no")

    with pytest.raises(RuntimeError):
        factory.intent("idea", tmp_path / "p", think=broken)
    assert not (tmp_path / "p").exists()


def fake_claude(monkeypatch, stdout):
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, stdout, "")

    monkeypatch.setattr(factory.subprocess, "run", run)
    return calls


def test_ask_interviewer_calls_claude_and_adds_the_cost(monkeypatch):
    calls = fake_claude(monkeypatch, json.dumps({"structured_output": FIELDS, "total_cost_usd": 0.2}))
    monkeypatch.setattr(factory, "INTERVIEW_MODEL", "some-model")
    assert factory.ask_interviewer("hello") == {**FIELDS, "cost": 0.2}
    args, kwargs = calls[0]
    assert args == ["claude", "-p", "--model", "some-model", "--output-format", "json", "--tools", "",
                    "--system-prompt", factory.INTERVIEWER, "--json-schema", json.dumps(factory.INTENT_SHAPE)]
    assert kwargs["input"] == "hello" and kwargs["timeout"] == 600 and kwargs["env"] == factory.agent_env()


@pytest.mark.parametrize("stdout", [
    "not json", "[]", "{}", json.dumps({"is_error": True, "structured_output": FIELDS}),
    json.dumps({"structured_output": {k: v for k, v in FIELDS.items() if k != "why"}}),
    json.dumps({"structured_output": {**FIELDS, "who": 1}}),
    json.dumps({"structured_output": {**FIELDS, "must": "x"}}),
    json.dumps({"structured_output": {**FIELDS, "unclear": [1]}})])
def test_ask_interviewer_refuses_a_bad_answer(monkeypatch, stdout):
    fake_claude(monkeypatch, stdout)
    with pytest.raises(RuntimeError):
        factory.ask_interviewer("hello")


def test_ask_interviewer_timeout(monkeypatch):
    def run(args, **kwargs):
        raise subprocess.TimeoutExpired(args, 600)

    monkeypatch.setattr(factory.subprocess, "run", run)
    with pytest.raises(RuntimeError):
        factory.ask_interviewer("hello")


def test_start_plans_with_the_planner_model(tmp_path, monkeypatch):
    plan = {"summary": "s", "tasks": [{"name": "a", "task": "b", "ticket": "c", "hidden_tests": "d"}]}
    calls = fake_claude(monkeypatch, json.dumps({"structured_output": plan}))
    monkeypatch.setattr(factory, "HERE", tmp_path)
    monkeypatch.setattr(factory, "PLANNER_MODEL", "planner-model")
    factory.start("idea", "p", 1)
    args = calls[0][0]
    assert args[args.index("--model") + 1] == "planner-model"


def command(monkeypatch, tmp_path, *words):
    monkeypatch.setattr(factory, "HERE", tmp_path)
    monkeypatch.setattr(factory, "USE_API_KEY", False)
    monkeypatch.setattr(factory.shutil, "which", lambda name: "/bin/claude")
    monkeypatch.setattr(sys, "argv", ["factory.py", *words])
    factory.main()


def test_the_intent_command(tmp_path, monkeypatch, capsys):
    for name in ("one.md", "two.md"):
        (tmp_path / name).write_text(f"text of {name}")
    monkeypatch.setattr(factory, "ask_interviewer", lambda prompt: reply())
    monkeypatch.setattr("builtins.input", lambda text: "yes")
    command(monkeypatch, tmp_path, "intent", "a booking tool", "--name", "My Rooms!",
            "--doc", str(tmp_path / "one.md"), "--doc", str(tmp_path / "two.md"))
    text = (tmp_path / "products" / "my-rooms" / "intent.md").read_text()
    assert "text of one.md" in text and "text of two.md" in text
    assert "enough" in capsys.readouterr().out


@pytest.mark.parametrize("error, message", [(KeyboardInterrupt(), "Stopped. Nothing was saved."),
                                            (EOFError(), "Stopped. Nothing was saved."),
                                            (RuntimeError("it broke"), "it broke")])
def test_the_intent_command_stops_cleanly(tmp_path, monkeypatch, error, message):
    def broken(prompt):
        raise error

    monkeypatch.setattr(factory, "ask_interviewer", broken)
    with pytest.raises(SystemExit) as stopped:
        command(monkeypatch, tmp_path, "intent", "idea")
    assert message in str(stopped.value) and not (tmp_path / "products").exists()


def test_the_intent_command_needs_an_idea(tmp_path, monkeypatch):
    with pytest.raises(SystemExit) as stopped:
        command(monkeypatch, tmp_path, "intent")
    assert "factory.py intent" in str(stopped.value)
