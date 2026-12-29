import hashlib

import pytest

import factory
from test_build_needs_sample import fake_run_task, make_product
from test_start_intent import folder_with_intent, planner  # noqa: F401  (planner is a fixture)

SAMPLE = "THE SAMPLE\r\né\n".encode("utf-8")
DIGEST = hashlib.sha256(SAMPLE).hexdigest()


def test_start_records_sample_digest(tmp_path, planner):  # noqa: F811
    product = folder_with_intent(tmp_path)
    (product / "sample.md").write_bytes(SAMPLE)
    factory.start("rooms", "rooms", 1)
    assert (product / "plan-sample.txt").read_text().strip() == DIGEST
    factory.plan_gate(product)


def test_start_records_none_without_sample(tmp_path, planner):  # noqa: F811
    product = folder_with_intent(tmp_path)
    factory.start("rooms", "rooms", 1)
    assert (product / "plan-sample.txt").read_text().strip() == "none"
    with pytest.raises(ValueError):
        factory.plan_gate(product)


def test_start_without_intent_writes_no_record(tmp_path, planner):  # noqa: F811
    factory.start("rooms", "rooms", 1)
    assert not (tmp_path / "products" / "rooms" / "plan-sample.txt").exists()


def test_gate_without_record_returns(tmp_path):
    factory.plan_gate(tmp_path)


@pytest.mark.parametrize("record", [b"none", b"", b" \n", b"junk", b"\xff\xfe\x00", b"0" * 64, DIGEST.encode()[:-1]])
def test_gate_rejects_bad_record(tmp_path, record):
    (tmp_path / "sample.md").write_bytes(SAMPLE)
    (tmp_path / "plan-sample.txt").write_bytes(record)
    with pytest.raises(ValueError) as error:
        factory.plan_gate(tmp_path)
    assert "sample.md" in str(error.value) and "plan again" in str(error.value)


def test_gate_rejects_missing_sample_and_accepts_match(tmp_path):
    (tmp_path / "plan-sample.txt").write_bytes(DIGEST.encode() + b"\n")
    with pytest.raises(ValueError, match="plan again"):
        factory.plan_gate(tmp_path)
    (tmp_path / "sample.md").write_bytes(SAMPLE)
    factory.plan_gate(tmp_path)
    (tmp_path / "sample.md").write_bytes(SAMPLE + b" ")
    with pytest.raises(ValueError):
        factory.plan_gate(tmp_path)


def test_build_refuses_stale_plan_before_anything(tmp_path, monkeypatch):
    product = make_product(tmp_path)
    (product / "sample.md").write_bytes(SAMPLE)
    (product / "plan-sample.txt").write_text("none\n")
    calls = []
    monkeypatch.setattr(factory, "run_task", fake_run_task(calls))
    monkeypatch.setattr(factory, "PROJECT", None)
    with pytest.raises(SystemExit) as stop:
        factory.build(product, "x")
    assert "plan again" in str(stop.value.code)
    assert calls == [] and factory.PROJECT is None
