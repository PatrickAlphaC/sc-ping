"""Read/write JSON state files for signers and tasks, scoped by council."""

import json
from pathlib import Path

from sc_ping.models import Signer, Task

DATA_DIR = Path.home() / ".sc-ping"


def ensure_data_dir(council: str | None = None) -> Path:
    """Ensure the data directory (and optional council subdirectory) exists."""
    path = DATA_DIR / council if council else DATA_DIR
    path.mkdir(parents=True, exist_ok=True)
    return path


def _signers_path(council: str) -> Path:
    return DATA_DIR / council / "signers.json"


def _tasks_path(council: str) -> Path:
    return DATA_DIR / council / "tasks.json"


def load_signers(council: str) -> list[Signer]:
    path = _signers_path(council)
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    return [Signer.from_dict(s) for s in data]


def save_signers(council: str, signers: list[Signer]) -> None:
    ensure_data_dir(council)
    path = _signers_path(council)
    path.write_text(json.dumps([s.to_dict() for s in signers], indent=2) + "\n")


def load_tasks(council: str) -> list[Task]:
    path = _tasks_path(council)
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    return [Task.from_dict(t) for t in data]


def save_tasks(council: str, tasks: list[Task]) -> None:
    ensure_data_dir(council)
    path = _tasks_path(council)
    path.write_text(json.dumps([t.to_dict() for t in tasks], indent=2) + "\n")


def find_task(council: str, task_id: str) -> Task | None:
    for task in load_tasks(council):
        if task.task_id == task_id:
            return task
    return None


def find_signer_by_signal(council: str, signal_username: str) -> Signer | None:
    for signer in load_signers(council):
        if signer.signal_username == signal_username:
            return signer
    return None


def update_task(council: str, updated: Task) -> None:
    """Replace a task in the store by task_id."""
    tasks = load_tasks(council)
    tasks = [updated if t.task_id == updated.task_id else t for t in tasks]
    save_tasks(council, tasks)
