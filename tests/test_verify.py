"""Tests for copy_hidden, verify and the verify command."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402

GOOD = 'def test_one():\n    """One must be one."""\n    assert 1 == 1\n'
BAD = 'def test_two():\n    """Two must be three."""\n    assert 2 == 3\n'
WEB_GOOD = ('import os, urllib.error, urllib.request\n\n\ndef test_not_found():\n    """An unknown path must answer 404."""\n'
            '    try:\n        urllib.request.urlopen(os.environ["PRODUCT_URL"] + "/nothing")\n'
            '    except urllib.error.HTTPError as error:\n        assert error.code == 404\n')


def make(tmp_path, *tests, web=False):
    plan = {"summary": "S.", "tasks": [{"name": f"t{i}", "task": "Do.", "ticket": "Do.", "hidden_tests": t}
                                       for i, t in enumerate(tests, 1)]}
    product = tmp_path / "p"
    factory.write_plan(product, plan, "p", web)
    return product


def files_in(folder):
    return sorted((str(p.relative_to(folder)), p.read_bytes()) for p in folder.rglob("*") if p.is_file())


def test_copy_hidden_names_and_sorts_the_copies(tmp_path):
    task = tmp_path / "01-create-notes"
    (task / "hidden").mkdir(parents=True)
    (task / "hidden" / "test_hidden.py").write_text(GOOD)
    (task / "hidden" / "test_extra.py").write_text(BAD)
    (task / "hidden" / "helper.py").write_text("x = 1\n")
    out = tmp_path / "out"
    out.mkdir()
    copies = factory.copy_hidden(task, out)
    assert copies == [out / "test_01_create_notes_extra.py", out / "test_01_create_notes_hidden.py"]
    assert sorted(out.iterdir()) == copies
    assert copies[1].read_text() == GOOD


def test_copy_hidden_without_hidden_tests_returns_nothing(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (tmp_path / "02-x").mkdir()
    assert factory.copy_hidden(tmp_path / "02-x", out) == []
    (tmp_path / "02-x" / "hidden").mkdir()
    assert factory.copy_hidden(tmp_path / "02-x", out) == []
    assert list(out.iterdir()) == []


def test_verify_runs_all_hidden_tests_in_one_judge_run(tmp_path):
    product = make(tmp_path, GOOD, BAD)
    before = files_in(product / "project")
    passed, failed, names = factory.verify(product)
    assert (passed, failed) == (1, 1) and names == ["test_two"]
    assert files_in(product / "project") == before
    assert (product / "logs" / "verify.txt").exists()


def test_verify_calls_the_judge_once_and_cleans_up(tmp_path, monkeypatch):
    seen = []

    def judge(tests, workspace, log, serve=None):
        seen.append((sorted(p.name for p in tests.iterdir()), workspace, log, serve, tests))
        return 2, 0, []
    monkeypatch.setattr(factory, "pytest", judge)
    product = make(tmp_path, WEB_GOOD, WEB_GOOD, web=True)
    assert factory.verify(product) == (2, 0, [])
    assert len(seen) == 1
    names, workspace, log, serve, folder = seen[0]
    assert names == ["test_01_t1_hidden.py", "test_02_t2_hidden.py"]
    assert (workspace, log, serve) == (product / "project", product / "logs" / "verify.txt", "app.web:application")
    assert not folder.exists()


def test_verify_cleans_up_when_the_judge_fails(tmp_path, monkeypatch):
    seen = []

    def judge(tests, *a, **k):
        seen.append(tests)
        raise RuntimeError("boom")
    monkeypatch.setattr(factory, "pytest", judge)
    with pytest.raises(RuntimeError):
        factory.verify(make(tmp_path, GOOD))
    assert len(seen) == 1 and not seen[0].exists()


def test_verify_refuses_what_is_not_a_finished_product(tmp_path, monkeypatch):
    monkeypatch.setattr(factory, "pytest", lambda *a, **k: pytest.fail("the judge must not run"))
    with pytest.raises(ValueError):
        factory.verify(tmp_path / "missing")
    product = make(tmp_path, GOOD)
    for file in (product / "tasks").glob("*/hidden/*"):
        file.unlink()
    with pytest.raises(ValueError, match="no hidden tests"):
        factory.verify(product)
    for task in (product / "tasks").iterdir():
        (task / "task.md").unlink()
    with pytest.raises(ValueError):
        factory.verify(product)


def run_verify(*args):
    return subprocess.run([sys.executable, str(Path(factory.__file__)), "verify", *args],
                          capture_output=True, text=True, env={"PATH": ""}, timeout=120)


def test_the_verify_command(tmp_path):
    good = make(tmp_path / "a", GOOD)
    done = run_verify(str(good))
    assert done.returncode == 0
    assert done.stdout.splitlines() == ["1 passed, 0 failed.", f"The judge's full output: {good / 'logs' / 'verify.txt'}"]

    bad = make(tmp_path / "b", GOOD, BAD)
    done = run_verify(str(bad))
    assert done.returncode == 1
    assert done.stdout.splitlines()[:2] == ["1 passed, 1 failed.", "  - test_two"]

    done = run_verify(str(tmp_path / "missing"))
    assert done.returncode == 1 and "is not a product folder" in done.stderr
    done = run_verify()
    assert done.returncode != 0 and "uv run factory.py verify products/tracking" in done.stderr
