"""Compare the skill's source revision to the official repository's default branch."""

import json
from http.client import HTTPException
from pathlib import Path
import re
import subprocess
from urllib.request import Request, urlopen

if __package__:
    from ._common import configure_stdio
else:
    from _common import configure_stdio


REPOSITORY = "SuperWater925/eplan-engineering-skill"


def full_sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-fA-F0-9]{40}", value):
        raise ValueError("Expected a full Git commit SHA")
    return value.lower()


def source_revision(root):
    if (root / ".git").exists():
        origin = subprocess.run(
            ["git", "-C", str(root), "config", "--local", "--get", "remote.origin.url"],
            capture_output=True, encoding="utf-8", check=True, timeout=5,
        ).stdout.strip()
        official = r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com(?::22)?/)"
        if not re.fullmatch(official + re.escape(REPOSITORY) + r"(?:\.git)?/?", origin, re.I):
            raise ValueError("The checkout origin is not the official repository")
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel", "HEAD"],
            capture_output=True, encoding="utf-8", check=True, timeout=5,
        )
        top, commit = result.stdout.splitlines()
        if Path(top).resolve() != root:
            raise ValueError("Git reported a different working tree")
        return full_sha(commit)
    receipt = json.loads((root / "config" / "skill-source.json").read_text(encoding="utf-8-sig"))
    if not isinstance(receipt, dict) or receipt.get("repository") != REPOSITORY:
        raise ValueError("Missing source receipt for the official repository")
    return full_sha(receipt.get("commit"))


def github_json(path):
    request = Request(f"https://api.github.com/repos/{REPOSITORY}/{path}", headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "eplan-engineering-update-check",
    })
    with urlopen(request, timeout=6) as response:
        return json.load(response)


def check_update(root, *, get_json=github_json):
    result = {"repository": REPOSITORY, "local_commit": None, "remote_commit": None}
    try:
        result["local_commit"] = source_revision(Path(root).resolve())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        result["baseline_error"] = str(error)

    try:
        latest = get_json("commits?per_page=1")
        tip = full_sha(latest[0]["sha"])
        result["remote_commit"] = tip
        base = result["local_commit"]
        if base is None:
            return {**result, "status": "baseline_unknown"}
        if base == tip:
            return {**result, "status": "up_to_date"}

        span = f"{base}...{tip}"
        result["compare_url"] = f"https://github.com/{REPOSITORY}/compare/{span}"
        comparison = get_json(f"compare/{span}?per_page=100")
        statuses = {"ahead": "update_available", "behind": "local_ahead", "diverged": "diverged"}
        status = statuses[comparison["status"]]
        if status == "update_available":
            commits = [{"sha": full_sha(item["sha"]),
                        "subject": item["commit"]["message"].partition("\n")[0]}
                       for item in comparison["commits"]]
            count = comparison["ahead_by"]
            result.update(ahead_by=count, commits=commits, commits_truncated=count > len(commits))
        return {**result, "status": status}
    except (OSError, HTTPException, ValueError, IndexError, KeyError, TypeError, AttributeError) as error:
        return {**result, "status": "unavailable", "error": str(error)}


def main():
    configure_stdio()
    report = check_update(Path(__file__).resolve().parents[1])
    print(json.dumps(report, ensure_ascii=False))
    return int(report["status"] in {"unavailable", "baseline_unknown"})


if __name__ == "__main__":
    raise SystemExit(main())
