"""Tests for ZKSync module — RPC mocking and proposal parsing."""

from unittest.mock import MagicMock, patch

from sc_ping.zksync import (
    ACTIONABLE_STATES,
    fetch_actionable_proposals,
    fetch_proposals,
    get_proposal_state,
    run_zkgov_check,
)


def _mock_rpc_response(result):
    resp = MagicMock()
    resp.json.return_value = {"jsonrpc": "2.0", "result": result, "id": 1}
    resp.raise_for_status = MagicMock()
    return resp


def test_fetch_proposals():
    logs = [
        {
            "data": "0xabc123",
            "topics": ["0x712ae1..."],
            "transactionHash": "0xtx1",
            "blockNumber": "0xa",
        },
        {
            "data": "0xdef456",
            "topics": ["0x712ae1..."],
            "transactionHash": "0xtx2",
            "blockNumber": "0xb",
        },
    ]
    with patch("sc_ping.zksync.httpx.post", return_value=_mock_rpc_response(logs)):
        proposals = fetch_proposals("https://rpc", "0xgov")
    assert len(proposals) == 2
    assert proposals[0].proposal_id == "0xabc123"
    assert proposals[0].tx_hash == "0xtx1"
    assert proposals[0].block_number == 10
    assert proposals[1].tx_hash == "0xtx2"


def test_get_proposal_state():
    with patch(
        "sc_ping.zksync.httpx.post",
        return_value=_mock_rpc_response(
            "0x0000000000000000000000000000000000000000000000000000000000000007"
        ),
    ):
        state = get_proposal_state("https://rpc", "0xgov", "0xabc123")
    assert state == 7


def test_get_proposal_state_active():
    with patch(
        "sc_ping.zksync.httpx.post",
        return_value=_mock_rpc_response(
            "0x0000000000000000000000000000000000000000000000000000000000000001"
        ),
    ):
        state = get_proposal_state("https://rpc", "0xgov", "0xabc123")
    assert state == 1
    assert state in ACTIONABLE_STATES


def test_fetch_actionable_proposals():
    logs = [
        {"data": "0xaaa", "topics": [], "transactionHash": "0xtx1", "blockNumber": "0x1"},
        {"data": "0xbbb", "topics": [], "transactionHash": "0xtx2", "blockNumber": "0x2"},
    ]
    call_count = 0

    def mock_post(url, json=None, **kwargs):
        nonlocal call_count
        call_count += 1
        if json["method"] == "eth_getLogs":
            return _mock_rpc_response(logs)
        # state calls: first returns Active (1), second returns Executed (7)
        if call_count == 2:
            return _mock_rpc_response("0x" + "0" * 63 + "1")
        return _mock_rpc_response("0x" + "0" * 63 + "7")

    with patch("sc_ping.zksync.httpx.post", side_effect=mock_post):
        result = fetch_actionable_proposals("https://rpc", "0xgov")

    assert len(result) == 1
    assert result[0]["proposal_id"] == "0xaaa"
    assert result[0]["tx_hash"] == "0xtx1"
    assert result[0]["state_name"] == "Active"


def test_run_zkgov_check():
    mock_result = MagicMock()
    mock_result.stdout = "Proposal ID: 0xabc\n"

    with patch("sc_ping.zksync.subprocess.run", return_value=mock_result) as mock_run:
        output = run_zkgov_check("/path/to/zkgov-check.sh", "get-zk-id", "0xtx", "https://rpc")

    assert output == "Proposal ID: 0xabc\n"
    mock_run.assert_called_once()
    cmd = mock_run.call_args[0][0]
    assert cmd[0] == "/path/to/zkgov-check.sh"
    assert cmd[1] == "get-zk-id"
    assert cmd[2] == "0xtx"
    assert "--rpc-url" in cmd
