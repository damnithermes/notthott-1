### Added

- **The Moonbrook Archive comment cast, on item and quest pages.** A
  committed 100-person roster (`site/comments/cast.json`, data, not code) is
  built once by `site/comments/make_cast.py` from fixed pools: each member
  seeded `sha256("moonbrook:cast:<index>")`, race and class drawn together
  from combinations the game allowed, orc/troll/tauren names from their own
  pools, levels mixed (34 levelling, 26 in the 45–54 stretch, 40 at cap),
  gear following level. `make_cast.py --check` rebuilds and compares the
  committed bytes in memory; the roster is never invented at render time.
- **Comments seeded by `(page_kind, page_id, comment_index)` only** — no
  clock, no random, no DB recency, no request state. The same page renders
  the same commenters and the same words byte for byte; two full renders
  over the production read model are `diff -rq` clean (24,511 item pages,
  32,532 spell pages, 6,167 quest pages, 63,210 suggestions).
- **A commenter is a person before the comment exists.** Templates are
  filtered to the person's class, level band and faction first, then to the
  page's own facts. A member under a page's required level is not drawn and
  never promoted: all 6,167 quest pages were checked against
  `r_quests.required_level` — zero commenters below the floor.
- **The thread opens on the page's subject.** The opening commenter is the
  first in the seeded order who can cite a named source, and their first
  pick is a source-citing template, so a page about a drop opens on the drop,
  not on a generic line.
- **The honesty fence.** Every template declares the page facts it needs; a
  page lacking one never selects it. A build fails if a rendered body prints
  an ASCII digit, so no template can smuggle a drop chance, price or any
  figure that would read as data. The item and quest template sets carry no
  digits and no undeclared placeholders.
- **`commenter-provenance` gate.** The build fails by name if any module on
  the comment path (`site/render/src/comments.rs` and the data it reads)
  names real player data (`wow-sync/databases/characters/`, armory output,
  addon dumps). The fact builders live in that module so the gated path is
  the whole implementation, not just its renderer. A clean-room plant test
  copies the real path to a scratch tree, plants one real-data reference in
  the copy, and asserts the gate fails; the build itself was also run
  against a planted copy and exited 1 before writing a page.

### Evidence

- `cargo test -p notthott-site`: 11 passed, 0 failed (includes the
  clean-room provenance plant, the byte-stability golden, the floor filter,
  the no-fact template refusal and the first-comment subject test).
- Two sequential builds from the committed code over the production read
  model: `diff -rq` zero lines. The item-page gate runs green with the
  comments section present (plain and self-test).
- `site/comments/make_cast.py --check`: ok, 100 members; all 100
  race/class/faction triples legal; 100 unique ids and names.