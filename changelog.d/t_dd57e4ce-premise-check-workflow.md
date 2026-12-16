### Added

- **Premise-staleness checks now run as a GitHub workflow, not a person
  reading every PR** (t_dd57e4ce). A PR names the decisions and receipts it
  relies on in a `## Premises` block in its body
  (`.github/PULL_REQUEST_TEMPLATE.md`), one per line as
  `docs/decisions/<file>.md@<blob sha at the time the PR was cut>`. The new
  `.github/workflows/premise-check.yml` re-checks those premises on every
  pull_request and every push to main: a premise whose cited blob changed or
  whose decision header declares itself superseded gets `premise/stale` and
  auto-merge is disarmed; a PR with no premises block, or one that adds a
  Cargo dependency or a `vendor/` file without recording its row in
  `docs/decisions/2026-12-16-prior-art-licence-screen.md`, gets
  `premise/review`. The comparison lives in `testing/premise_check.py`
  (self-tested, and wired into `ci.yml`: premise staleness, the prior-art
  gate, the verdict→label/disarm mapping, the disarm command
  `gh pr merge --disable-auto`, and the fail-loud contract — a `gh` failure
  exits non-zero, never a silent false PASS). The labelling policy gained the
  The labelling policy gained the premise rule (R9) — the carry-forward
  rule already stood at R8 from #625 — and the prior-art screen gained a
  candidate register (R5).
