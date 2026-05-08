"""
GitHub Contribution Generator — backdated commits across a date range.

Usage:
    python main.py                                 # interactive mode
    python main.py --repo . --commits 50 --days 90 --skip-weekends
    python main.py --help

Notable flags:
    --skip-weekends     never commit on Sat/Sun
    --working-hours     restrict times to 09:00-18:00
    --cluster           pile commits onto fewer "active" days (more realistic)
    --seed N            reproducible randomness
    --dry-run           preview only, don't touch the repo
"""

from __future__ import annotations

import argparse
import os
import random
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Sequence


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DEFAULT_MESSAGES: tuple[str, ...] = (
    "fix: update project files",
    "feat: improve logic",
    "refactor: cleanup code",
    "docs: update notes",
    "style: formatting changes",
    "chore: maintenance update",
    "perf: optimize workflow",
    "test: add testing data",
    "build: update configuration",
    "feat: add new functionality",
)


@dataclass(frozen=True)
class Plan:
    repo_path: Path
    filename: str
    num_commits: int
    start_date: datetime
    end_date: datetime
    skip_weekends: bool = False
    working_hours_only: bool = False
    cluster_days: bool = False
    dry_run: bool = False
    seed: int | None = None


# ---------------------------------------------------------------------------
# Terminal colors — auto-disabled on non-TTY or if NO_COLOR is set
# ---------------------------------------------------------------------------

class C:
    if sys.stdout.isatty() and os.environ.get("NO_COLOR") is None:
        if os.name == "nt":
            os.system("")  # enable VT processing on Windows consoles
        GREEN = "\033[92m"
        BLUE = "\033[94m"
        YELLOW = "\033[93m"
        RED = "\033[91m"
        CYAN = "\033[96m"
        DIM = "\033[2m"
        BOLD = "\033[1m"
        RESET = "\033[0m"
    else:
        GREEN = BLUE = YELLOW = RED = CYAN = DIM = BOLD = RESET = ""


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------

class GitError(RuntimeError):
    """Raised when a git command fails or the environment is misconfigured."""


def run_git(args: Sequence[str], cwd: Path, env: dict | None = None) -> str:
    """Run `git <args>` in cwd; return stdout, raise GitError on failure."""
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or result.stdout.strip())
    return result.stdout


def is_git_repo(path: Path) -> bool:
    # `.git` can be a directory (normal repo) or a file (worktree/submodule).
    return (path / ".git").exists()


def preflight_checks(repo_path: Path) -> None:
    """Verify git is installed, repo is valid, identity is configured."""
    try:
        subprocess.run(
            ["git", "--version"], capture_output=True, check=True, text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        raise GitError("git is not installed or not on PATH") from exc

    if not is_git_repo(repo_path):
        raise GitError(f"{repo_path} is not a git repository")

    for key in ("user.name", "user.email"):
        try:
            value = run_git(["config", key], repo_path).strip()
        except GitError:
            value = ""
        if not value:
            raise GitError(
                f"git config '{key}' is not set. "
                f'Run: git config --global {key} "..."'
            )

    # Warn (don't fail) on a dirty working tree.
    status = run_git(["status", "--porcelain"], repo_path).strip()
    if status:
        print(
            f"{C.YELLOW}Warning: working tree has uncommitted changes. "
            f"They will be mixed into the generated history.{C.RESET}"
        )


# ---------------------------------------------------------------------------
# Date generation
# ---------------------------------------------------------------------------

def _random_time_on(
    day: datetime, rng: random.Random, working_hours: bool,
) -> datetime:
    hour = rng.randint(9, 18) if working_hours else rng.randint(0, 23)
    return day.replace(
        hour=hour,
        minute=rng.randint(0, 59),
        second=rng.randint(0, 59),
        microsecond=0,
    )


def random_datetimes(
    start: datetime,
    end: datetime,
    count: int,
    *,
    skip_weekends: bool,
    working_hours: bool,
    cluster: bool,
    rng: random.Random,
) -> list[datetime]:
    """Generate `count` datetimes in [start, end] honoring the given options."""
    total_days = max(1, (end - start).days)

    if cluster:
        # Pick a smaller pool of "active" days, then put multiple commits on each.
        if skip_weekends:
            day_pool = [
                d for d in range(total_days)
                if (start + timedelta(days=d)).weekday() < 5
            ]
        else:
            day_pool = list(range(total_days))
        if not day_pool:                       # all-weekend window edge case
            day_pool = list(range(total_days))

        active_count = min(len(day_pool), max(1, count // 2))
        active = rng.sample(day_pool, active_count)
        dates = [
            _random_time_on(
                start + timedelta(days=rng.choice(active)), rng, working_hours,
            )
            for _ in range(count)
        ]
        return sorted(dates)

    span = (end - start).total_seconds()
    dates: list[datetime] = []
    # Bound the loop so a fully-weekend window can't hang us.
    attempts = 0
    max_attempts = count * 50
    while len(dates) < count and attempts < max_attempts:
        attempts += 1
        dt = start + timedelta(seconds=rng.uniform(0, span))
        if skip_weekends and dt.weekday() >= 5:
            continue
        if working_hours:
            dt = _random_time_on(dt, rng, working_hours=True)
        dates.append(dt)
    return sorted(dates)


# ---------------------------------------------------------------------------
# Commit creation
# ---------------------------------------------------------------------------

def create_commit(
    repo_path: Path, filename: str, when: datetime, message: str,
) -> None:
    filepath = repo_path / filename
    filepath.touch()
    with filepath.open("a", encoding="utf-8") as f:
        f.write(f"[{when.isoformat(timespec='seconds')}] {message}\n")

    run_git(["add", "--", filename], repo_path)

    env = os.environ.copy()
    iso = when.strftime("%Y-%m-%dT%H:%M:%S")
    env["GIT_AUTHOR_DATE"] = iso
    env["GIT_COMMITTER_DATE"] = iso
    run_git(["commit", "-m", message], repo_path, env=env)


# ---------------------------------------------------------------------------
# Interactive prompts
# ---------------------------------------------------------------------------

def banner() -> None:
    os.system("cls" if os.name == "nt" else "clear")
    print(f"{C.GREEN}{C.BOLD}")
    print("=" * 70)
    print("🌱  GITHUB CONTRIBUTION GENERATOR  🌱")
    print("=" * 70)
    print(C.RESET)


def ask_int(prompt: str, default: int, *, minimum: int = 1) -> int:
    while True:
        raw = input(f"{C.CYAN}{prompt} [{default}]: {C.RESET}").strip()
        if not raw:
            return default
        try:
            v = int(raw)
            if v >= minimum:
                return v
            print(f"{C.RED}Must be >= {minimum}.{C.RESET}")
        except ValueError:
            print(f"{C.RED}Not a valid integer.{C.RESET}")


def ask_yes_no(prompt: str, default: bool = False) -> bool:
    suffix = "Y/n" if default else "y/N"
    raw = input(f"{C.CYAN}{prompt} ({suffix}): {C.RESET}").strip().lower()
    if not raw:
        return default
    return raw in {"y", "yes"}


def ask_repo() -> Path:
    while True:
        raw = input(f"{C.CYAN}Repository path [.]: {C.RESET}").strip() or "."
        path = Path(raw).expanduser().resolve()
        if not path.is_dir():
            print(f"{C.RED}Directory not found: {path}{C.RESET}")
            continue
        if not is_git_repo(path):
            print(f"{C.RED}Not a git repository: {path}{C.RESET}")
            continue
        return path


def ask_date_range() -> tuple[datetime, datetime]:
    print(f"\n{C.YELLOW}Date range{C.RESET}")
    print("  1) Last 30 days")
    print("  2) Last 90 days")
    print("  3) Last 365 days   [default]")
    print("  4) Custom")
    today = datetime.now().replace(microsecond=0)

    while True:
        choice = input("Choose: ").strip() or "3"
        if choice == "1":
            return today - timedelta(days=30), today
        if choice == "2":
            return today - timedelta(days=90), today
        if choice == "3":
            return today - timedelta(days=365), today
        if choice == "4":
            while True:
                try:
                    s = datetime.strptime(input("Start (YYYY-MM-DD): "), "%Y-%m-%d")
                    e = datetime.strptime(input("End   (YYYY-MM-DD): "), "%Y-%m-%d")
                    if s >= e:
                        print(f"{C.RED}End must be after start.{C.RESET}")
                        continue
                    return s, e
                except ValueError:
                    print(f"{C.RED}Invalid date format.{C.RESET}")
        print(f"{C.RED}Pick 1, 2, 3, or 4.{C.RESET}")


# ---------------------------------------------------------------------------
# Plan execution
# ---------------------------------------------------------------------------

def preview(commits: list[tuple[datetime, str]]) -> None:
    print(f"\n{C.YELLOW}Preview (first 10 of {len(commits)}){C.RESET}")
    print("-" * 70)
    for i, (when, msg) in enumerate(commits[:10], 1):
        print(
            f"  {i:>2}. {when.strftime('%Y-%m-%d %H:%M')}  "
            f"{C.DIM}{msg}{C.RESET}"
        )
    if len(commits) > 10:
        print(f"  ... and {len(commits) - 10} more")


def execute(plan: Plan, *, assume_yes: bool = False) -> int:
    rng = random.Random(plan.seed)
    dates = random_datetimes(
        plan.start_date, plan.end_date, plan.num_commits,
        skip_weekends=plan.skip_weekends,
        working_hours=plan.working_hours_only,
        cluster=plan.cluster_days,
        rng=rng,
    )
    if len(dates) < plan.num_commits:
        print(
            f"{C.YELLOW}Only {len(dates)} valid datetimes found "
            f"(asked for {plan.num_commits}).{C.RESET}"
        )

    commits = [(d, rng.choice(DEFAULT_MESSAGES)) for d in dates]
    preview(commits)

    if plan.dry_run:
        print(f"\n{C.BLUE}Dry run — no commits created.{C.RESET}")
        return 0

    if not assume_yes and not ask_yes_no("\nProceed?", default=False):
        print(f"{C.RED}Cancelled.{C.RESET}")
        return 0

    print(f"\n{C.GREEN}Creating commits...{C.RESET}\n")
    success = 0
    width = len(str(len(commits)))
    for i, (when, msg) in enumerate(commits, 1):
        prefix = f"[{i:>{width}}/{len(commits)}] {when.strftime('%Y-%m-%d %H:%M')}"
        try:
            create_commit(plan.repo_path, plan.filename, when, msg)
            success += 1
            print(f"{prefix}  {C.GREEN}✓{C.RESET}  {C.DIM}{msg}{C.RESET}")
        except GitError as e:
            print(f"{prefix}  {C.RED}✗ {e}{C.RESET}")
    return success


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Backdated git commit generator.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--repo", type=Path, help="Repository path")
    p.add_argument("--commits", type=int, help="Number of commits")
    p.add_argument("--days", type=int, help="Spread over the last N days")
    p.add_argument("--filename", default="temp.txt", help="File to modify")
    p.add_argument("--skip-weekends", action="store_true")
    p.add_argument("--working-hours", action="store_true",
                   help="Restrict commit times to 09:00-18:00")
    p.add_argument("--cluster", action="store_true",
                   help="Cluster commits onto fewer 'active' days")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--seed", type=int, help="Random seed for reproducibility")
    p.add_argument("--push", action="store_true", help="Push after success")
    p.add_argument("--yes", action="store_true",
                   help="Skip confirmation prompts")
    return p.parse_args(argv)


def interactive_plan() -> Plan:
    banner()
    print("Creates backdated commits to populate a Git history.\n")
    repo = ask_repo()
    num = ask_int("Number of commits", 20)
    fname = (
        input(f"{C.CYAN}File to modify [temp.txt]: {C.RESET}").strip()
        or "temp.txt"
    )
    start, end = ask_date_range()
    return Plan(
        repo_path=repo,
        num_commits=num,
        filename=fname,
        start_date=start,
        end_date=end,
        skip_weekends=ask_yes_no("Skip weekends?"),
        working_hours_only=ask_yes_no("Restrict to working hours (9-18)?"),
        cluster_days=ask_yes_no("Cluster into fewer active days?"),
        dry_run=ask_yes_no("Dry run only?"),
    )


def cli_plan(args: argparse.Namespace) -> Plan:
    missing = [f for f, v in [("--repo", args.repo), ("--commits", args.commits),
                              ("--days", args.days)] if not v]
    if missing:
        print(f"{C.RED}Missing required flags: {', '.join(missing)}{C.RESET}")
        sys.exit(2)
    end = datetime.now().replace(microsecond=0)
    return Plan(
        repo_path=args.repo.expanduser().resolve(),
        num_commits=args.commits,
        filename=args.filename,
        start_date=end - timedelta(days=args.days),
        end_date=end,
        skip_weekends=args.skip_weekends,
        working_hours_only=args.working_hours,
        cluster_days=args.cluster,
        dry_run=args.dry_run,
        seed=args.seed,
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    interactive = not any([args.repo, args.commits, args.days])
    plan = interactive_plan() if interactive else cli_plan(args)

    try:
        preflight_checks(plan.repo_path)
    except GitError as e:
        print(f"{C.RED}Pre-flight failed: {e}{C.RESET}")
        return 1

    success = execute(plan, assume_yes=args.yes)
    print(
        f"\n{C.GREEN}Done — {success}/{plan.num_commits} commits created.{C.RESET}"
    )

    should_push = args.push or (
        interactive and success and ask_yes_no("Push to remote?", default=False)
    )
    if should_push:
        try:
            run_git(["push"], plan.repo_path)
            print(f"{C.GREEN}Pushed.{C.RESET}")
        except GitError as e:
            print(f"{C.RED}Push failed: {e}{C.RESET}")
            return 1
    if success > 0:
        print(
            f"\n{C.GREEN}{C.BOLD}All actions completed successfully — script by "
            f"https://github.com/hardik-sethi{C.RESET}"
        )

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print(f"\n{C.YELLOW}Interrupted.{C.RESET}")
        sys.exit(130)
