#!/usr/bin/env python3
"""Build the spells/recipes corpus tables and merge them into the staged KB.

Decision (parent t_378df3d9, 2026-12-14): corpus source is wago.tools DB2
CSV exports at the KB's own wowf build. The KB is a downloaded artifact —
never hand-edited — so the corpus lands through this script and only through
this script: download CSVs -> build tables -> merge into a copy of the KB.

Two steps, deliberately split at the network boundary:

  # 1. Fetch (network; records per-table Last-Modified + sha256):
  python3 wow_corpus_build.py --download <cache-dir>

  # 2. Build (pure function of the cache; no network; deterministic —
  #    two builds over the same cache are byte-identical):
  python3 wow_corpus_build.py --cache <cache-dir> --out <merged.db>

Column mapping at build 1.60.1.71346 (verified against the cached exports):

- db2_spells      <- SpellName (ID, Name_lang) x Spell (NameSubtext_lang).
  The Spell export carries no Name_lang at this build; names live in
  SpellName. category_name stays NULL: the export set has no table linking
  spells to a category (SpellCategory absent; Spell has no category column).
- db2_skill_lines <- SkillLine (ID, DisplayName_lang), all rows.
- db2_item_sets   <- ItemSet: set_id=ID, name=Name_lang,
  required_skill=RequiredSkill (NULL when empty), item_ids_json =
  JSON array of the nonzero ItemID_0..16 in slot order.
- recipes         <- SkillLineAbility rows whose SkillLine is one of the
  eleven classic trade skill lines (below) and whose spell crafts an item
  (SpellEffect Effect=24, EffectIndex=0, EffectItemType>0 — the other
  create-item effect ids present at this build, 77/158/160, belong to
  teleports and similar with EffectItemType=0). Per row:
    name            = SpellName.Name_lang (unnamed spells are dropped)
    profession      = SkillLine.DisplayName_lang
    skill_tier      = derived: MinSkillLineRank banded by the classic tier
                      thresholds 1/50/125/200/300 -> 1..5 (apprentice..
                      master). The SkillTier DB2 does not exist at this
                      build (HTTP 400), so the tier is a documented
                      derivation, not a raw column.
    required_skill  = SkillLineAbility.MinSkillLineRank
    skill_source    = 'SkillLineAbility.MinSkillLineRank'
    tool            = NULL, always. SpellFocusObject at this build carries
                      (ID, Name_lang) only — no SpellID column — so no
                      deterministic spell->tool link exists. Consumers are
                      NULL-tolerant; the gap is named, not papered over.
    cooldown/_ms    = SpellCooldowns: RecoveryTime, else
                      CategoryRecoveryTime; NULL when both are 0/absent.
                      cooldown_source names the column used.
    output_item_id  = SpellEffect.EffectItemType
    output_item_name= the staged KB's own items.name for that id
    output_count    = SpellEffect.EffectBasePointsF (modern BasePoints
                      semantics: the value itself — Smelt Copper stores 1
                      and yields 1 bar).
    trivial_low/high= TrivialSkillLineRankLow/High
    reagent_count   = computed claim: the sum of the spell's reagent slot
                      counts (what you must gather), 0 when the spell has
                      no SpellReagents row.
- recipe_reagents <- SpellReagents Reagent_N/ReagentCount_N for the recipe
  spells: one row per slot with Reagent_N>0; count NULL only when the cell
  is empty (never coerced to 0).

Provenance: every recipes row carries source='wago.tools:db2@<build>',
build=<build> and generated_at=<the latest upstream Last-Modified among the
cache's inputs, UTC ISO-8601>. The meta table gains corpus_source,
corpus_build, corpus_generated_at and corpus_inputs (the per-table sha256 +
Last-Modified map), so every number answers where-from and how-old.

Determinism: no clock, no set iteration, every insert ordered. The output
is VACUUMed so its byte layout depends only on its content and the base
KB's bytes (the pristine upstream copy is pinned in the cache as
base-wow_forever.db with its own sha256).
"""
import csv
import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
import urllib.request
from email.utils import parsedate_to_datetime
from pathlib import Path

BUILD = "1.60.1.71346"
SOURCE = f"wago.tools:db2@{BUILD}"
ENDPOINT = "https://wago.tools/db2/{table}/csv?build=" + BUILD
# The nine raw exports the corpus is derived from. Each must exist at the
# pinned build; --download refuses to record a cache missing any of them.
TABLES = ("Spell", "SpellName", "SkillLine", "SkillLineAbility",
          "SpellReagents", "SpellEffect", "SpellCooldowns", "ItemSet",
          "SpellFocusObject")
# The eleven classic trade skill lines (SkillLine.CategoryID 11 primary,
# 9 secondary). A documented constant, not a derivation: CategoryID 9
# also holds riding and languages, which are not trades.
PROFESSION_SKILL_LINES = {
    "129": "First Aid", "164": "Blacksmithing", "165": "Leatherworking",
    "171": "Alchemy", "182": "Herbalism", "185": "Cooking",
    "186": "Mining", "197": "Tailoring", "202": "Engineering",
    "333": "Enchanting", "356": "Fishing",
}
# skill_tier bands (see docstring). Index = tier, value = the rank at
# which the tier begins.
TIER_THRESHOLDS = (1, 50, 125, 200, 300)
BASE_DB_NAME = "base-wow_forever.db"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(cache: Path) -> int:
    """Fetch the nine exports; pin Last-Modified and sha256 per table."""
    cache.mkdir(parents=True, exist_ok=True)
    inputs = {}
    for table in TABLES:
        url = ENDPOINT.format(table=table)
        req = urllib.request.Request(url, headers={"User-Agent": "notthott-corpus-build/1.0"})
        with urllib.request.urlopen(req) as resp:
            body = resp.read()
            last_modified = resp.headers.get("Last-Modified", "")
        if not last_modified:
            sys.exit(f"FAIL download: {table} came back without Last-Modified; "
                     "provenance requires an input-derived age")
        stamp = parsedate_to_datetime(last_modified).timestamp()
        (cache / f"{table}.csv").write_bytes(body)
        inputs[table] = {
            "url": url,
            "sha256": hashlib.sha256(body).hexdigest(),
            "bytes": len(body),
            "last_modified_unix": stamp,
            "last_modified_http": last_modified.strip(),
        }
        print(f"  {table}: {len(body)} bytes, Last-Modified {last_modified.strip()}")
    # The pristine upstream KB the corpus merges into. A merge is only
    # reproducible with the base bytes pinned beside the CSVs.
    base = base_db_path(cache)
    if not base.exists():
        sys.exit(f"FAIL download: pin the pristine KB first — copy it to {base}")
    inputs["base_kb"] = {
        "sha256": sha256_file(base),
        "bytes": base.stat().st_size,
        "name": BASE_DB_NAME,
    }
    (cache / "inputs.json").write_text(json.dumps(inputs, indent=2, sort_keys=True) + "\n")
    print(f"cache provenance: {cache / 'inputs.json'}")
    return 0


def base_db_path(cache: Path) -> Path:
    return cache / BASE_DB_NAME


def load_inputs(cache: Path) -> dict:
    doc = json.loads((cache / "inputs.json").read_text())
    for table in TABLES:
        path = cache / f"{table}.csv"
        if not path.is_file():
            sys.exit(f"FAIL cache: {path} missing — re-run --download")
        got = sha256_file(path)
        if got != doc[table]["sha256"]:
            sys.exit(f"FAIL cache: {table}.csv sha256 {got[:12]} != recorded "
                     f"{doc[table]['sha256'][:12]} — the cache was tampered with")
    return doc


def rows_of(cache: Path, table: str) -> list[dict]:
    with open(cache / f"{table}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def int_or_none(value):
    value = (value or "").strip()
    if value == "":
        return None
    return int(value)  # raises on garbage — loud, never silent


def skill_tier(min_rank) -> int | None:
    if min_rank is None:
        return None
    tier = None
    for index, threshold in enumerate(TIER_THRESHOLDS, start=1):
        if min_rank >= threshold:
            tier = index
    return tier


def format_cooldown(ms: int) -> str:
    if ms and ms % 60_000 == 0:
        return f"{ms // 60_000} min"
    if ms and ms % 1_000 == 0:
        return f"{ms // 1_000} sec"
    return f"{ms} ms"


def iso_utc(unix: float) -> str:
    import datetime
    return datetime.datetime.fromtimestamp(
        unix, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build(cache: Path, out: Path, kb: Path | None = None) -> int:
    inputs = load_inputs(cache)
    base = base_db_path(cache)
    got = sha256_file(base)
    if got != inputs["base_kb"]["sha256"]:
        sys.exit(f"FAIL cache: {BASE_DB_NAME} sha256 drift ({got[:12]})")
    generated_at = iso_utc(max(inputs[t]["last_modified_unix"] for t in TABLES))

    # ---- read the raw exports
    spell_subtext = {r["ID"]: r["NameSubtext_lang"] for r in rows_of(cache, "Spell")}
    spell_names = {r["ID"]: r["Name_lang"] for r in rows_of(cache, "SpellName")}
    skill_lines = {r["ID"]: r["DisplayName_lang"] for r in rows_of(cache, "SkillLine")}
    sla = rows_of(cache, "SkillLineAbility")
    reagents = rows_of(cache, "SpellReagents")
    effects = rows_of(cache, "SpellEffect")
    cooldowns = {r["SpellID"]: r for r in rows_of(cache, "SpellCooldowns")}
    item_sets = rows_of(cache, "ItemSet")

    # ---- craft spells: taught by a trade skill line AND crafts an item
    craft_effect = {}
    for r in effects:
        if (r["Effect"] == "24" and r["EffectIndex"] == "0"
                and int_or_none(r["EffectItemType"])):
            craft_effect.setdefault(r["SpellID"], r)
    recipes_out = []
    for r in sla:
        line = r["SkillLine"]
        if line not in PROFESSION_SKILL_LINES:
            continue
        spell_id = r["Spell"]
        eff = craft_effect.get(spell_id)
        name = spell_names.get(spell_id) or ""
        if eff is None or name == "":
            continue  # not a craft, or no page title
        cd = cooldowns.get(spell_id)
        cooldown_ms = cooldown_src = cooldown = None
        if cd:
            recovery = int_or_none(cd["RecoveryTime"]) or 0
            category = int_or_none(cd["CategoryRecoveryTime"]) or 0
            if recovery > 0:
                cooldown_ms, cooldown_src = recovery, "SpellCooldowns.RecoveryTime"
            elif category > 0:
                cooldown_ms, cooldown_src = category, "SpellCooldowns.CategoryRecoveryTime"
            cooldown = format_cooldown(cooldown_ms) if cooldown_ms else None
        recipes_out.append({
            "spell_id": spell_id, "name": name,
            "profession": skill_lines[line],
            "skill_tier": skill_tier(int_or_none(r["MinSkillLineRank"])),
            "required_skill": int_or_none(r["MinSkillLineRank"]),
            "skill_source": "SkillLineAbility.MinSkillLineRank",
            "tool": None,  # no deterministic spell->tool link at this build
            "cooldown": cooldown, "cooldown_ms": cooldown_ms,
            "cooldown_source": cooldown_src,
            "output_item_id": int(eff["EffectItemType"]),
            "output_item_name": None,  # filled from the KB's own items below
            "output_count": int(float(eff["EffectBasePointsF"])),
            "trivial_low": int_or_none(r["TrivialSkillLineRankLow"]),
            "trivial_high": int_or_none(r["TrivialSkillLineRankHigh"]),
            "reagent_count": 0,
            "source": SOURCE, "build": BUILD, "generated_at": generated_at,
        })
    recipes_out.sort(key=lambda r: int(r["spell_id"]))
    recipe_ids = {r["spell_id"] for r in recipes_out}

    # ---- reagents (reagent_count is computed here, not at read time)
    reagent_rows = []
    reagent_totals = {}
    for r in reagents:
        spell_id = r["SpellID"]
        if spell_id not in recipe_ids:
            continue
        total = 0
        for slot in range(8):
            item = int_or_none(r[f"Reagent_{slot}"])
            if not item:
                continue
            count = r[f"ReagentCount_{slot}"].strip()
            count = int(count) if count else None  # empty -> NULL, never 0
            if count:
                total += count
            reagent_rows.append((spell_id, str(slot), item, count))
        reagent_totals[spell_id] = total
    reagent_rows.sort(key=lambda t: (int(t[0]), int(t[1])))
    for row in recipes_out:
        row["reagent_count"] = reagent_totals.get(row["spell_id"], 0)

    # ---- db2_spells / db2_skill_lines / db2_item_sets
    spells_out = []
    for spell_id in sorted(spell_names, key=int):
        name = spell_names[spell_id]
        if not name:
            continue
        spells_out.append((spell_id, name,
                           spell_subtext.get(spell_id) or None, None))
    skill_lines_out = sorted(
        ((sid, name) for sid, name in skill_lines.items()), key=lambda t: int(t[0]))
    sets_out = []
    for r in item_sets:
        ids = [v for i in range(17)
               if (v := int_or_none(r[f"ItemID_{i}"]))]
        sets_out.append((r["ID"], r["Name_lang"],
                         int_or_none(r["RequiredSkill"]),
                         json.dumps(ids, separators=(",", ":"))))
    sets_out.sort(key=lambda t: int(t[0]))

    # ---- merge into a copy of the pinned base KB
    item_names = {}
    if kb is not None:
        conn = sqlite3.connect(f"file:{kb}?mode=ro", uri=True)
        try:
            item_names = dict(conn.execute("select id, name from items"))
        finally:
            conn.close()
    for row in recipes_out:
        row["output_item_name"] = item_names.get(row["output_item_id"])
    if out.exists():
        out.unlink()
    shutil.copy2(base, out)
    conn = sqlite3.connect(out)
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS db2_spells (
                spell_id TEXT PRIMARY KEY, name TEXT, subtext TEXT,
                category_name TEXT);
            CREATE TABLE IF NOT EXISTS db2_skill_lines (
                skill_line_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE IF NOT EXISTS db2_item_sets (
                set_id INTEGER PRIMARY KEY, name TEXT, required_skill INTEGER,
                item_ids_json TEXT);
            CREATE TABLE IF NOT EXISTS recipes (
                spell_id TEXT PRIMARY KEY, name TEXT, profession TEXT,
                skill_tier INTEGER, required_skill INTEGER, skill_source TEXT,
                tool TEXT, cooldown TEXT, cooldown_ms INTEGER,
                cooldown_source TEXT, output_item_id INTEGER,
                output_item_name TEXT, output_count INTEGER,
                trivial_low INTEGER, trivial_high INTEGER,
                reagent_count INTEGER, source TEXT, build TEXT,
                generated_at TEXT);
            CREATE TABLE IF NOT EXISTS recipe_reagents (
                spell_id TEXT, slot TEXT, item_id INTEGER, item_name TEXT,
                count INTEGER);
        """)
        conn.executemany("insert or replace into db2_spells values (?,?,?,?)",
                         spells_out)
        conn.executemany("insert or replace into db2_skill_lines values (?,?)",
                         skill_lines_out)
        conn.executemany("insert or replace into db2_item_sets values (?,?,?,?)",
                         sets_out)
        conn.executemany(
            "insert or replace into recipes values "
            "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [tuple(row[k] for k in (
                "spell_id", "name", "profession", "skill_tier",
                "required_skill", "skill_source", "tool", "cooldown",
                "cooldown_ms", "cooldown_source", "output_item_id",
                "output_item_name", "output_count", "trivial_low",
                "trivial_high", "reagent_count", "source", "build",
                "generated_at")) for row in recipes_out])
        conn.executemany(
            "insert into recipe_reagents values (?,?,?,?,?)",
            [(sid, slot, item, item_names.get(item), count)
             for sid, slot, item, count in reagent_rows])
        conn.executemany(
            "insert or replace into meta values (?,?)",
            [("corpus_source", SOURCE),
             ("corpus_build", BUILD),
             ("corpus_generated_at", generated_at),
             ("corpus_inputs", json.dumps(
                 {t: inputs[t] for t in list(TABLES) + ["base_kb"]},
                 sort_keys=True))])
        conn.commit()
        conn.execute("VACUUM")
        check = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if check != "ok":
            sys.exit(f"FAIL integrity: {check}")
        counts = {
            table: conn.execute(f"select count(*) from {table}").fetchone()[0]
            for table in ("db2_spells", "db2_skill_lines", "db2_item_sets",
                          "recipes", "recipe_reagents")
        }
    finally:
        conn.close()
    print(f"corpus merged: {out}")
    print(f"  db2_spells={counts['db2_spells']} "
          f"db2_skill_lines={counts['db2_skill_lines']} "
          f"db2_item_sets={counts['db2_item_sets']}")
    print(f"  recipes={counts['recipes']} "
          f"recipe_reagents={counts['recipe_reagents']}")
    print(f"  generated_at={generated_at} source={SOURCE}")
    print(f"  sha256={sha256_file(out)}")
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "--download":
        if len(argv) != 2:
            sys.exit("usage: wow_corpus_build.py --download <cache-dir>")
        return download(Path(argv[1]))
    cache = kb = out = None
    i = 0
    while i < len(argv):
        if argv[i] == "--cache":
            cache = Path(argv[i + 1]); i += 2
        elif argv[i] == "--kb":
            kb = Path(argv[i + 1]); i += 2
        elif argv[i] == "--out":
            out = Path(argv[i + 1]); i += 2
        else:
            sys.exit(f"unknown argument {argv[i]!r}")
    if cache is None or out is None:
        sys.exit("usage: wow_corpus_build.py --cache <dir> --out <db> [--kb <db>]")
    return build(cache, out, kb)


if __name__ == "__main__":
    sys.exit(main())
