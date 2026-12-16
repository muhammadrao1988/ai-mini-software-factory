"""Tests for the sample step. No test starts the real claude."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402


def reply(conflicts=(), **changes):
    return {"examples": [{"request": "book room 1", "answer": "booked"}],
            "refused": [{"request": "book a taken room", "answer": "refused: taken"},
                        {"request": "book no room", "answer": "refused: name a room"}],
            "conflicts": list(conflicts or ()), "cost": 0.01, **changes}


@pytest.fixture
def product(tmp_path):
    (tmp_path / "intent.md").write_text("Book rooms.\nNo double bookings.\n")
    return tmp_path


def run(product, replies, answers):
    prompts, asked, said = [], [], []

    def think(prompt):
        assert not (product / "sample.md").exists()
        prompts.append(prompt)
        return replies.pop(0) if len(replies) > 1 else replies[0]

    def ask(text):
        asked.append(text)
        return answers.pop(0)

    return factory.sample(product, think, ask, said.append), prompts, asked, said


def test_text_shows_all_pairs_without_conflicts():
    text = factory.sample_text(reply(["secret"]))
    assert text.index("## Requests that work") < text.index("book room 1") < text.index("## Requests that are refused")
    for item in reply()["examples"] + reply()["refused"]:
        assert item["request"] in text and item["answer"] in text
    assert "secret" not in text


good = {"request": "a", "answer": "b"}


@pytest.mark.parametrize("changes", [
    {"examples": []}, {"examples": None}, {"refused": [good]}, {"refused": [good] * 4}, {"refused": "ab"},
    {"examples": ["a"]}, {"examples": [{"request": " ", "answer": "b"}]}, {"refused": [good, {"request": "a"}]},
    {"conflicts": None}, {"conflicts": [1]},
])
def test_unusable_replies(changes):
    with pytest.raises(RuntimeError):
        factory.sample_text({**reply(), **changes})


def test_missing_conflicts():
    bad = reply()
    del bad["conflicts"]
    with pytest.raises(RuntimeError):
        factory.sample_text(bad)


def fake_run(monkeypatch, stdout):
    calls = []

    def run_(args, **options):
        calls.append((args, options))
        return subprocess.CompletedProcess(args, 0, stdout, "")

    monkeypatch.setattr(factory.subprocess, "run", run_)
    return calls


@pytest.mark.parametrize("extra, cost", [({"total_cost_usd": 0.5}, 0.5), ({}, 0.0)])
def test_ask_sampler(monkeypatch, extra, cost):
    fields = {k: v for k, v in reply().items() if k != "cost"}
    calls = fake_run(monkeypatch, json.dumps({"structured_output": fields, **extra}))
    assert factory.ask_sampler("hello") == {**fields, "cost": cost}
    args, options = calls[0]
    assert args == ["claude", "-p", "--model", factory.INTERVIEW_MODEL, "--output-format", "json", "--tools", "",
                    "--system-prompt", factory.SAMPLER, "--json-schema", json.dumps(factory.SAMPLE_SHAPE)]
    assert options["input"] == "hello" and options["env"] == factory.agent_env()


@pytest.mark.parametrize("stdout", [
    "not json", "{}", json.dumps({"is_error": True, "structured_output": reply()}),
    json.dumps({"structured_output": reply(refused=[])}),
])
def test_ask_sampler_refuses(monkeypatch, stdout):
    fake_run(monkeypatch, stdout)
    with pytest.raises(RuntimeError):
        factory.ask_sampler("hello")


def test_ask_sampler_timeout(monkeypatch):
    def slow(*args, **options):
        raise subprocess.TimeoutExpired("claude", 600)

    monkeypatch.setattr(factory.subprocess, "run", slow)
    with pytest.raises(RuntimeError):
        factory.ask_sampler("hello")


@pytest.mark.parametrize("answer", ["yes", " Y. ", "YES!"])
def test_yes_saves(product, answer):
    file, prompts, asked, said = run(product, [reply()], [answer])
    assert file == product / "sample.md"
    assert file.read_text() == (f"# Confirmed sample\n\n{factory.sample_text(reply())}\n\n"
                                "Sample: 1 AI calls, $0.0100 at API prices.\n")
    assert asked == [factory.SAMPLE_CONFIRM] and said == [factory.sample_text(reply())]
    assert "Book rooms.\nNo double bookings.\n" in prompts[0]


def test_missing_cost_counts_as_zero(product):
    free = reply()
    del free["cost"]
    file, *_ = run(product, [free], ["yes"])
    assert "$0.0000" in file.read_text()


def test_corrections_and_conflicts_reach_the_next_prompt(product):
    replies = [reply(), reply(["one or two rooms?"]), reply()]
    file, prompts, asked, said = run(product, replies, ["add room 2", "yes", "", "two rooms", "yes"])
    assert asked == [factory.SAMPLE_CONFIRM] + [factory.SAMPLE_CONFLICT] * 3 + [factory.SAMPLE_CONFIRM]
    assert len(prompts) == 3 and "one or two rooms?" in said[1]
    for part in ("book room 1", "add room 2", "one or two rooms?", "two rooms"):
        assert part in prompts[2]
    assert "Sample: 3 AI calls, $0.0300" in file.read_text()


def test_blank_answer_asks_again_without_thinking(product):
    _, prompts, asked, said = run(product, [reply()], ["  ", "yes"])
    assert asked == [factory.SAMPLE_CONFIRM] * 2 and len(prompts) == len(said) == 1


def test_blank_conflicts_do_not_block_a_yes(product):
    _, _, asked, _ = run(product, [reply(["  "])], ["yes"])
    assert asked == [factory.SAMPLE_CONFIRM]


@pytest.mark.parametrize("conflicts, answer", [((), "wrong"), ((), ""), (["clash"], "yes")])
def test_too_many_corrections(product, conflicts, answer):
    with pytest.raises(RuntimeError, match="Nothing was saved"):
        run(product, [reply(conflicts)], [answer] * (factory.MAX_SAMPLE_CORRECTIONS + 1))
    assert [p.name for p in product.iterdir()] == ["intent.md"]


def test_the_last_allowed_correction_can_still_end_in_yes(product):
    file, *_ = run(product, [reply()], ["wrong"] * factory.MAX_SAMPLE_CORRECTIONS + ["yes"])
    assert file.exists()


def never(*args):
    raise AssertionError("called too early")


def test_no_intent(tmp_path):
    with pytest.raises(FileNotFoundError, match="intent.md"):
        factory.sample(tmp_path, never, never, never)


def test_blank_intent(tmp_path):
    (tmp_path / "intent.md").write_text(" \n")
    with pytest.raises(ValueError):
        factory.sample(tmp_path, never, never, never)


def test_existing_sample(product):
    (product / "sample.md").write_text("mine")
    with pytest.raises(FileExistsError):
        factory.sample(product, never, never, never)
    assert (product / "sample.md").read_text() == "mine"


def test_a_failing_write_leaves_no_file(product):
    odd = reply(examples=[{"request": "\ud800", "answer": "b"}])
    with pytest.raises(UnicodeEncodeError):
        run(product, [odd], ["yes"])
    assert not (product / "sample.md").exists()
