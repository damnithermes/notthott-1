#!/usr/bin/env python3
"""The premise check: a PR's premises are re-checked against main by machine.

The premise rule (``docs/decisions/2026-12-16-pr-labelling-policy.md``): a PR
that relies on a decision or receipt names it in a ``## Premises`` block in
its body, one premise per line, as ``docs/decisions/<file>.md@<blob sha at the
time the PR was cut>``. A premise is **stale** when the cited file's blob no
longer matches the recorded sha, or when the cited decision's header declares
itself superseded. A PR with no premises, or one that adds a Cargo dependency
/ vendored file without recording its prior-art row in the same PR, is
``premise/review``.

This module holds the pure comparison and prior-art detection with no git and
no GitHub, so it unit-tests offline. The workflow drives it in three modes:

- ``--self-test``    the fixtures below, exit 0
- ``--check-body``   read a PR body, resolve premises against ``origin/main``
                     with git, print the verdict (no labels — local/CI-safe)
- ``--check-pr N``   one PR: premise check + prior-art gate + apply/clear the
                     premise/stale and premise/review labels, disarm auto-merge
                     on stale (needs ``gh``)
- ``--rescan``       every open PR: re-check premises against the new main and
                     mark stale (needs ``gh``)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gates_common import fail  # noqa: E402

PREMISE_HEADING = "## Premises"
PRIOR_ART_DOC = "docs/decisions/2026-12-16-prior-art-licence-screen.md"
STALE_LABEL = "premise/stale"
REVIEW_LABEL = "premise/review"

_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
# A Cargo.toml diff line that adds (or re-keys) a dependency. Coarse on
# purpose: a false positive only routes a PR to premise/review (a human
# glances), while a false negative would let a dependency land unscreened.
_DEP_RE = re.compile(r"^\+[A-Za-z0-9_.-]+\s*=\s*(?:\"|\{)", re.MULTILINE)
# An added table row in the prior-art screen's candidate register.
_RE_ROW_ADDED = re.compile(r"^\+\s*\|", re.MULTILINE)


def is_superseded(text: str) -> bool:
    """True when the document's ``Status:`` header declares it superseded.

    Looks for the front-matter ``Status:`` field (``**Status:**`` or bare)
    and checks whether its value begins with the token ``superseded`` — e.g.
    ``**Status:** superseded by <file>``. ``*Status:* supersedes the ...``
    (active voice, meaning *this* doc supersedes another) does not match.
    """
    for line in text.splitlines():
        s = line.strip()
        if "status:" not in s.lower():
            continue
        _head, _sep, value = s.partition(":")
        value = value.strip().lstrip("*").strip()
        if value.lower().startswith("superseded"):
            return True
    return False


def parse_premises(body: str) -> list[tuple[str, str]]:
    """Extract ``(path, blob_sha)`` premises from a ``## Premises`` block.

    Returns an empty list when the body has no ``## Premises`` block, when the
    block is empty, or when every line fails to parse as ``path@40-hex`` (so a
    template placeholder never reads as a real premise).
    """
    lines = body.splitlines()
    idx = None
    for i, line in enumerate(lines):
        if line.strip() == PREMISE_HEADING or line.strip().startswith(PREMISE_HEADING + " "):
            idx = i
            break
    if idx is None:
        return []

    premises: list[tuple[str, str]] = []
    in_comment = False
    for line in lines[idx + 1:]:
        s = line.strip()
        if s.startswith("## ") and not in_comment:
            break
        if "<!--" in s:
            in_comment = True
        if "-->" in s:
            in_comment = False
            continue
        if in_comment or not s:
            continue
        entry = s[2:].strip() if s[:2] in ("- ", "* ", "+ ") else s.lstrip("-*+").strip()
        path, sep, sha = entry.rpartition("@")
        path, sha = path.strip(), sha.strip()
        if not sep or not path or not _SHA_RE.match(sha):
            continue
        premises.append((path, sha))
    return premises


def premise_state(recorded_sha: str, current_sha: str, header_text: str) -> str:
    """Return ``"ok"`` or ``"stale"`` for one premise.

    Stale when the blob moved (recorded != current) or the cited decision's
    header says superseded.
    """
    if recorded_sha != current_sha:
        return "stale"
    if is_superseded(header_text):
        return "stale"
    return "ok"


def parse_pr_diff(patch: str) -> dict:
    """Parse a ``gh pr diff --patch`` into the prior-art gate's signals.

    Returns ``vendor_added`` (a new file under ``vendor/``), ``cargo_dep``
    (an added dependency line in any Cargo.toml), ``prior_art_row_added`` (an
    added ``| … |`` row in the prior-art screen), and ``requires_prior_art``
    (either of the first two — so this PR must also add its row).
    """
    vendor_added = cargo_dep = prior_art_row_added = False
    for block in patch.split("\ndiff --git "):
        lines = block.splitlines()
        if not lines:
            continue
        first = lines[0]
        if first.startswith("diff --git "):
            header = first
        elif first.startswith("a/") and " b/" in first:
            header = "diff --git " + first
        else:
            continue
        m = re.match(r"^diff --git a/(.+?) b/(.+?)$", header)
        if not m:
            continue
        a_path = m.group(1).strip('"')
        if any("new file mode" in ln for ln in lines) and a_path.startswith("vendor/"):
            vendor_added = True
        if a_path.rstrip("/").endswith("Cargo.toml") and _DEP_RE.search("\n".join(lines)):
            cargo_dep = True
        if a_path == PRIOR_ART_DOC and _RE_ROW_ADDED.search("\n".join(lines)):
            prior_art_row_added = True
    return {
        "vendor_added": vendor_added,
        "cargo_dep": cargo_dep,
        "prior_art_row_added": prior_art_row_added,
        "requires_prior_art": vendor_added or cargo_dep,
    }


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def _git_blob(path: str, ref: str = "origin/main") -> str | None:
    p = _run(["git", "rev-parse", f"{ref}:{path}"])
    return p.stdout.strip() if p.returncode == 0 else None


def _git_content(path: str, ref: str = "origin/main") -> str:
    p = _run(["git", "show", f"{ref}:{path}"])
    return p.stdout if p.returncode == 0 else ""


def _resolve(path: str, ref: str = "origin/main") -> tuple[str, str] | None:
    blob = _git_blob(path, ref)
    if blob is None:
        return None
    return blob, _git_content(path, ref)


def check_body(body: str, resolve=_resolve) -> tuple[str, list[str]]:
    """Return ``("stale"|"review"|"ok", [stale_paths])`` for a PR body.

    ``review`` means no premises (nothing to stand on). A path that no longer
    exists on main is stale, not review.
    """
    premises = parse_premises(body)
    if not premises:
        return "review", []
    stale: list[str] = []
    for path, recorded in premises:
        res = resolve(path)
        if res is None:
            stale.append(path)
            continue
        current, content = res
        if premise_state(recorded, current, content) == "stale":
            stale.append(path)
    return ("stale", stale) if stale else ("ok", [])


def _gh(repo: str, *args: str) -> subprocess.CompletedProcess:
    return _run(["gh", "--repo", repo, *args])


def _label(repo: str, pr: str, label: str, add: bool) -> None:
    # REST (not `gh pr edit`) — the latter's GraphQL needs read:org /
    # read:discussion scopes a repo-scoped GITHUB_TOKEN does not carry.
    if add:
        _run(["gh", "api", "--method", "POST",
              f"repos/{repo}/issues/{pr}/labels", "-f", f"labels[]={label}"])
    else:
        encoded = urllib.parse.quote(label, safe="")
        _run(["gh", "api", "--method", "DELETE",
              f"repos/{repo}/issues/{pr}/labels/{encoded}"])


def _disarm(repo: str, pr: str) -> None:
    # Idempotent: 404 (never armed) is fine.
    _run(["gh", "api", "--method", "DELETE",
          f"repos/{repo}/pulls/{pr}/auto_merge", "--silent"])


def _apply_verdict(repo: str, pr: str, verdict: str) -> None:
    if verdict == "ok":
        _label(repo, pr, STALE_LABEL, add=False)
        _label(repo, pr, REVIEW_LABEL, add=False)
    elif verdict == "stale":
        _label(repo, pr, STALE_LABEL, add=True)
        _label(repo, pr, REVIEW_LABEL, add=False)
        _disarm(repo, pr)
    else:  # review
        _label(repo, pr, REVIEW_LABEL, add=True)
        _label(repo, pr, STALE_LABEL, add=False)


def _repo_from_git() -> str:
    p = _run(["git", "config", "--get", "remote.origin.url"])
    url = p.stdout.strip()
    m = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?$", url)
    return m.group(1) if m else ""


def check_pr(repo: str, pr: str) -> str:
    body = _gh(repo, "pr", "view", pr, "--json", "body", "--jq", ".body").stdout
    patch = _gh(repo, "pr", "diff", pr, "--patch").stdout
    verdict, stale_paths = check_body(body)
    if verdict == "ok":
        parsed = parse_pr_diff(patch)
        if parsed["requires_prior_art"] and not parsed["prior_art_row_added"]:
            verdict = "review"
    _apply_verdict(repo, pr, verdict)
    if verdict == "stale":
        print(f"premise_check PR {pr}: STALE — {', '.join(stale_paths)}")
    elif verdict == "review":
        print(f"premise_check PR {pr}: REVIEW — no premises or missing prior-art row")
    else:
        print(f"premise_check PR {pr}: OK")
    return verdict


def rescan(repo: str) -> None:
    numbers = _gh(repo, "pr", "list", "--state", "open",
                  "--json", "number", "--jq", ".[].number").stdout.split()
    for pr in numbers:
        pr = pr.strip()
        if not pr.isdigit():
            continue
        body = _gh(repo, "pr", "view", pr, "--json", "body", "--jq", ".body").stdout
        verdict, stale_paths = check_body(body)
        if verdict == "stale":
            _label(repo, pr, STALE_LABEL, add=True)
            _disarm(repo, pr)
            print(f"premise_check PR {pr}: STALE — {', '.join(stale_paths)}")


def _self_test() -> None:
    # Premise comparison: one stale, one not (plus the superseded branch).
    ok_header = "**Status:** recorded owner decision.\n"
    sup_header = "**Status:** superseded by docs/decisions/later.md\n"
    cases = [
        ("current", "a" * 40, "a" * 40, ok_header, "ok"),
        ("stale-blob", "a" * 40, "b" * 40, ok_header, "stale"),
        ("stale-superseded", "a" * 40, "a" * 40, sup_header, "stale"),
    ]
    for name, rec, cur, header, expected in cases:
        got = premise_state(rec, cur, header)
        if got != expected:
            fail("premise_check", name, f"expected {expected}, got {got}")

    # A non-superseded "supersedes the ..." status must NOT match (active voice).
    if is_superseded("**Status:** owner ruling recorded; supersedes the recommendation in X.md\n"):
        fail("premise_check", "active-voice", "supersedes read as superseded")
    if not is_superseded("**Status:** superseded by X.md\n"):
        fail("premise_check", "passive-voice", "superseded not detected")

    # parse_premises: a real block, a placeholder block, and no block.
    body = "# Title\n\n## Premises\n\n- docs/decisions/a.md@{}\n- docs/decisions/b.md@{}\n".format("a" * 40, "b" * 40)
    got = parse_premises(body)
    if got != [("docs/decisions/a.md", "a" * 40), ("docs/decisions/b.md", "b" * 40)]:
        fail("premise_check", "parse-real", f"unexpected parse: {got!r}")
    placeholder = "## Premises\n\n<!-- docs/decisions/a.md@<40-hex sha> -->\n- docs/decisions/x.md@<not-a-sha>\n"
    if parse_premises(placeholder) != []:
        fail("premise_check", "parse-placeholder", "placeholder parsed as a premise")
    if parse_premises("# no premises here\n\n## Body\n") != []:
        fail("premise_check", "parse-absent", "missing block parsed as premises")

    # Prior-art gate: a new vendored file, an added Cargo dep, and neither.
    vendor = "diff --git a/vendor/foo/lib.js b/vendor/foo/lib.js\nnew file mode 100644\n--- /dev/null\n+++ b/vendor/foo/lib.js\n@@ -0,0 +1 @@\n+hi\n"
    if not parse_pr_diff(vendor)["requires_prior_art"]:
        fail("premise_check", "prior-art-vendor", "new vendor file did not trigger")
    cargo = ("diff --git a/data/Cargo.toml b/data/Cargo.toml\n"
             "--- a/data/Cargo.toml\n+++ b/data/Cargo.toml\n"
             "@@ -5,6 +5,7 @@\n [dependencies]\n+serde = \"1.0\"\n")
    if not parse_pr_diff(cargo)["cargo_dep"]:
        fail("premise_check", "prior-art-cargo", "added Cargo dep did not trigger")
    clean = "diff --git a/site/render/src/main.rs b/site/render/src/main.rs\n--- a/site/render/src/main.rs\n+++ b/site/render/src/main.rs\n@@ -1 +1 @@\n-old\n+new\n"
    if parse_pr_diff(clean)["requires_prior_art"]:
        fail("premise_check", "prior-art-clean", "a code-only change triggered the gate")
    prior = "diff --git a/{0} b/{0}\n--- a/{0}\n+++ b/{0}\n@@ -1 +1 @@\n+| serde | MIT | active | 1 MiB | fits | adopt |\n".format(PRIOR_ART_DOC)
    row_added = cargo + "\n" + prior
    parsed_row = parse_pr_diff(row_added)
    if not parsed_row["requires_prior_art"]:
        fail("premise_check", "prior-art-trigger", "a dep + its screen row did not trigger")
    if not parsed_row["prior_art_row_added"]:
        fail("premise_check", "prior-art-row", "a row in the screen doc was not seen")

    print("premise_check OK: 2 stale/ok fixtures + superseded + parse + prior-art agree")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="premise staleness check")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--check-body", action="store_true")
    ap.add_argument("--body-file")
    ap.add_argument("--check-pr")
    ap.add_argument("--rescan", action="store_true")
    ap.add_argument("--repo")
    args = ap.parse_args(argv)

    if args.self_test:
        _self_test()
        return 0

    repo = args.repo or os.environ.get("GITHUB_REPOSITORY") or _repo_from_git()

    if args.check_body:
        body = Path(args.body_file).read_text() if args.body_file else sys.stdin.read()
        verdict, stale = check_body(body)
        for p in stale:
            print(f"STALE {p}")
        print(verdict)
        return 0

    if args.check_pr:
        check_pr(repo, args.check_pr)
        return 0

    if args.rescan:
        rescan(repo)
        return 0

    ap.error("one of --self-test, --check-body, --check-pr, --rescan is required")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
