"""Load/save ~/.sc-ping/config.toml."""

import tomllib
from pathlib import Path

from sc_ping.models import Config, Council
from sc_ping.store import DATA_DIR, ensure_data_dir


def _config_path() -> Path:
    return DATA_DIR / "config.toml"


def load_config() -> Config:
    path = _config_path()
    if not path.exists():
        return Config()
    data = tomllib.loads(path.read_text())
    councils = [Council.from_dict(c) for c in data.get("councils", [])]
    return Config(
        signal_account=data.get("signal_account", ""),
        reminder_hours=data.get("reminder_hours", 24),
        councils=councils,
    )


def save_config(config: Config) -> None:
    ensure_data_dir()
    path = _config_path()
    lines = [
        f'signal_account = "{config.signal_account}"',
        f"reminder_hours = {config.reminder_hours}",
    ]
    for council in config.councils:
        lines.append("")
        lines.append("[[councils]]")
        lines.append(f'name = "{council.name}"')
        lines.append(f'type = "{council.type}"')
        if council.type == "optimism":
            lines.append(f'repo = "{council.repo}"')
            lines.append(f'tasks_path = "{council.tasks_path}"')
        elif council.type == "zksync":
            lines.append(f'governor = "{council.governor}"')
            lines.append(f'rpc_url = "{council.rpc_url}"')
            if council.zkgov_check_path:
                lines.append(f'zkgov_check_path = "{council.zkgov_check_path}"')
    lines.append("")
    path.write_text("\n".join(lines))
