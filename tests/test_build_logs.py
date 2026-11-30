"""Tests for a build that keeps its proof in the product folder: run_task(logs=...), product/logs/ and RESULT.md.

The dry run uses the real judge and the real service on 127.0.0.1, with a fake agent: no network, no AI."""
import factory

WEB = '''import json


def application(environ, start_response):
    if environ.get("PATH_INFO") == "/ping":
        status, body = "200 OK", json.dumps({"pong": True}).encode()
    else:
        status, body = "404 Not Found", json.dumps({"error": "not found"}).encode()
    start_response(status, [("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
    return [body]
'''

HIDDEN = '''import json
import os
import urllib.request


def test_ping():
    """GET /ping must answer pong."""
    with urllib.request.urlopen(os.environ["PRODUCT_URL"] + "/ping") as answer:
        assert json.loads(answer.read()) == {"pong": True}
'''

PLAN = {"summary": "A ping service.",
        "tasks": [{"name": "ping", "task": "Add GET /ping.", "ticket": "Add ping.", "hidden_tests": HIDDEN},
                  {"name": "ping-again", "task": "Keep GET /ping.", "ticket": "Keep ping.", "hidden_tests": HIDDEN}]}

ANSWER = {"ok": True, "said": "done", "seconds": 0, "cost": 0.0, "turns": 1, "steps": []}


def working_agent(prompt, workspace, log):
    (workspace / "app" / "web.py").write_text(WEB)
    return dict(ANSWER)


def lazy_agent(prompt, workspace, log):
    return dict(ANSWER)


def make_product(tmp_path, monkeypatch):
    here = tmp_path / "here"
    monkeypatch.setattr(factory, "HERE", here)
    monkeypatch.setattr(factory, "PROJECT", factory.PROJECT)
    product = tmp_path / "products" / "pinger"
    factory.write_plan(product, PLAN, "pinger", web=True)
    return here, product


def test_dry_run_of_a_web_build_passes_and_keeps_its_proof_in_the_product(tmp_path, monkeypatch):
    here, product = make_product(tmp_path, monkeypatch)
    (product / "logs" / "check").mkdir(parents=True)
    (product / "logs" / "check" / "01-ping.txt").write_text("from check_plan")
    monkeypatch.setattr(factory, "ask_agent", working_agent)

    results = factory.build(product, "task.md")

    assert [r["passed"] for r in results] == [True, True]
    assert [r["tries"] for r in results] == [1, 1]
    assert "pong" in (product / "project" / "app" / "web.py").read_text()
    for task in ("01-ping", "02-ping-again"):
        folder = product / "logs" / task
        names = {"try-1-change.diff", "try-1-visible.txt", "try-1-hidden.txt"}
        assert names <= {p.name for p in folder.iterdir()}
    assert "1 passed" in (product / "logs" / "01-ping" / "try-1-hidden.txt").read_text()
    assert "2 passed" in (product / "logs" / "02-ping-again" / "try-1-hidden.txt").read_text()  # old task judged too
    assert (product / "logs" / "check" / "01-ping.txt").read_text() == "from check_plan"
    assert (product / "RESULT.md").read_text() == "# Build result\n\n" + factory.report(results) + "\n"
    assert not (here / "out").exists()


def test_a_failed_build_stops_and_still_writes_its_result(tmp_path, monkeypatch):
    here, product = make_product(tmp_path, monkeypatch)
    monkeypatch.setattr(factory, "ask_agent", lazy_agent)
    monkeypatch.setattr(factory, "MAX_TRIES", 1)

    results = factory.build(product, "task.md")

    assert [r["task"] for r in results] == ["01-ping"]
    assert not results[0]["passed"]
    text = (product / "RESULT.md").read_text()
    assert text == "# Build result\n\n" + factory.report(results) + "\n" and "FAILED" in text
    assert (product / "logs" / "01-ping" / "try-1-hidden.txt").exists()
    assert not (product / "logs" / "02-ping-again").exists()
    assert "pong" not in (product / "project" / "app" / "web.py").read_text()
    assert not (here / "out").exists()


def fake_run_task_setup(tmp_path, monkeypatch, agent):
    task = tmp_path / "01-task"
    (task / "hidden").mkdir(parents=True)
    (task / "task.md").write_text("Do it.")
    workspace = tmp_path / "work"
    (workspace / "tests").mkdir(parents=True)
    monkeypatch.setattr(factory, "new_workspace", lambda t: workspace)
    monkeypatch.setattr(factory, "ask_agent", agent)
    monkeypatch.setattr(factory, "run", lambda *a, **k: factory.subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(factory, "pytest", lambda tests, ws, log, serve=None: (log.write_text("ok"), (1, 0, []))[1])
    return task


def test_run_task_without_logs_uses_here_at_run_time_and_makes_the_folder_first(tmp_path, monkeypatch):
    made = []
    task = fake_run_task_setup(tmp_path, monkeypatch, lambda p, ws, log: made.append(log) or dict(ANSWER))
    monkeypatch.setattr(factory, "HERE", tmp_path / "later")
    assert factory.run_task(task)["passed"]
    folder = tmp_path / "later" / "out" / "logs" / "01-task"
    assert made == [folder / "try-1-agent.txt"]
    assert {p.name for p in folder.iterdir()} == {"try-1-change.diff", "try-1-visible.txt", "try-1-hidden.txt"}


def test_run_task_with_logs_writes_there_and_tolerates_an_existing_folder(tmp_path, monkeypatch):
    made = []
    task = fake_run_task_setup(tmp_path, monkeypatch, lambda p, ws, log: made.append(log) or dict(ANSWER))
    monkeypatch.setattr(factory, "HERE", tmp_path / "here")
    logs = tmp_path / "product" / "logs" / "01-task"
    logs.mkdir(parents=True)
    (logs / "old.txt").write_text("keep")
    assert factory.run_task(task, logs=logs)["passed"]
    assert made == [logs / "try-1-agent.txt"]
    assert (logs / "try-1-change.diff").exists() and (logs / "old.txt").read_text() == "keep"
    assert not (tmp_path / "here").exists()


def test_build_gives_each_task_its_own_log_folder_in_the_product(tmp_path, monkeypatch):
    here, product = make_product(tmp_path, monkeypatch)
    workspace = tmp_path / "work"
    workspace.mkdir()
    seen = []

    def fake_run_task(task, text, hidden=None, serve=None, logs=None):
        seen.append((serve, logs))
        return {"task": task.name, "passed": True, "tries": 1, "seconds": 0, "cost": 0.0, "workspace": str(workspace)}
    monkeypatch.setattr(factory, "run_task", fake_run_task)
    factory.build(product, "task.md")
    assert seen == [("app.web:application", product / "logs" / "01-ping"),
                    ("app.web:application", product / "logs" / "02-ping-again")]
    assert (product / "RESULT.md").read_text().count("| Passed |") == 2
