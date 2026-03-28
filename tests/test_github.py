"""Tests for GitHub polling — mock httpx responses."""

from unittest.mock import MagicMock, patch

from sc_ping.github import fetch_task_ids

MOCK_RESPONSE = [
    {"name": "001-task-a", "type": "dir"},
    {"name": "002-task-b", "type": "dir"},
    {"name": ".hidden", "type": "dir"},
    {"name": "README.md", "type": "file"},
]


def test_fetch_task_ids():
    mock_resp = MagicMock()
    mock_resp.json.return_value = MOCK_RESPONSE
    mock_resp.raise_for_status = MagicMock()

    with patch("sc_ping.github.httpx.get", return_value=mock_resp) as mock_get:
        result = fetch_task_ids("owner/repo", "src/tasks")

    assert result == ["001-task-a", "002-task-b"]
    mock_get.assert_called_once()
    url = mock_get.call_args[0][0]
    assert "owner/repo" in url
    assert "src/tasks" in url


def test_fetch_task_ids_empty():
    mock_resp = MagicMock()
    mock_resp.json.return_value = []
    mock_resp.raise_for_status = MagicMock()

    with patch("sc_ping.github.httpx.get", return_value=mock_resp):
        result = fetch_task_ids("owner/repo", "src/tasks")

    assert result == []
