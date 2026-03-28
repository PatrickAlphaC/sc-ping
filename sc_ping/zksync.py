"""Poll the ZKSync Protocol Governor for proposals."""

import subprocess
from dataclasses import dataclass

import httpx

# Event topic for ProposalCreated on the ZK Protocol Governor
PROPOSAL_CREATED_TOPIC = "0x712ae1383f79ac853f8d882153778e0260ef8f03b504e2866e0593e04d2b291f"

PROPOSAL_STATES = {
    0: "Pending",
    1: "Active",
    2: "Canceled",
    3: "Defeated",
    4: "Succeeded",
    5: "Queued",
    6: "Expired",
    7: "Executed",
}

# States that mean "needs SC attention"
ACTIONABLE_STATES = {0, 1, 4, 5}


def _rpc_call(rpc_url: str, method: str, params: list) -> dict:
    """Make a JSON-RPC call."""
    resp = httpx.post(
        rpc_url,
        json={"jsonrpc": "2.0", "method": method, "params": params, "id": 1},
    )
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        msg = data["error"].get("message", str(data["error"]))
        raise RuntimeError(f"RPC error: {msg}")
    return data["result"]


@dataclass
class ProposalInfo:
    proposal_id: str
    tx_hash: str
    block_number: int


def fetch_proposals(rpc_url: str, governor: str) -> list[ProposalInfo]:
    """Fetch all proposals from ProposalCreated events.

    Args:
        rpc_url: ZKSync ERA JSON-RPC endpoint.
        governor: Governor contract address.

    Returns:
        List of ProposalInfo with proposal_id, tx_hash, and block_number.
    """
    logs = _rpc_call(
        rpc_url,
        "eth_getLogs",
        [
            {
                "address": governor,
                "topics": [PROPOSAL_CREATED_TOPIC],
                "fromBlock": "0x0",
                "toBlock": "latest",
            }
        ],
    )
    return [
        ProposalInfo(
            proposal_id=log["data"],
            tx_hash=log["transactionHash"],
            block_number=int(log["blockNumber"], 16),
        )
        for log in logs
    ]


def get_proposal_state(rpc_url: str, governor: str, proposal_id: str) -> int:
    """Get the state of a proposal.

    Args:
        rpc_url: ZKSync ERA JSON-RPC endpoint.
        governor: Governor contract address.
        proposal_id: Proposal ID (hex string, with or without 0x prefix).

    Returns:
        State as integer (see PROPOSAL_STATES).
    """
    # state(uint256) selector = 0x3e4f49e6
    pid = proposal_id.removeprefix("0x")
    result = _rpc_call(
        rpc_url,
        "eth_call",
        [{"to": governor, "data": f"0x3e4f49e6{pid}"}, "latest"],
    )
    return int(result, 16)


def fetch_actionable_proposals(rpc_url: str, governor: str) -> list[dict]:
    """Fetch proposals that need Security Council attention.

    Returns:
        List of dicts with 'proposal_id', 'tx_hash', 'state', and 'state_name'.
    """
    proposals = fetch_proposals(rpc_url, governor)
    actionable = []
    for p in proposals:
        state = get_proposal_state(rpc_url, governor, p.proposal_id)
        if state in ACTIONABLE_STATES:
            actionable.append(
                {
                    "proposal_id": p.proposal_id,
                    "tx_hash": p.tx_hash,
                    "state": state,
                    "state_name": PROPOSAL_STATES.get(state, "Unknown"),
                }
            )
    return actionable


def run_zkgov_check(zkgov_path: str, command: str, tx_hash: str, rpc_url: str) -> str:
    """Shell out to zkgov-check.sh for detailed proposal info.

    Args:
        zkgov_path: Path to zkgov-check.sh.
        command: One of 'get-zk-id', 'get-upgrades', 'get-eth-id'.
        tx_hash: The propose() transaction hash.
        rpc_url: ZKSync RPC URL.

    Returns:
        The tool's stdout output.
    """
    result = subprocess.run(
        [zkgov_path, command, tx_hash, "--rpc-url", rpc_url],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout
