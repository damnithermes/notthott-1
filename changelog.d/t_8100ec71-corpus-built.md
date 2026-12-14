### Added

- **The spell & recipe corpus ships (M2 follow-up).** The KB's named
  absences are absences no more: `db2_spells` (32,532), `db2_skill_lines`
  (154), `db2_item_sets` (545), `recipes` (2,307) and `recipe_reagents`
  (7,960 rows) are built by the deterministic ETL
  `data/importer/scripts/wow_corpus_build.py` from wago.tools DB2 CSV
  exports at the KB's own build `1.60.1.71346` (decision of parent
  t_378df3d9; source `wago.tools:db2@1.60.1.71346`, generated at the
  upstream `Last-Modified` 2026-12-09T01:20:07Z). Two sequential corpus
  builds are byte-identical (sha256 `152a0987…`), and the read model
  rebuild over the merged KB passes byte equality (sha256 `149b2315…`,
  15,216,640 bytes). The spell & recipe pages render real data at
  `/spell/<id>/` with per-field provenance, and the capability row is
  `shipped`. Counts differ from the archived r_recipes=2,349 by design —
  that archive was lineage build 1.60.1.70000; nothing was forced.
### Fixed

- Two corpus gaps are named, not papered over: `tool` is NULL on every
  recipe row (the `SpellFocusObject` export at this build carries no
  spell link) and `skill_tier` is a documented derivation from
  `SkillLineAbility.MinSkillLineRank` banded at the classic thresholds
  1/50/125/200/300 (the `SkillTier` DB2 does not exist at this build).
