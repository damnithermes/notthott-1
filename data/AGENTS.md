# data/

The data engine. Rust, per the spike verdict
(`docs/decisions/2026-12-13-rust-spike-verdict.md`): provenance is a
newtype, not a convention — a value that cannot name its source and its age
does not compile into an answer.

This module owns: the Cargo workspace, provenance types, database schema and
build scripts, and — when its card exists — the dump importer, moving in
as-is per the owner's absorption ruling.

Currently a skeleton: one crate (`notthott-data`), one passing test. The
consumer-side read rules are already binding: the seam contract
(`docs/decisions/2026-12-13-read-model-seam-contract.md`) governs any code
that reads these databases, in any language, from day one.
