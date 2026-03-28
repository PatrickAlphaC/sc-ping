"""Tests for store module — JSON serialization round-trips."""

from sc_ping.models import Signer, Task
from sc_ping.store import (
    find_signer_by_signal,
    find_task,
    load_signers,
    load_tasks,
    save_signers,
    save_tasks,
    update_task,
)

COUNCIL = "test-council"


def test_signers_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    signers = [
        Signer(name="alice", signal_username="@alice.01", eth_address="0xabc"),
        Signer(name="bob", signal_username="@bob.42"),
    ]
    save_signers(COUNCIL, signers)
    loaded = load_signers(COUNCIL)
    assert len(loaded) == 2
    assert loaded[0].name == "alice"
    assert loaded[0].eth_address == "0xabc"
    assert loaded[1].eth_address is None


def test_tasks_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    tasks = [
        Task(task_id="045-test", deadline="2026-04-15", signatures={"alice": "0xdeadbeef"}),
    ]
    save_tasks(COUNCIL, tasks)
    loaded = load_tasks(COUNCIL)
    assert len(loaded) == 1
    assert loaded[0].task_id == "045-test"
    assert loaded[0].signatures["alice"] == "0xdeadbeef"


def test_load_empty(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    assert load_signers(COUNCIL) == []
    assert load_tasks(COUNCIL) == []


def test_find_task(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    save_tasks(COUNCIL, [Task(task_id="a"), Task(task_id="b")])
    assert find_task(COUNCIL, "a").task_id == "a"
    assert find_task(COUNCIL, "c") is None


def test_find_signer_by_signal(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    save_signers(COUNCIL, [Signer(name="alice", signal_username="@alice.01")])
    assert find_signer_by_signal(COUNCIL, "@alice.01").name == "alice"
    assert find_signer_by_signal(COUNCIL, "@unknown") is None


def test_update_task(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    save_tasks(COUNCIL, [Task(task_id="a"), Task(task_id="b")])
    task_a = find_task(COUNCIL, "a")
    task_a.deadline = "2026-05-01"
    update_task(COUNCIL, task_a)
    reloaded = find_task(COUNCIL, "a")
    assert reloaded.deadline == "2026-05-01"
    assert find_task(COUNCIL, "b").deadline is None


def test_separate_councils(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    save_signers("optimism", [Signer(name="alice", signal_username="@alice")])
    save_signers("zksync", [Signer(name="bob", signal_username="@bob")])
    assert len(load_signers("optimism")) == 1
    assert load_signers("optimism")[0].name == "alice"
    assert len(load_signers("zksync")) == 1
    assert load_signers("zksync")[0].name == "bob"
