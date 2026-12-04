"""Tests for the factory stopping an agent that hangs. A small fake script plays the agent."""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import factory  # noqa: E402

STEP = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Glob", "input": {"pattern": "*"}}]}}
RESULT = {"type": "result", "result": "done", "is_error": False, "duration_ms": 2000, "total_cost_usd": 0.5,
          "num_turns": 3}
SAY_STEP = f"print({json.dumps(STEP)!r}, flush=True)\n"
SAY_RESULT = f"print({json.dumps(RESULT)!r}, flush=True)\n"
HANG = "import time\ntime.sleep(60)\n"
# starts a program that inherits the agent's pipes, and writes its process number to the file "child"
CHILD = ("import subprocess, sys\n"
         "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session={alone})\n"
         "open('child', 'w').write(str(child.pid))\n")
STOPPED = "The agent did not finish within 3 seconds and was stopped."
LONG = "x" * 1_000_000      # far more than a pipe can hold
posix_only = pytest.mark.skipif(os.name != "posix", reason="needs process groups")


@pytest.fixture
def ask(tmp_path, monkeypatch):
    """Run ask_agent with a script in place of the agent. `ask.agents` holds the started processes."""
    real, agents = subprocess.Popen, []

    def run_fake(script, prompt="build it"):
        def popen(args, **kwargs):
            assert args[0] == "claude"
            agents.append(real([sys.executable, "-c", script], **kwargs))
            return agents[-1]

        monkeypatch.setattr(factory.subprocess, "Popen", popen)
        return factory.ask_agent(prompt, tmp_path, tmp_path / "new" / "log.txt")

    run_fake.agents = agents
    return run_fake


def gone(pid):
    for _ in range(100):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    return False


def test_the_normal_limit_is_30_minutes():
    assert factory.AGENT_TIMEOUT == 1800


@pytest.mark.parametrize("prompt", ["build it", LONG], ids=["short prompt", "prompt never read"])
def test_a_hanging_agent_is_stopped(ask, tmp_path, monkeypatch, prompt):
    monkeypatch.setattr(factory, "AGENT_TIMEOUT", 3)
    # with the long prompt the fake never reads its input, so writing it blocks until the agent is killed
    answer = ask(SAY_STEP + HANG, prompt)
    assert answer == {"ok": False, "said": STOPPED, "seconds": answer["seconds"], "cost": 0.0, "turns": 0,
                      "steps": ["searches for '*'"]}
    assert 3 <= answer["seconds"] < 10
    log = (tmp_path / "new" / "log.txt").read_text()
    assert STOPPED in log and prompt in log and "- searches for '*'\n" in log
    assert ask.agents[0].poll() is not None


@posix_only
@pytest.mark.parametrize("then", [HANG, ""], ids=["agent hangs", "agent has exited"])
def test_programs_the_agent_started_die_too(ask, tmp_path, monkeypatch, then):
    monkeypatch.setattr(factory, "AGENT_TIMEOUT", 3)
    started = time.monotonic()
    assert ask(CHILD.format(alone=False) + then)["said"] == STOPPED
    assert time.monotonic() - started < 7
    assert gone(int((tmp_path / "child").read_text()))


@posix_only
def test_a_program_out_of_reach_cannot_hang_the_factory(ask, tmp_path, monkeypatch):
    monkeypatch.setattr(factory, "AGENT_TIMEOUT", 3)
    started = time.monotonic()
    try:
        assert ask(CHILD.format(alone=True) + HANG, LONG)["said"] == STOPPED
        assert time.monotonic() - started < 20
    finally:
        os.kill(int((tmp_path / "child").read_text()), signal.SIGKILL)


def test_a_result_counts_even_if_the_agent_must_be_stopped(ask, monkeypatch):
    monkeypatch.setattr(factory, "AGENT_TIMEOUT", 3)
    assert ask(SAY_RESULT + HANG) == {"ok": True, "said": "done", "steps": [], "seconds": 2, "cost": 0.5, "turns": 3}


def test_much_error_output_and_an_unread_prompt_do_no_harm(ask, tmp_path):
    answer = ask("import sys\nsys.stderr.write('e' * 1_000_000 + 'the end')\n", LONG)
    assert answer["ok"] is False and answer["said"].endswith("the end") and len(answer["said"]) == 500
    assert (tmp_path / "new" / "log.txt").read_text().startswith("The agent did not answer.")


def test_an_interrupt_stops_the_agent_and_reaches_the_caller(ask, monkeypatch):
    def interrupt(*args):
        raise KeyboardInterrupt

    timers, real_timer = [], factory.threading.Timer
    monkeypatch.setattr(factory.threading, "Timer", lambda *a: timers.append(real_timer(*a)) or timers[-1])
    monkeypatch.setattr(factory, "step_in_words", interrupt)
    with pytest.raises(KeyboardInterrupt):
        ask(SAY_STEP + HANG)
    assert ask.agents[0].poll() is not None
    assert timers[0].finished.is_set()
