import pytest

import factory


def built(tmp_path):
    product = tmp_path / "rooms"
    (product / "project").mkdir(parents=True)
    (product / "tasks").mkdir()
    (product / "intent.md").write_text("intent")
    (product / "sample.md").write_text("sample")
    (product / ".DS_Store").write_text("x")
    (product / "idea.md").write_text("idea")
    return product


def test_restart_moves_the_plan_and_keeps_the_owner_files(tmp_path):
    product = built(tmp_path)
    archive = factory.restart(product)
    assert archive == tmp_path / "rooms-old-1"
    assert sorted(p.name for p in product.iterdir()) == [".DS_Store", "intent.md", "sample.md"]
    assert sorted(p.name for p in archive.iterdir()) == ["idea.md", "project", "tasks"]
    (product / "idea.md").write_text("again")    # a second build gets the next free name
    assert factory.restart(product) == tmp_path / "rooms-old-2"


@pytest.mark.parametrize("lesson, word", [("  ", "lesson"), ("x", "nothing"), ("x", "intent.md")])
def test_restart_refuses_before_moving(tmp_path, lesson, word):
    product = built(tmp_path)
    if word == "nothing":
        (product / "idea.md").unlink()
        (product / "project").rmdir()
        (product / "tasks").rmdir()
    if word == "intent.md":
        (product / "intent.md").unlink()
    before = sorted(p.name for p in product.iterdir())
    with pytest.raises(ValueError, match=word):
        factory.restart(product, lesson)
    assert sorted(p.name for p in product.iterdir()) == before
    assert not (tmp_path / "rooms-old-1").exists()
    assert not (product / "lessons.md").exists()


def test_restart_adds_the_lesson_without_touching_other_bytes(tmp_path):
    product = built(tmp_path)
    factory.restart(product, " too \n  slow\t")
    assert (product / "lessons.md").read_bytes() == b"- too slow\n"
    (product / "idea.md").write_text("i")
    factory.restart(product, "second")
    assert (product / "lessons.md").read_bytes() == b"- too slow\n- second\n"
    (product / "lessons.md").write_bytes(b"old\r\nno newline")
    (product / "idea.md").write_text("i")
    factory.restart(product, "third")
    assert (product / "lessons.md").read_bytes() == b"old\r\nno newline\n- third\n"


def test_restart_command(tmp_path, monkeypatch, capsys):
    product = built(tmp_path)
    monkeypatch.setattr("sys.argv", ["factory.py", "restart", str(product), "--lesson", "bad"])
    factory.main()
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("Moved the old plan and build to ") and "start" in out[1]
    monkeypatch.setattr("sys.argv", ["factory.py", "restart", str(product)])
    with pytest.raises(SystemExit, match="nothing"):
        factory.main()
