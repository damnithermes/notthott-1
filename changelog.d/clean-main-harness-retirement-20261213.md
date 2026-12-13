### Removed

- **The agent-process harness, wholesale (2026-12-13).** `testing/`'s
  gate registry, ratchet, signed sets, adjudication layer (`agy_verdict`,
  `agy_packet`, `process_watchdog`, `pr_preflight`), the scheduler watchdogs
  and census tooling, the worktree/landing machinery (`land.py`,
  `merge_pr.py`, `trust_root`, `trustprobes`, `repin_trust_root`),
  `ops/trustgate`, `analysis/`, and the dead `lab/` experiments
  (`storage-0.2`, `models`, `voice`, `persona`, `chat`). ~110k lines of
  self-policing machinery for a poison class the product never needed:
  deterministic answers from a model, and schedulers watching schedulers.

### Changed

- **One CI contract:** `check_product.sh` — product suites plus the
  product-honesty gates (numbers, claims, precedence, provenance, docs,
  vendor, no-model, site gates and friends). The gates survive decoupled:
  `site_gates` carries its capability census inline; the golden pages bless
  the receipts-footer generator count.
- Docs naming retired machinery are pruned with it; `AGENTS.md` and
  `CONTRIBUTING.md` describe GitHub-native merging under the
  `product-checks` ruleset.
