"""Tests for check_plan and the check command."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import factory  # noqa: E402

GOOD = 'def test_one():\n    """One must be one."""\n    assert 1 == 1\n'
WEB_GOOD = ('import json, os, urllib.request\n\n\ndef test_not_found():\n    """An unknown path must answer 404."""\n'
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


def test_a_good_plan_has_no_problems(tmp_path):
    assert factory.check_plan(make(tmp_path, GOOD, GOOD)) == []


def test_a_good_web_plan_has_no_problems_even_when_its_tests_fail(tmp_path):
    failing = WEB_GOOD.replace("404", "200")
    product = make(tmp_path, WEB_GOOD, failing, web=True)
    before = files_in(product / "project")
    assert factory.check_plan(product) == []
    assert files_in(product / "project") == before
    assert (product / "logs" / "check" / "01-t1.txt").exists()


def test_not_a_product_folder_raises(tmp_path):
    with pytest.raises(ValueError):
        factory.check_plan(tmp_path)
    (tmp_path / "project").mkdir()
    (tmp_path / "tasks" / "x").mkdir(parents=True)  # a folder without task.md is not a task
    with pytest.raises(ValueError):
        factory.check_plan(tmp_path)


def test_a_bad_web_txt_is_passed_on(tmp_path):
    product = make(tmp_path, GOOD)
    (product / "web.txt").write_text("no-colon\n")
    with pytest.raises(ValueError):
        factory.check_plan(product)


def test_static_problems_come_in_task_order_and_name_the_task(tmp_path):
    no_doc = "def test_a():\n    assert True\n\n\nclass TestX:\n    async def test_b(self):\n        pass\n"
    product = make(tmp_path, GOOD, no_doc, "x = 1\n", "def test_(:\n", GOOD)
    (product / "tasks" / "05-t5" / "hidden" / "test_hidden.py").unlink()
    problems = factory.check_plan(product)
    assert len(problems) == 5
    assert problems[0].startswith("02-t2: ") and "test_a" in problems[0] and "docstring" in problems[0]
    assert problems[1].startswith("02-t2: ") and "test_b" in problems[1] and "docstring" in problems[1]
    assert problems[2].startswith("03-t3: ") and "no tests" in problems[2]
    assert problems[3].startswith("04-t4: ") and "not valid Python" in problems[3]
    assert problems[4].startswith("05-t5: ") and "no hidden tests" in problems[4]


def test_a_syntax_error_gives_one_problem_and_no_run(tmp_path, monkeypatch):
    product = make(tmp_path, "def test_(:\n", web=True)
    (product / "tasks" / "01-t1" / "hidden" / "test_more.py").write_text("import app\n")
    monkeypatch.setattr(factory, "pytest", lambda *a, **k: pytest.fail("the tests must not run"))
    problems = factory.check_plan(product)
    assert len(problems) == 1 and problems[0].startswith("01-t1: ") and "not valid Python" in problems[0]


def test_web_tests_must_not_import_app_and_must_use_product_url(tmp_path, monkeypatch):
    monkeypatch.setattr(factory, "pytest", lambda *a, **k: (1, 0, []))
    for line in ("import app.web", "import os, app", "from app import web", "from app.web import application"):
        text = f'{line}\n\n\ndef test_x():\n    """X."""\n'
        problems = factory.check_plan(make(tmp_path / line.replace(" ", "_"), text, web=True))
        assert any("imports app" in p for p in problems), line
        assert any("PRODUCT_URL" in p for p in problems), line
    text = 'import apple, urllib.request\nfrom application import x\n\n\ndef test_x():\n    """X at PRODUCT_URL."""\n'
    assert factory.check_plan(make(tmp_path / "ok", text, web=True)) == []


def test_not_web_allows_app_imports_and_never_runs_tests(tmp_path, monkeypatch):
    monkeypatch.setattr(factory, "pytest", lambda *a, **k: pytest.fail("the tests must not run"))
    text = 'from app import web\n\n\ndef test_x():\n    """X."""\n    assert web\n'
    assert factory.check_plan(make(tmp_path, text)) == []


def test_web_tests_that_cannot_run_are_a_problem(tmp_path):
    product = make(tmp_path, WEB_GOOD, web=True)
    (product / "project" / "app" / "web.py").write_text("raise SystemExit(3)\n")
    problems = factory.check_plan(product)
    assert len(problems) == 1 and problems[0].startswith("01-t1: ")
    assert "could not run" in problems[0] and "01-t1.txt" in problems[0]


def test_check_runs_the_real_judge_with_the_right_arguments(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(factory, "pytest", lambda *a, **k: seen.append((a, k)) or (0, 1, ["test_x"]))
    product = make(tmp_path, WEB_GOOD, web=True)
    assert factory.check_plan(product) == []
    task = product / "tasks" / "01-t1"
    assert seen == [((task / "hidden", product / "project", product / "logs" / "check" / "01-t1.txt"),
                     {"serve": "app.web:application"})]


def run_check(*args):
    return subprocess.run([sys.executable, str(Path(factory.__file__)), "check", *args],
                          capture_output=True, text=True, env={"PATH": ""}, timeout=120)


def test_the_check_command(tmp_path):
    done = run_check(str(make(tmp_path / "a", GOOD)))
    assert done.returncode == 0 and "The plan looks fine." in done.stdout
    done = run_check(str(make(tmp_path / "b", "x = 1\n", GOOD.replace('"""One must be one."""\n    ', ""))))
    assert done.returncode == 1
    lines = done.stdout.splitlines()
    assert len(lines) == 2 and lines[0].startswith("01-t1: ") and lines[1].startswith("02-t2: ")
    done = run_check()
    assert done.returncode != 0 and "check" in done.stderr
