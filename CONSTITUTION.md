# Constitution

The reboot's founding intent and its owner rulings are not summarized here —
they are kept verbatim in [`docs/decisions/`](docs/decisions/). This file
names them and the three sentences that survive everything else.

## The documents, in order

1. [`2026-12-13-reboot-founding-intent.md`](docs/decisions/2026-12-13-reboot-founding-intent.md) —
   the PoC goes to pasture: what survives (contracts, not code), what dies,
   and what the new thing is.
2. [`2026-12-13-pipeline-language-bakeoff.md`](docs/decisions/2026-12-13-pipeline-language-bakeoff.md)
   and its [`addendum`](docs/decisions/2026-12-13-pipeline-language-bakeoff-addendum.md) —
   the criteria sheet, fixed before the scores.
3. [`2026-12-13-rust-spike-verdict.md`](docs/decisions/2026-12-13-rust-spike-verdict.md) —
   Rust is the data engine's language; provenance is a type, not a convention.
4. [`2026-12-13-read-model-seam-contract.md`](docs/decisions/2026-12-13-read-model-seam-contract.md) —
   the old tree's final gift: how a consumer reads the databases without
   lying about what it read.

## The three sentences

- **Determinism everywhere.** No clock, no random, no set iteration; a page
  is reproducible from its inputs or it is not a page.
- **No model in the loop.** Nothing between a source and a rendered answer
  may be an LLM's judgment.
- **Every number carries a source and an age.** A value that cannot name
  where it came from and when does not render.

## What this file is not

It is not a substitute for the documents. When this file and a founding
document disagree, the document wins and this file gets fixed.
