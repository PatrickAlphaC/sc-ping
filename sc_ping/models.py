from dataclasses import dataclass, field


@dataclass
class Signer:
    name: str
    signal_username: str
    eth_address: str | None = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "signal_username": self.signal_username,
            "eth_address": self.eth_address,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Signer":
        return cls(
            name=data["name"],
            signal_username=data["signal_username"],
            eth_address=data.get("eth_address"),
        )


@dataclass
class Task:
    task_id: str
    deadline: str | None = None
    status: str = "pending"
    signatures: dict[str, str] = field(default_factory=dict)
    tx_hash: str | None = None  # ZKSync: the propose() tx hash

    def to_dict(self) -> dict:
        d = {
            "task_id": self.task_id,
            "deadline": self.deadline,
            "status": self.status,
            "signatures": self.signatures,
        }
        if self.tx_hash:
            d["tx_hash"] = self.tx_hash
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Task":
        return cls(
            task_id=data["task_id"],
            deadline=data.get("deadline"),
            status=data.get("status", "pending"),
            signatures=data.get("signatures", {}),
            tx_hash=data.get("tx_hash"),
        )


@dataclass
class Council:
    name: str
    type: str  # "optimism" or "zksync"
    # Optimism-specific
    repo: str = "ethereum-optimism/superchain-ops"
    tasks_path: str = "src/tasks/eth"
    # ZKSync-specific
    governor: str = ""
    rpc_url: str = "https://mainnet.era.zksync.io"
    zkgov_check_path: str = ""  # path to zkgov-check.sh

    def to_dict(self) -> dict:
        d: dict = {"name": self.name, "type": self.type}
        if self.type == "optimism":
            d["repo"] = self.repo
            d["tasks_path"] = self.tasks_path
        elif self.type == "zksync":
            d["governor"] = self.governor
            d["rpc_url"] = self.rpc_url
            if self.zkgov_check_path:
                d["zkgov_check_path"] = self.zkgov_check_path
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Council":
        return cls(
            name=data["name"],
            type=data["type"],
            repo=data.get("repo", cls.repo),
            tasks_path=data.get("tasks_path", cls.tasks_path),
            governor=data.get("governor", ""),
            rpc_url=data.get("rpc_url", cls.rpc_url),
            zkgov_check_path=data.get("zkgov_check_path", ""),
        )


@dataclass
class Config:
    signal_account: str = ""
    reminder_hours: int = 24
    councils: list[Council] = field(default_factory=list)

    def get_council(self, name: str) -> Council | None:
        for c in self.councils:
            if c.name == name:
                return c
        return None
