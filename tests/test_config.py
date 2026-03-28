"""Tests for config module — TOML serialization round-trips."""

from sc_ping.config import load_config, save_config
from sc_ping.models import Config, Council


def test_config_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    monkeypatch.setattr("sc_ping.config.DATA_DIR", tmp_path)

    config = Config(
        signal_account="+15551234567",
        reminder_hours=12,
        councils=[
            Council(name="optimism", type="optimism", repo="my/repo", tasks_path="tasks"),
            Council(
                name="zksync",
                type="zksync",
                governor="0xabc123",
                rpc_url="https://rpc.example.com",
            ),
        ],
    )
    save_config(config)
    loaded = load_config()
    assert loaded.signal_account == "+15551234567"
    assert loaded.reminder_hours == 12
    assert len(loaded.councils) == 2
    assert loaded.councils[0].name == "optimism"
    assert loaded.councils[0].repo == "my/repo"
    assert loaded.councils[1].name == "zksync"
    assert loaded.councils[1].governor == "0xabc123"


def test_config_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    monkeypatch.setattr("sc_ping.config.DATA_DIR", tmp_path)

    config = load_config()
    assert config.signal_account == ""
    assert config.reminder_hours == 24
    assert config.councils == []


def test_get_council(tmp_path, monkeypatch):
    monkeypatch.setattr("sc_ping.store.DATA_DIR", tmp_path)
    monkeypatch.setattr("sc_ping.config.DATA_DIR", tmp_path)

    config = Config(
        councils=[
            Council(name="optimism", type="optimism"),
            Council(name="zksync", type="zksync", governor="0xgov"),
        ],
    )
    assert config.get_council("optimism").type == "optimism"
    assert config.get_council("zksync").governor == "0xgov"
    assert config.get_council("nonexistent") is None
