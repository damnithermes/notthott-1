# Max durability is a tier-2 field: the server/CMaNGOS extract is the oracle, not the client build (owner ruling, 2026-12-15)

**Date:** 2026-12-15
**Ruling by:** the owner, relayed in chat
**Recorded under:** residual `t_e78915d4` / PR #564 (item 100, max durability receipt)
**Relates to:** `2026-12-14-client-oracle-cdn-extraction-ruling` (the CDN is the client-data source); `2026-12-14-b15-external-resources-ruling` (self-contained bytes)

## The ruling

The tier that owns a field (`docs/data-precedence.md`) is the oracle. For
max durability that is **tier 2 (server)**, owned by the CMaNGOS classic-db
`item_template.MaxDurability` extract — the client build (tier 1) explicitly
cannot answer per-item durability caps. So replacing the stale 1.12 classicdb
extract stays a tier-2 (server) replacement; it must not be moved to tier 1,
and the receipt names the current tier-2 extract's build/sha, not the client
build. (For fields the client owns, the client build is the oracle — tier 1.)

## What this means

- The cmangos 1.12.1 `item_template_durability.csv` is stale; it is being
  replaced by a current tier-2 (server/CMaNGOS-classic-db) extract, still tier 2.
  Until the replacement lands, a receipt read from 1.12.1 does not attest the
  1.60.1.71346 build. The client build cannot answer per-item durability, so it
  is not the oracle for this field (`docs/data-precedence.md`).
- Example: item 100 = "Deprecated Dwarven Squire's Pants"; the 1.12.1 CSV row
  100 says MaxDurability 25. Once the current tier-2 extract is in, that value
  (or its replacement) is the oracle for the receipt.
- The receipt/acceptance wording must match what is recorded: for max durability
  the claim text says "current tier-2 extract (replacing stale 1.12.1) says 25"
  — not "client data" and not "the server says, same build." If the replacement
  has not landed, record the known value with a note that the authoritative data
  is being replaced. A live-server attestation is the exception, not the default.
- If a claim genuinely needs the live server (server-only state), a server
  attestation is required — exception, not default.

## Related gate refinement (B15 invariant, over-strict as implemented)

B15's invariant is "nothing that reaches off-page for rendering." A
`<link rel="icon" href="data:,">` is inline, self-contained bytes — it does NOT
reach off-page. The `external-resources` rule was over-strict by flagging any
`<link>`, including `data:`. Allow non-network `data:` URIs in the rule; do not
drop legitimate favicons to silence the gate. (PR #564 hit this on item 100's page.)