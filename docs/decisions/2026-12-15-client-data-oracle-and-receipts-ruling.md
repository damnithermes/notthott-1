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

## Documentation (research, 2026-12-15)

Ian asked for documentation on whether max durability is stored or a formula.
Findings, so it is not arcane:

- **Stored column (authoritative).** The server schema stores it per item:
  `item_template.MaxDurability` is a `SMALLINT UNSIGNED` column, default 0,
  "The maximum durability of this item." (AzerothCore, TrinityCore, Mangos
  `item_template` schema.) The read model reads that column (CMaNGOS
  `item_template_durability.csv`), so it returns the stored value, including
  any per-item overrides.
- **But it is also derivable by a type×quality formula.** Wowpedia (Durability →
  Maximum durability) says max durability depends on quality, type (slot/armor/
  weapon), and item level (≤28), and gives:
  - Armor: `Durability = 5 × round(25 × Cquality × Ctype)`
  - Weapons/shields: `Durability = 5 × round(17 × Cquality × Cwtype)`
  with known exceptions (epic two-handers and shields are 5 low under the
  weapon formula; "some items have lower durability"; some wands higher). So
  the stored value usually equals the formula result, with exceptions.
- **DurabilityCosts / DurabilityQuality are NOT the max-durability formula.**
  They are repair-cost/quality multipliers (cost per durability point, and a
  quality factor) — a different thing from the max-durability `Cquality`/`Ctype`
  constants. The max-durability formula has its own constants.
- **Client data**: has item type and quality (ItemSparse/Item) but no
  `MaxDurability` column (confirmed across all 1,161 tables). So the client can
  DERIVE max durability via the formula for formula-following items, but cannot
  return the authoritative stored column/overrides. This refines the ruling's
  "cannot answer per-item durability caps" above: the correct reading is
  "cannot return the authoritative stored value; can derive for
  formula-following items."
- **API**: the Forever/retail-shaped API item endpoint does not expose
  MaxDurability (name/quality/level/price/icon only); `GetInventoryItemDurability`
  is a client API for equipped items (current/maximum), not static data.

### Source landscape (documentation found, 2026-12-15)

- **wago.tools** — a data-mining site for WoW (replacement for WoW.tools):
  CASC file browser, DBC browser/exporter, builds monitor (Forever
  1.60.1.71346 is tracked), world map, hotfixes. It publishes **CSV exports**
  of tables/DBCs, and consumers build on them (e.g. RPGLogs/wow-dbc). It
  documents the DATA and build list, but no detailed extraction-pipeline
  whitepaper was found.
- **RPGLogs/wow-dbc** (github) — data extraction "via wago.tools", built on
  wago.tools' CSV exports; shows the consumer pattern.
- **AzerothCore / TrinityCore / Mangos item_template schema** — MaxDurability
  stored column (the authoritative per-item value).
- **Wowpedia (Durability)** — max-durability type×quality formula + exceptions.
- **Wowhead Client** — uploads collected data to keep the DB current (data
  acquisition via gameplay/client), vs. CASC data-mining (wago.tools).
- **Forever data API** — foreverdb.net/developers / Blizzard Forever Game Data
  API for the API side (no MaxDurability).

### Formula validation: how we build, validate and document (Ian, 2026-12-15)

Every derived formula/field must have all four, or it does not ship:

1. **Provenance (RTFM)** — a documented source (Wowpedia/schema/etc.), its
   domain (which items/fields it applies to) and its exceptions. No formula
   without a citation.
2. **Derivation from client data** — implemented against the client tables
   (type/quality/ilvl/…), inputs and exceptions documented.
3. **Independent validation** — compare against wago.tools' CSV export
   (`wago.tools/db2/`, downloadable; thespags/WowDbScripts / a DB2 downloader
   / the DB2 MCP server) for the same build (Forever 1.60.1.71346):
   agreement rate + every disagreement enumerated and classified (formula
   exception/undocumented vs our bug vs export quirk). An independent
   data-mined source is a genuine cross-check, not a duplicate.
4. **Automated gate + fixtures** — a harness/test + hand-checked fixtures that
   re-run the derivation vs the export and fail/warn on unexplained
   disagreement (like the existing gates/fixtures), enforced in CI. The
   validation (sample, agreement, disagreements) is recorded in the
   decision/tiers doc.

We do not defer to docs or to others' work: the derivation is run and
compared, disagreements are investigated and resolved, and the result is
recorded. (Clarification: the data-mining/CSV-export site is **wago.tools**;
wago.io is the WeakAuras/addons site, not the data source.)

### Provenance of the Wowpedia durability formula (2026-12-15)

- **Publisher:** Gourra (Wowpedia editor) built the "Maximum durability" and
  "Calculation" sections — first substantive edit 14 Jan 2015 (+84 bytes,
  "→Maximum durability"), continued 2015–2016, corrected 8 Aug 2016
  ("Corrected some values for the calculation to be accurate"). Earlier small
  edits by Gourra (2013–2014).
- **Derivation source: not cited.** The page presents the scheme/formulas as
  fact with no data/analysis citation. It is not from the client Item.dbc —
  the 335 Item.dbc has only 8 fields (ID, ClassID, SubclassID,
  SoundOverrideSubclassID, Material, DisplayInfoID, InventoryType, SheatheType),
  no durability column. So it likely comes from the server's per-item
  MaxDurability values fitted to type×quality×level, or empirical testing —
  the page doesn't say which. (Durability LOSS was separately studied
  empirically by KimmoKM, cc-buglist #1823, 2015–16 — that's loss, not max.)
- **Gap → our validation:** the formula is documented but its derivation
  isn't sourced. Close it by fitting the server extract's MaxDurability
  (8,163 stored values) to the formula (type×quality×level) and checking
  residuals/exceptions — that gives the formula a derivation basis (a fit to
  the authoritative stored values) and validates it, then cross-check
  wago.tools.

### Keeping it current (2026-12-15)

The formula/data must be re-validated whenever the client or the DB source
changes; don't re-derive from a stale source. Pipeline, reusing what exists:

- **Trigger** — a new client build/patch: `testing/client_build_watch.py
  --check` (enforces the census pin 1.60.1.71427) and the manifest pins; a
  mismatch = revalidate.
- **Re-extract** — re-run the client extraction (forge/polestar CASC) and/or
  pull the wago.tools/db2 CSV for the new build; re-pin census/manifest.
- **Re-derive + re-fit** — re-run the derivation and fit the new build's
  MaxDurability to the type×quality formula; update constants/exception set
  if they drift.
- **Cross-check** — re-run vs the wago.tools export for the new build.
- **Update + gate** — refresh fixtures/expected.json, the decision/tiers doc
  (source/validation/cadence), re-run gates/CI.

Lever caveat: `/exportinterfacefiles` exports the default UI (FrameXML/
Interface Lua/XML + art) to `BlizzardInterfaceCode`/`BlizzardInterfaceArt`
folders. Useful only if the max-durability computation lives in UI Lua — but
core item logic is more likely in the executable (C++/embedded) than UI Lua,
and the tooltip `$` strings are spell scaling, not item durability. So check
the export for durability references; if absent, fall back to disassembly
(IDA/Ghidra) of Wow.exe.

Note the console constraint (warcraft.wiki.gg): the command works ONLY from
the real console at the LOGIN / CHARACTER-SELECT screens — not via `/console`
slash, and not in-game (logged into a character): you get "Unknown Command."
Run it with the client's `-console` flag at the login/char-select screen.

For keeping it current, automation beats the in-client command:
Gethe/InterfaceExport extracts from a LOCAL INSTALL or the CDN via
`lua export.lua [project] [branch] [filter]` (project: retail/classic/wrath/
classic_era/vanilla; branch: live/ptr/ptr2/beta; filter: all/code/art/png) —
so you can re-extract per build/branch without running in-client. Online:
Gethe/wow-ui-source (UI repo), Gethe/wow-ui-textures, Townlong Yak
(townlong-yak.com/framexml) — track the UI per build for diffing. Feed any
of these into the re-extract → re-fit → cross-check → refresh-gates loop
above.

### Prior art: the WoW data-mining ecosystem (2026-12-15)

The community has built a mature toolchain; this is prior art to learn, not
reinvent:

- **CASC extraction (client data):** CascView (zezula.net) / Ladik's Casc
  Viewer — browse/extract from local or online CASC; needs a CSV listfile
  (wow.tools/casc/listfile/download/csv) and Bnet closed. Also `wow-casc-dbc`
  (Node.js, CASC→DBC/DB2), SimC's CASC Extract / DBC Extract
  (simulationcraft wiki), and the wow-data-extract-cheat-sheet.
- **DBC/DB2 parsing + schema:** `wowdev/WoWDBDefs` (DBD column definitions,
  per-build, `?` = unverified, id/relation/noninline annotations) +
  wowdev.wiki/DB/Item, /DB/Spell, /DB2 (schema docs per table/build);
  `wow_cdbc` (DBC→CSV/JSON). This is how binaries become columns/CSVs.
- **UI/FrameXML:** `/exportinterfacefiles` (in-client, login/char-select
  console) or Gethe/InterfaceExport (local/CDN, `lua export.lua [project]
  [branch] [filter]`); Gethe/wow-ui-source, Townlong Yak.
- **Server values (authoritative stored data):** emulator DB schemas —
  TrinityCore/AzerothCore/MaNGOS `item_template.MaxDurability` (SMALLINT
  UNSIGNED, default 0, "The maximum durability of this item") — prior art that
  reverse-engineered the server math and provides the schema; plus
  wago.tools/db2 CSV exports (data-mined).
- **Server combat formulas (theorycrafting):** SimulationCraft + combat-log
  regression (for server-computed mechanics like damage/mitigation/DR — not
  static item attributes).

Our addition (not prior art): the type×quality fit + validation against an
independent source (wago.tools) — the prior art gives the data/schema; the
fit/validation is ours.

### exportInterfaceFiles dump — result (2026-12-15)

Uploaded `BlizzardInterfaceCode.zip` (5,163 files, UI-only: FrameXML/Lua/art).
41 files mention "durability", but ALL of them **read** maxDurability via the
client API — `GetInventoryItemDurability(slot)` / `C_Container.GetContainerItemDurability(bag, slot)`
return `durability, maxDurability` (current+max from the API/server), and Garrison
follower data provides `maxDurability`. The Garrison DurabilityFrame mixin
(`SetDurability(durability, maxDurability, durabilityLoss)`) only renders a
bar from those values (Clamp, loops, `width = maxDurability * ...`) — it does
NOT compute maxDurability from type×quality. There are **no**
Cquality/Ctype/Cwtype constants and no 25/17/5 durability formula in the UI.

So the formula is **not in the UI** — the UI treats maxDurability as a value
given by the client API (server-provided, or computed internally in Wow.exe).
Next lever: disassembly of Wow.exe — does the executable compute it from
type×quality (then it's in Blizzard's executable, discoverable via
disassembly), or receive it from the server (then the formula is server-side
/ a fit to server values)?

## Locked / ratified (2026-12-15)

Ratified by the owner; this ruling and the tooling/data split are locked in.

- **Reproducible work (law):** work must be reproduceable — tooling (scripts,
  harness, gates, helpers) committed to the repo; data local but PINNED
  (census/manifest sha256 + build key `wowf 1.60.1.71427` /
  `9de11845924efd4f559b27ac6b7d807b`), not in git; procedure documented
  (decision doc + skill) so anyone can re-run from repo tooling + local pinned
  data.
- **Tooling in repo / data out:** tooling committed; client data (CSVs/DB2/CASC/
  exe, exported UI contents) local-only, gitignored/untracked (`.gitignore`:
  `wow-sync/`, `*.db2`, `*.casc`, `wow-client/`). The exported UI ZIP lives in
  `~/.hermes/cache` (outside repo); `/home/ian/notthott/wow-client` (183M) is
  outside the repo.
- **Next lever:** disassembly of Wow.exe (computes vs receives) — the apt
  toolchain below.

## Disassembly toolchain (apt, Ubuntu)

    sudo apt update
    sudo apt install -y binutils gdb file python3-capstone rizin cutter upx-ucl strace ltrace
    # Ghidra (primary static decompiler; often NOT in apt — official release from ghidra.re, needs Java):
    #   sudo apt install ghidra   # if your distro ships it; else download the zip + run ghidraRun (needs a JDK/JRE)
    # Optional: dynamic analysis of the Windows PE on Linux
    sudo apt install -y wine wine64   # + winedbg/gdb
    # rizin is the maintained fork of radare2 (older); Cutter is its GUI. IDA Pro is commercial/licensed —
    # Ghidra/rizin/Cutter are free. upx-ucl unpacks UPX-packed binaries; strace/ltrace trace under wine.

    ## Client-data oracle clears blockers (2026-12-15, owner)

    The pinned client-data oracle (1.60.1.71427) is now the default to clear blockers: use it wherever
    the client answers the field (per-field tier-owner, `docs/data-precedence.md`), and let the pins
    (sha256 + build key) give determinism. For max durability the client cannot return the authoritative
    stored cap, but it derives it for formula-following items via type×quality×level — the fit/validation
    (`t_e772c76c`) clears that blocker for formula-following items, while server/CMaNGOS
    (`item_template.MaxDurability`) remains authoritative for the stored value, overrides, and exceptions.

    Determinism: the extraction is sha256-pinned (census/manifest) and keyed to build
    `wowf 1.60.1.71427` / `9de11845924efd4f559b27ac6b7d807b`, so re-runs are reproducible.