"""CLI entrypoint — argparse subcommands for sc-ping."""

import argparse
import readline  # noqa: F401 — enables arrow keys in input()
import sys

from sc_ping.config import load_config, save_config
from sc_ping.github import fetch_task_ids
from sc_ping.models import Council, Signer, Task
from sc_ping.signal import parse_signature, receive_messages, send_message
from sc_ping.store import (
    find_signer_by_signal,
    find_task,
    load_signers,
    load_tasks,
    save_signers,
    save_tasks,
    update_task,
)
from sc_ping.zksync import fetch_actionable_proposals, run_zkgov_check


def _require_council(args: argparse.Namespace) -> str:
    """Resolve and validate the --council flag."""
    config = load_config()
    name = args.council
    if not name:
        if len(config.councils) == 1:
            return config.councils[0].name
        if not config.councils:
            print("Error: no councils configured. Run 'sc-ping init'.", file=sys.stderr)
            sys.exit(1)
        names = ", ".join(c.name for c in config.councils)
        print(f"Error: --council required. Available: {names}", file=sys.stderr)
        sys.exit(1)
    if not config.get_council(name):
        names = ", ".join(c.name for c in config.councils)
        print(f"Error: council '{name}' not found. Available: {names}", file=sys.stderr)
        sys.exit(1)
    return name


def _require_signal(config) -> str:
    """Ensure signal_account is configured."""
    if not config.signal_account:
        print("Error: no signal_account configured. Run 'sc-ping init'.", file=sys.stderr)
        sys.exit(1)
    return config.signal_account


def cmd_init(args: argparse.Namespace) -> None:
    """Interactive setup — create ~/.sc-ping/ with config."""
    config = load_config()

    account = input(
        f"Signal account phone number, e.g. +12125551234 [{config.signal_account or '+1...'}]: "
    ).strip()
    if account:
        if not account.startswith("+"):
            account = f"+{account}"
            print(f"  (Normalized to {account})")
        config.signal_account = account

    # Add councils interactively
    while True:
        add = input("\nAdd a council? [y/N]: ").strip().lower()
        if add != "y":
            break

        name = input("  Council name (e.g. optimism, zksync): ").strip()
        ctype = input("  Type [optimism/zksync]: ").strip()
        if ctype not in ("optimism", "zksync"):
            print("  Error: type must be 'optimism' or 'zksync'")
            continue

        council = Council(name=name, type=ctype)
        if ctype == "optimism":
            repo = input(f"  GitHub repo [{council.repo}]: ").strip()
            if repo:
                council.repo = repo
            path = input(f"  Tasks path [{council.tasks_path}]: ").strip()
            if path:
                council.tasks_path = path
        elif ctype == "zksync":
            gov = input("  Governor contract address: ").strip()
            if gov:
                council.governor = gov
            rpc = input(f"  RPC URL [{council.rpc_url}]: ").strip()
            if rpc:
                council.rpc_url = rpc
            zkgov = input("  Path to zkgov-check.sh (optional): ").strip()
            if zkgov:
                council.zkgov_check_path = zkgov

        # Replace if same name exists, otherwise append
        config.councils = [c for c in config.councils if c.name != name]
        config.councils.append(council)
        print(f"  Added council: {name} ({ctype})")

    save_config(config)
    print("Config saved to ~/.sc-ping/config.toml")


def cmd_councils(args: argparse.Namespace) -> None:
    """List configured councils."""
    config = load_config()
    if not config.councils:
        print("No councils configured. Run 'sc-ping init'.")
        return
    for c in config.councils:
        if c.type == "optimism":
            print(f"  {c.name}  [optimism]  {c.repo}/{c.tasks_path}")
        elif c.type == "zksync":
            print(f"  {c.name}  [zksync]  governor={c.governor[:18]}...")


def cmd_signers(args: argparse.Namespace) -> None:
    """List all configured signers for a council."""
    council = _require_council(args)
    signers = load_signers(council)
    if not signers:
        print(f"No signers for '{council}'. Use 'sc-ping signer add'.")
        return
    print(f"Signers for {council}:")
    for s in signers:
        addr = f" ({s.eth_address})" if s.eth_address else ""
        print(f"  {s.name}  {s.signal_username}{addr}")


def cmd_signer_add(args: argparse.Namespace) -> None:
    """Add a signer to a council."""
    council = _require_council(args)
    signers = load_signers(council)
    for s in signers:
        if s.name == args.name:
            print(f"Error: signer '{args.name}' already exists.", file=sys.stderr)
            sys.exit(1)

    signer = Signer(
        name=args.name,
        signal_username=args.signal_username,
        eth_address=args.address,
    )
    signers.append(signer)
    save_signers(council, signers)
    print(f"Added signer to {council}: {signer.name} ({signer.signal_username})")


def cmd_signer_rm(args: argparse.Namespace) -> None:
    """Remove a signer from a council."""
    council = _require_council(args)
    signers = load_signers(council)
    new_signers = [s for s in signers if s.name != args.name]
    if len(new_signers) == len(signers):
        print(f"Error: signer '{args.name}' not found.", file=sys.stderr)
        sys.exit(1)
    save_signers(council, new_signers)
    print(f"Removed signer from {council}: {args.name}")


def cmd_tasks(args: argparse.Namespace) -> None:
    """List all tracked tasks for a council."""
    council = _require_council(args)
    tasks = load_tasks(council)
    signers = load_signers(council)
    if not tasks:
        print(f"No tasks for '{council}'. Use 'sc-ping sync' or 'sc-ping task add'.")
        return
    print(f"Tasks for {council}:")
    for t in tasks:
        signed = len(t.signatures)
        total = len(signers)
        deadline = t.deadline or "no deadline"
        print(f"  [{t.status}] {t.task_id}  {signed}/{total} signed  ({deadline})")


def cmd_task_add(args: argparse.Namespace) -> None:
    """Manually add a task to a council."""
    council = _require_council(args)
    tasks = load_tasks(council)
    if any(t.task_id == args.task_id for t in tasks):
        print(f"Error: task '{args.task_id}' already tracked.", file=sys.stderr)
        sys.exit(1)

    task = Task(task_id=args.task_id, deadline=args.deadline)
    tasks.append(task)
    save_tasks(council, tasks)
    suffix = f" (deadline: {task.deadline})" if task.deadline else ""
    print(f"Added task to {council}: {task.task_id}{suffix}")


def cmd_task_deadline(args: argparse.Namespace) -> None:
    """Set or update a task's deadline."""
    council = _require_council(args)
    task = find_task(council, args.task_id)
    if not task:
        print(f"Error: task '{args.task_id}' not found.", file=sys.stderr)
        sys.exit(1)
    task.deadline = args.date
    update_task(council, task)
    print(f"Deadline for {task.task_id} set to {task.deadline}")


def cmd_status(args: argparse.Namespace) -> None:
    """Show detailed signing status."""
    council = _require_council(args)
    signers = load_signers(council)
    tasks = load_tasks(council)

    if args.task_id:
        tasks = [t for t in tasks if t.task_id == args.task_id]
        if not tasks:
            print(f"Error: task '{args.task_id}' not found.", file=sys.stderr)
            sys.exit(1)

    for task in tasks:
        deadline = task.deadline or "no deadline"
        print(f"\n{task.task_id}  [{task.status}]  deadline: {deadline}")
        for signer in signers:
            sig = task.signatures.get(signer.name)
            mark = "+" if sig else "-"
            sig_preview = f"  {sig[:18]}..." if sig else ""
            print(f"  [{mark}] {signer.name}{sig_preview}")


def _sync_optimism(council_cfg: Council, council: str) -> None:
    """Sync tasks from GitHub for an Optimism council."""
    existing = {t.task_id for t in load_tasks(council)}
    print(f"Fetching tasks from {council_cfg.repo}/{council_cfg.tasks_path}...")
    remote_ids = fetch_task_ids(council_cfg.repo, council_cfg.tasks_path)

    new_ids = [tid for tid in remote_ids if tid not in existing]
    if not new_ids:
        print("No new tasks found.")
        return

    tasks = load_tasks(council)
    for tid in new_ids:
        print(f"  New task: {tid}")
        tasks.append(Task(task_id=tid))
    save_tasks(council, tasks)
    print(f"Added {len(new_ids)} new task(s).")


def _sync_zksync(council_cfg: Council, council: str) -> None:
    """Sync proposals from the ZKSync governor contract."""
    existing = {t.task_id for t in load_tasks(council)}
    print(f"Fetching proposals from governor {council_cfg.governor[:18]}...")
    proposals = fetch_actionable_proposals(council_cfg.rpc_url, council_cfg.governor)

    new_proposals = [p for p in proposals if p["proposal_id"] not in existing]
    if not new_proposals:
        print("No new actionable proposals found.")
        return

    tasks = load_tasks(council)
    for p in new_proposals:
        pid = p["proposal_id"]
        state = p["state_name"]
        print(f"  New proposal: {pid[:18]}... [{state}]")
        tasks.append(Task(task_id=pid, tx_hash=p.get("tx_hash")))
    save_tasks(council, tasks)
    print(f"Added {len(new_proposals)} new proposal(s).")


def cmd_sync(args: argparse.Namespace) -> None:
    """Poll for new tasks/proposals depending on council type."""
    council = _require_council(args)
    config = load_config()
    council_cfg = config.get_council(council)

    if council_cfg.type == "optimism":
        _sync_optimism(council_cfg, council)
    elif council_cfg.type == "zksync":
        _sync_zksync(council_cfg, council)
    else:
        print(f"Error: unknown council type '{council_cfg.type}'", file=sys.stderr)
        sys.exit(1)


def cmd_details(args: argparse.Namespace) -> None:
    """Show detailed upgrade info for a ZKSync proposal via zkgov-check.sh."""
    council = _require_council(args)
    config = load_config()
    council_cfg = config.get_council(council)

    if council_cfg.type != "zksync":
        print("Error: 'details' only works for zksync councils.", file=sys.stderr)
        sys.exit(1)

    if not council_cfg.zkgov_check_path:
        print(
            "Error: zkgov_check_path not set. Add it to config.toml or run 'sc-ping init'.",
            file=sys.stderr,
        )
        sys.exit(1)

    task = find_task(council, args.task_id)
    if not task:
        print(f"Error: task '{args.task_id}' not found.", file=sys.stderr)
        sys.exit(1)

    if not task.tx_hash:
        print(f"Error: no tx_hash stored for task '{args.task_id}'.", file=sys.stderr)
        sys.exit(1)

    command = args.zkgov_command or "get-upgrades"
    output = run_zkgov_check(
        council_cfg.zkgov_check_path, command, task.tx_hash, council_cfg.rpc_url
    )
    print(output)


def cmd_ping(args: argparse.Namespace) -> None:
    """Send Signal DMs to unsigned signers for a task."""
    council = _require_council(args)
    config = load_config()
    account = _require_signal(config)

    task = find_task(council, args.task_id)
    if not task:
        print(f"Error: task '{args.task_id}' not found.", file=sys.stderr)
        sys.exit(1)

    signers = load_signers(council)
    unsigned = [s for s in signers if s.name not in task.signatures]

    if not unsigned:
        print(f"All signers have signed {task.task_id}.")
        return

    deadline = task.deadline or "no deadline set"
    total = len(signers)
    signed = len(task.signatures)

    for signer in unsigned:
        msg = (
            f"[{council}] Signing task: {task.task_id}\n"
            f"Deadline: {deadline}\n"
            f"Progress: {signed}/{total} signed\n"
            f"Please run `just sign` and send the hex signature here."
        )
        if args.dry_run:
            print(f"  [dry-run] Would send to {signer.name} ({signer.signal_username})")
        else:
            send_message(account, signer.signal_username, msg)
            print(f"  Pinged {signer.name} ({signer.signal_username})")


def cmd_receive(args: argparse.Namespace) -> None:
    """Check signal-cli inbox and parse signatures."""
    config = load_config()
    account = _require_signal(config)

    messages = receive_messages(account)
    if not messages:
        print("No new messages.")
        return

    # Try to match signatures across all councils
    for council_cfg in config.councils:
        council = council_cfg.name
        tasks = load_tasks(council)
        pending = [t for t in tasks if t.status == "pending"]

        for msg in messages:
            signer = find_signer_by_signal(council, msg.sender)
            if not signer:
                continue

            sig = parse_signature(msg.body)
            if not sig:
                continue

            for task in pending:
                if signer.name not in task.signatures:
                    task.signatures[signer.name] = sig
                    update_task(council, task)
                    print(f"  [{council}] Recorded sig from {signer.name} for {task.task_id}")
                    send_message(
                        account,
                        signer.signal_username,
                        f"Received your signature for {task.task_id} ({council}). Thanks!",
                    )
                    break


def cmd_remind(args: argparse.Namespace) -> None:
    """Auto-ping unsigned signers for all pending tasks across all councils."""
    config = load_config()
    account = _require_signal(config)

    for council_cfg in config.councils:
        council = council_cfg.name
        tasks = load_tasks(council)
        signers = load_signers(council)

        for task in tasks:
            if task.status != "pending":
                continue

            unsigned = [s for s in signers if s.name not in task.signatures]
            if not unsigned:
                continue

            deadline = task.deadline or "no deadline"
            signed = len(task.signatures)
            total = len(signers)

            for signer in unsigned:
                msg = (
                    f"[{council}] Reminder: {task.task_id} needs your signature.\n"
                    f"Deadline: {deadline}\n"
                    f"Progress: {signed}/{total} signed."
                )
                if args.dry_run:
                    print(
                        f"  [{council}] [dry-run] Would remind"
                        f" {signer.name} about {task.task_id}"
                    )
                else:
                    send_message(account, signer.signal_username, msg)
                    print(f"  [{council}] Reminded {signer.name} about {task.task_id}")


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse parser with all subcommands."""
    parser = argparse.ArgumentParser(
        prog="sc-ping",
        description="Security Council signing coordinator via Signal",
    )
    parser.add_argument(
        "--council",
        "-c",
        help="Council name (required if multiple councils configured)",
        default=None,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    sub.add_parser("init", help="Interactive setup")

    # councils
    sub.add_parser("councils", help="List configured councils")

    # signers
    sub.add_parser("signers", help="List configured signers")

    # signer add/rm
    signer_sub = sub.add_parser("signer", help="Manage signers")
    signer_cmd = signer_sub.add_subparsers(dest="signer_command", required=True)

    add_p = signer_cmd.add_parser("add", help="Add a signer")
    add_p.add_argument("name", help="Signer display name")
    add_p.add_argument("signal_username", help="Signal username or phone number")
    add_p.add_argument("--address", help="Ethereum address", default=None)

    rm_p = signer_cmd.add_parser("rm", help="Remove a signer")
    rm_p.add_argument("name", help="Signer name to remove")

    # tasks
    sub.add_parser("tasks", help="List all tracked tasks")

    # task add/deadline
    task_sub = sub.add_parser("task", help="Manage tasks")
    task_cmd = task_sub.add_subparsers(dest="task_command", required=True)

    add_t = task_cmd.add_parser("add", help="Add a task")
    add_t.add_argument("task_id", help="Task identifier")
    add_t.add_argument("--deadline", help="Deadline date (YYYY-MM-DD)", default=None)

    dl_p = task_cmd.add_parser("deadline", help="Set task deadline")
    dl_p.add_argument("task_id", help="Task identifier")
    dl_p.add_argument("date", help="Deadline date (YYYY-MM-DD)")

    # status
    status_p = sub.add_parser("status", help="Show signing status")
    status_p.add_argument("task_id", nargs="?", help="Task ID (or all tasks)")

    # sync
    sub.add_parser("sync", help="Poll for new tasks/proposals")

    # details (zksync only)
    details_p = sub.add_parser("details", help="Show upgrade details (zksync)")
    details_p.add_argument("task_id", help="Task/proposal ID")
    details_p.add_argument(
        "--zkgov-command",
        choices=["get-zk-id", "get-upgrades", "get-eth-id"],
        default=None,
        help="zkgov-check.sh command (default: get-upgrades)",
    )

    # ping
    ping_p = sub.add_parser("ping", help="Ping unsigned signers for a task")
    ping_p.add_argument("task_id", help="Task to ping about")
    ping_p.add_argument("--dry-run", action="store_true", help="Show what would be sent")

    # receive
    sub.add_parser("receive", help="Check Signal inbox for signatures")

    # remind
    remind_p = sub.add_parser("remind", help="Remind all unsigned signers")
    remind_p.add_argument("--dry-run", action="store_true", help="Show what would be sent")

    return parser


_SIGNER_DISPATCH = {"add": cmd_signer_add, "rm": cmd_signer_rm}
_TASK_DISPATCH = {"add": cmd_task_add, "deadline": cmd_task_deadline}

DISPATCH = {
    "init": cmd_init,
    "councils": cmd_councils,
    "signers": cmd_signers,
    "signer": lambda args: _SIGNER_DISPATCH[args.signer_command](args),
    "tasks": cmd_tasks,
    "task": lambda args: _TASK_DISPATCH[args.task_command](args),
    "status": cmd_status,
    "sync": cmd_sync,
    "details": cmd_details,
    "ping": cmd_ping,
    "receive": cmd_receive,
    "remind": cmd_remind,
}


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    DISPATCH[args.command](args)
