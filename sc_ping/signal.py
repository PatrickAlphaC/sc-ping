"""Signal messaging via signal-cli subprocess."""

import json
import re
import subprocess
from dataclasses import dataclass

# Ethereum signatures: 65 bytes = 130 hex chars, with 0x prefix
SIG_PATTERN = re.compile(r"0x[0-9a-fA-F]{130,}")


@dataclass
class IncomingMessage:
    sender: str
    body: str
    timestamp: int


def send_message(account: str, recipient: str, text: str) -> None:
    """Send a Signal message via signal-cli.

    Args:
        account: Bot's phone number (e.g. "+15551234567").
        recipient: Recipient's phone number or username (e.g. "alice.01").
        text: Message body.
    """
    cmd = ["signal-cli", "-a", account, "send", "-m", text]
    if recipient.startswith("+"):
        cmd.append(recipient)
    else:
        # signal-cli uses --username flag for usernames
        username = recipient.removeprefix("@")
        cmd.extend(["--username", username])
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        err = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"signal-cli send failed: {err}")


def receive_messages(account: str) -> list[IncomingMessage]:
    """Receive pending Signal messages via signal-cli.

    Args:
        account: Bot's phone number.

    Returns:
        List of incoming messages with sender, body, and timestamp.
    """
    result = subprocess.run(
        ["signal-cli", "-a", account, "receive", "--json"],
        capture_output=True,
        text=True,
        check=True,
    )

    messages = []
    for line in result.stdout.strip().splitlines():
        if not line:
            continue
        envelope = json.loads(line)
        data_msg = envelope.get("envelope", {}).get("dataMessage")
        if not data_msg or not data_msg.get("message"):
            continue
        sender = envelope["envelope"].get("source", "")
        messages.append(
            IncomingMessage(
                sender=sender,
                body=data_msg["message"],
                timestamp=data_msg.get("timestamp", 0),
            )
        )
    return messages


def parse_signature(text: str) -> str | None:
    """Extract a hex signature from a message body.

    Returns:
        The first hex signature found, or None.
    """
    match = SIG_PATTERN.search(text)
    return match.group(0) if match else None
