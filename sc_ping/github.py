"""Poll the superchain-ops GitHub repo for task directories."""

import httpx

GITHUB_API = "https://api.github.com"


def fetch_task_ids(repo: str, tasks_path: str) -> list[str]:
    """Fetch task directory names from the GitHub Contents API.

    Args:
        repo: GitHub repo in "owner/repo" format.
        tasks_path: Path within repo to tasks directory.

    Returns:
        Sorted list of task directory names.
    """
    url = f"{GITHUB_API}/repos/{repo}/contents/{tasks_path}"
    resp = httpx.get(url, headers={"Accept": "application/vnd.github.v3+json"})
    resp.raise_for_status()

    entries = resp.json()
    task_ids = [
        entry["name"]
        for entry in entries
        if entry["type"] == "dir" and not entry["name"].startswith(".")
    ]
    return sorted(task_ids)
