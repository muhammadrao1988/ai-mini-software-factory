"""Tests for the judge stopping tests that hang."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import factory  # noqa: E402

APP = '''
def application(environ, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"hello"]
'''

HANG = '''
import time

def test_it_hangs():
    time.sleep(60)
'''


def test_the_normal_limit_is_300_seconds():
    assert factory.JUDGE_TIMEOUT == 300


@pytest.mark.parametrize("serve", [None, "app:application"])
def test_hanging_tests_are_stopped_and_cleaned_up(tmp_path, monkeypatch, serve):
    workspace, tests = tmp_path / "work", tmp_path / "checks"
    workspace.mkdir()
    tests.mkdir()
    (workspace / "app.py").write_text(APP)
    (tests / "test_hang.py").write_text(HANG)
    monkeypatch.setattr(factory, "JUDGE_TIMEOUT", 1)
    services, judges = [], []
    real_start, real_run = factory.start_service, factory.run
    monkeypatch.setattr(factory, "start_service", lambda *a: services.append(real_start(*a)) or services[-1])
    monkeypatch.setattr(factory, "run", lambda args, cwd, *a, **k: judges.append(cwd) or real_run(args, cwd, *a, **k))
    log = tmp_path / "new" / "folder" / "log.txt"

    assert factory.pytest(tests, workspace, log, serve) == (0, 1, [factory.COULD_NOT_RUN])
    assert "The tests did not finish within 1 seconds and were stopped." in log.read_text()
    assert len(judges) == 1 and not judges[0].exists()
    assert len(services) == (1 if serve else 0)
    assert all(s.process.poll() is not None for s in services)
