"""Tests for Signal module — subprocess mocking and signature parsing."""

import json
from unittest.mock import MagicMock, patch

from sc_ping.signal import parse_signature, receive_messages, send_message


def test_parse_signature_valid():
    sig = "0x" + "ab" * 65  # 130 hex chars
    assert parse_signature(f"here is my sig: {sig}") == sig


def test_parse_signature_short():
    assert parse_signature("0xdeadbeef") is None


def test_parse_signature_no_hex():
    assert parse_signature("just some text") is None


def test_parse_signature_embedded():
    sig = "0x" + "ff" * 65
    text = f"signed task 045:\n{sig}\nthanks"
    assert parse_signature(text) == sig


def test_send_message():
    with patch("sc_ping.signal.subprocess.run") as mock_run:
        send_message("+1555bot", "@alice.01", "hello")
    mock_run.assert_called_once()
    cmd = mock_run.call_args[0][0]
    assert "signal-cli" in cmd
    assert "+1555bot" in cmd
    assert "@alice.01" in cmd
    assert "hello" in cmd


def test_receive_messages():
    envelope = {
        "envelope": {
            "source": "@alice.01",
            "dataMessage": {
                "message": "0x" + "ab" * 65,
                "timestamp": 1234567890,
            },
        }
    }
    mock_result = MagicMock()
    mock_result.stdout = json.dumps(envelope) + "\n"

    with patch("sc_ping.signal.subprocess.run", return_value=mock_result):
        messages = receive_messages("+1555bot")

    assert len(messages) == 1
    assert messages[0].sender == "@alice.01"
    assert messages[0].body.startswith("0x")


def test_receive_messages_empty():
    mock_result = MagicMock()
    mock_result.stdout = ""

    with patch("sc_ping.signal.subprocess.run", return_value=mock_result):
        messages = receive_messages("+1555bot")

    assert messages == []


def test_receive_messages_skips_non_data():
    envelope = {
        "envelope": {
            "source": "@alice.01",
            "receiptMessage": {"type": "DELIVERY"},
        }
    }
    mock_result = MagicMock()
    mock_result.stdout = json.dumps(envelope) + "\n"

    with patch("sc_ping.signal.subprocess.run", return_value=mock_result):
        messages = receive_messages("+1555bot")

    assert messages == []
