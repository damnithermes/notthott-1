#!/usr/bin/env python3
"""The avatar-bake gate.

The avatar bake (archive_avatars.py -> avatar_look -> render_batch.js ->
render_bust.js -> m2parse.js) draws the cast's busts from M2 geometry and BLP
textures. It used to get both from the npm decoder that was deleted when the
BLP icon decoder moved to the Rust `blp-decode` bin, and this gate is what will
not let a decoder be deleted (or re-added) out from under the bake again.

Rules (each refused BY NAME; a rule that cannot fail is not a gate):

  avatar-npm-free         under wow-sync/ no file requires or launches the
                          deleted npm path: no `@wowserhq/format` token,
                          `WOWSER_FORMAT`, `decode_blp.js`, or avatar-renderer
                          `node_modules` reference
  avatar-renderer-green   `render_bust.js --self-test` (camera) and
                          `m2parse.js --self-test` (synthetic M2/skin geometry
                          + a synthetic BLP through the Rust blp-decode bin)
                          both exit 0 — the parser and the decoder are exercised

Every rule has a planted defect in --self-test mode that must turn the gate
red BY NAME.

Usage:
  avatar_gate.py [--self-test]

Exits 0 green; non-zero names the first failing rule on stderr.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

import gates_common
from gates_common import REPO_ROOT as REPO

# A match in any source file under wow-sync/ means the bake still names the
# npm decoder that was deleted (or a node_modules tree the renderer no longer
# uses).
BANNED = ("@wowserhq/format", "@wowserhq", "WOWSER_FORMAT", "decode_blp.js",
          "node_modules")


def rule_npm_free(root: Path) -> str | None:
    wow_sync = root / "wow-sync"
    if not wow_sync.is_dir():
        return None
    offenders = []
    for path in sorted(wow_sync.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix not in (".js", ".py", ".md"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for token in BANNED:
            if token in text:
                offenders.append(f"{path.relative_to(root)} ({token})")
                break
    if offenders:
        return f"npm path named under wow-sync/: {', '.join(offenders[:6])}"
    return None


def _node(script: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(["node", str(script), *args], capture_output=True, text=True)
    return proc.returncode, (proc.stdout + proc.stderr)


def rule_renderer_green(root: Path) -> str | None:
    av = root / "wow-sync/router/scripts/avatars"
    rc, out = _node(av / "render_bust.js", "--self-test")
    if rc != 0:
        return f"render_bust.js --self-test failed (exit {rc}): {out.strip()[-400:]}"
    rc, out = _node(av / "m2parse.js", "--self-test")
    if rc != 0:
        return f"m2parse.js --self-test failed (exit {rc}): {out.strip()[-400:]}"
    return None


RULES = [
    ("avatar-npm-free", rule_npm_free),
    ("avatar-renderer-green", rule_renderer_green),
]


def self_test() -> int:
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "repo"
        av = root / "wow-sync/router/scripts/avatars"
        av.mkdir(parents=True)

        pass_render = ("console.log('PASS self-test: the camera ignores what "
                       "grows above the head (7 checks)');\n")
        pass_parse = "module.exports = {};\n"

        # A clean tree passes both rules.
        (av / "render_bust.js").write_text(pass_render)
        (av / "m2parse.js").write_text(pass_parse)
        if rule_npm_free(root) is not None:
            failures.append("clean tree refused by avatar-npm-free")
        if rule_renderer_green(root) is not None:
            failures.append("clean tree refused by avatar-renderer-green")
        print("clean tree: green")

        # Plant 1: a wow-sync JS file that requires the deleted npm path again.
        (av / "render_bust.js").write_text(
            "const { Blp } = require('@wowserhq/format'); // deleted decoder\n")
        detail = rule_npm_free(root)
        if detail is None or "@wowserhq/format" not in detail:
            failures.append(f"re-require of the deleted decoder was not refused: {detail}")
        else:
            print("avatar-npm-free: planted re-require refused by name")

        # Plant 2: the renderer's self-test going red.
        (av / "render_bust.js").write_text("process.exit(1);\n")
        (av / "m2parse.js").write_text(pass_parse)
        detail = rule_renderer_green(root)
        if detail is None or "render_bust.js --self-test" not in detail:
            failures.append(f"renderer self-test failure was not caught: {detail}")
        else:
            print("avatar-renderer-green: planted renderer failure refused by name")

        # Plant 3: the parser's self-test going red (the decoder/parser half).
        (av / "render_bust.js").write_text(pass_render)
        (av / "m2parse.js").write_text("process.exit(1);\n")
        detail = rule_renderer_green(root)
        if detail is None or "m2parse.js --self-test" not in detail:
            failures.append(f"parser self-test failure was not caught: {detail}")
        else:
            print("avatar-renderer-green: planted parser failure refused by name")

    for f in failures:
        print(f"FAIL {f}")
    if failures:
        return 1
    print("self-test: all planted defects died by name; clean tree survived")
    return 0


def main() -> int:
    if "--self-test" in sys.argv:
        return self_test()
    for name, rule in RULES:
        detail = rule(REPO)
        if detail is not None:
            gates_common.fail("AVATAR_GATE", name, detail, err=True)
    print("AVATAR_GATE OK the bake is npm-free and its parser + decoder self-tests hold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
