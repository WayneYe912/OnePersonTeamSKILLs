#!/usr/bin/env python3
"""Read-only Git snapshot. No fetch, stash, file edits, commit, push or PR calls."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit


class InspectError(Exception):
    pass


class Git:
    def __init__(self, repo):
        self.repo = str(Path(repo).resolve())

    def run(self, *args, required=True):
        env = os.environ.copy()
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
        try:
            result = subprocess.run(
                ["git", "-C", self.repo, *args], stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, env=env, timeout=30, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise InspectError("Git unavailable or read-only command timed out") from exc
        if result.returncode and required:
            # Never include Git stderr: configured URLs can contain credentials.
            raise InspectError("Git inspection failed; check repository access and state")
        return result.stdout if result.returncode == 0 else None

    def text(self, *args, required=True):
        data = self.run(*args, required=required)
        return None if data is None else data.decode("utf-8", "surrogateescape").strip()


def redact_remote(raw):
    """Return credential-free identity hints; never expose path queries/fragments."""
    host = None
    path = None
    transport = "unknown"
    if "::" in raw and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw):
        return {"transport": "remote-helper", "host": None, "repository": None,
                "display": "[remote-helper URL omitted]", "platform_hint": "unknown"}
    if "://" in raw:
        try:
            parsed = urlsplit(raw)
            transport = parsed.scheme
            host = parsed.hostname
            path = parsed.path.lstrip("/")
        except ValueError:
            return {"transport": "unknown", "host": None, "repository": None,
                    "display": "[unparseable URL omitted]", "platform_hint": "unknown"}
    else:
        match = re.match(r"^(?:[^/@:]+@)?(\[[^]]+\]|[^/:]+):(.+)$", raw)
        if match and not re.match(r"^[A-Za-z]:[\\/]", raw):
            transport, host, path = "ssh", match.group(1), match.group(2)
            path = path.split("?", 1)[0].split("#", 1)[0].lstrip("/")
        else:
            return {"transport": "local", "host": None, "repository": None,
                    "display": "[local path omitted]", "platform_hint": "local"}
    host = host.lower() if host else None
    # Treat helper/file URLs and suspicious identities as non-publishable hints.
    if transport not in ("https", "http", "ssh", "git") or not host or not path:
        return {"transport": transport, "host": None, "repository": None,
                "display": "[nonstandard URL omitted]", "platform_hint": "unknown"}
    if any(ord(ch) < 32 for ch in host + path) or "@" in path or "%" in path:
        return {"transport": transport, "host": host, "repository": None,
                "display": host + "/[repository path omitted]", "platform_hint": "unknown"}
    repository = path.removesuffix(".git") if hasattr(path, "removesuffix") else (
        path[:-4] if path.endswith(".git") else path)
    hint = {"github.com": "github", "gitlab.com": "gitlab",
            "code.byted.org": "codebase", "code-tx.byted.org": "codebase",
            "bitbucket.org": "bitbucket"}.get(host, "unknown")
    return {"transport": transport, "host": host, "repository": repository,
            "display": host + "/" + repository, "platform_hint": hint}


def parse_status(raw):
    entries = raw.decode("utf-8", "surrogateescape").split("\0")
    changes = []
    i = 0
    while i < len(entries) and entries[i]:
        entry = entries[i]
        if len(entry) < 4 or entry[2] != " ":
            raise InspectError("Unexpected porcelain status format")
        change = {"index": entry[0], "worktree": entry[1], "path": entry[3:]}
        if "R" in entry[:2] or "C" in entry[:2]:
            i += 1
            if i >= len(entries) or not entries[i]:
                raise InspectError("Missing rename/copy source in porcelain status")
            change["original_path"] = entries[i]
        changes.append(change)
        i += 1
    return changes


def snapshot(repo, base_ref=None):
    git = Git(repo)
    root = git.text("rev-parse", "--show-toplevel")
    git = Git(root)
    branch = git.text("symbolic-ref", "--quiet", "--short", "HEAD", required=False)
    head = git.text("rev-parse", "--verify", "HEAD", required=False)
    status = parse_status(git.run("status", "--porcelain=v1", "-z", "--untracked-files=all"))
    conflict_records = git.run("ls-files", "--unmerged", "-z").decode(
        "utf-8", "surrogateescape").split("\0")
    conflicts = sorted({record.split("\t", 1)[1] for record in conflict_records
                        if record and "\t" in record})
    operations = []
    for name, marker in (("merge", "MERGE_HEAD"), ("rebase", "rebase-merge"),
                         ("rebase", "rebase-apply"), ("cherry-pick", "CHERRY_PICK_HEAD"),
                         ("revert", "REVERT_HEAD"), ("sequencer", "sequencer")):
        raw_path = git.text("rev-parse", "--git-path", marker)
        location = Path(raw_path)
        if not location.is_absolute():
            location = Path(root) / location
        if location.exists() and name not in operations:
            operations.append(name)
    remotes = []
    for name in git.text("remote").splitlines():
        fetch = git.text("remote", "get-url", "--all", name)
        push = git.text("remote", "get-url", "--push", "--all", name)
        remotes.append({"name": name,
                        "fetch": [redact_remote(url) for url in fetch.splitlines()],
                        "push": [redact_remote(url) for url in push.splitlines()]})
    upstream = git.text("rev-parse", "--abbrev-ref", "--symbolic-full-name",
                        "@{upstream}", required=False) if head and branch else None
    configured_push = git.text("config", "--get", "remote.pushDefault", required=False)
    branch_push = git.text("config", "--get", "branch." + branch + ".pushRemote",
                           required=False) if branch else None
    # Git submodule status is local and read-only; do not init/update submodules.
    submodules = git.text("submodule", "status", "--recursive", required=False)
    comparison = None
    if base_ref:
        if not base_ref.startswith("refs/") or git.run(
                "check-ref-format", base_ref, required=False) is None:
            raise InspectError("--base-ref must be an explicit valid refs/... name")
        base_sha = git.text("rev-parse", "--verify", base_ref + "^{commit}", required=False)
        if not base_sha or not head:
            comparison = {"ref": base_ref, "available": False, "freshness": "not_fetched"}
        else:
            merge_base = git.text("merge-base", "HEAD", base_sha, required=False)
            counts = git.text("rev-list", "--left-right", "--count",
                              "HEAD..." + base_sha, required=False)
            comparison = {"ref": base_ref, "sha": base_sha, "available": True,
                          "merge_base": merge_base, "freshness": "not_fetched",
                          "head_only": int(counts.split()[0]) if counts else None,
                          "base_only": int(counts.split()[1]) if counts else None}
    blockers = []
    if not head:
        blockers.append("unborn_head")
    elif not branch:
        blockers.append("detached_head")
    if operations:
        blockers.append("operation_in_progress")
    if conflicts:
        blockers.append("unmerged_entries")
    return {"repository": root, "branch": branch, "head": head,
            "upstream": upstream, "push_remote_config": branch_push or configured_push,
            "dirty": bool(status), "changes": status, "conflicts": conflicts,
            "operations": operations, "remotes": remotes,
            "submodule_status": submodules, "comparison": comparison,
            "write_blockers": blockers,
            "note": "Read-only cached state; no fetch or semantic conflict resolution. "
                    "Remote/platform hints do not select a destination or prove authentication."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="Authorized local Git worktree path")
    parser.add_argument("--base-ref", help="Optional cached ref, e.g. refs/remotes/origin/main")
    args = parser.parse_args(argv)
    try:
        value = snapshot(args.repo, args.base_ref)
    except InspectError as exc:
        print(json.dumps({"status": "invalid", "error": str(exc)}, ensure_ascii=True))
        return 2
    print(json.dumps(value, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
