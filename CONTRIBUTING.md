# Contributing

Repository policy for `notthott`. `AGENTS.md` covers how the toolchain is
used; this file covers how the repository is run.

## The issue tracker is the backlog of record

- Anything known-broken, known-slow or deferred gets an issue **the moment it is
  known**. A gate that is red by design, a debt item named in a commit message,
  a data gap noticed while questing — all of it becomes an issue. If it is not
  an issue, it is not tracked, and it will be forgotten by the next session.
- Work starts from an issue. The commit body references it (`closes #12`), so
  closing is done by the commit and the link survives a rebase.
- Titles are `<module>: <imperative phrase>` — `importer: persist the open quest
  log`, `ci: make the portability check blocking`. The module prefix is the
  directory name, so a filtered board maps one-to-one onto the tree.
- The label vocabulary is **closed**: `bug`, `debt`, `data`, `ci`, `contract`,
  `policy`, `blocked`. Adding a label is a policy change; the point of a closed
  set is that `label:debt` means the same thing in six months.

## The issue is the record of the change; the card is the record of the work

The board and the tracker answer different questions. This rule keeps them
agreeing without merging them.

- When a card's handoff changes behaviour an issue covers, the handoff
  **comments the issue** with what landed and the evidence for it — the command,
  the commit, the page. A reader of the issue should never have to find the board
  to learn the issue is out of date — `testing/issue_links.py` refuses an open
  issue a merge references with nothing recorded on it since.
- When the change finishes the issue, the pull request says `Closes #N`, so the
  merge closes it. A step towards one says `Refs #N`; a change with nothing to
  track says `No issue: <why>`. The template's blank `Closes #` line is none of
  these three.
- The check is `python3 testing/issue_links.py`. Offline it replays recorded
  cases; `--live` reads the open issues and merged pull requests through `gh` and
  refuses two shapes — a merge that names no issue at all, and an open issue a
  merge or commit references with nothing recorded on it since. It reports;
  closing stays a person's act.

## Contributing a fact: the ground-truth template

One issue is one fact: a single value on a single page, filed through
`.github/ISSUE_TEMPLATE/ground-truth.yml`. The form asks the four things a
player can state about themselves — character name, class, race and ruleset —
plus the page, the section of that page, the field and the value. Attribution
is in-game, not an email address: a contributor is their WoW character (owner
decision, 2026-12-12), and the character answers travel together as the row's
credit, checkable against the Armory importer.

Every question on the form is one field of a ledger row, and the mapping
between the two vocabularies is written down in the comment at the top of the
template file, so a filed issue can be read by machine without a human
re-typing it. The row format itself is fixed by the ground-truth brief (card
`t_c561c4d9`); the gate that judges rows is a separate card (`t_c6e2c20b`) and
is not this file's subject.

The one rule, in the contributor's words: **the client decides the value.** If
what you saw disagrees with the pinned client export, the row is refused —
every time, no exceptions — and the refusal names a code. That is a property
of the judge, not a verdict on anyone: a mistaken filing cannot put a wrong
fact on the site, because the export decides the value. A correction is a
fresh filing; rows are not edited.

What the form deliberately lacks: a notes box, an "other" option on any
closed list, and any question whose answer is not a field of the row. Prose
around a fact is how a refusal becomes an argument; the row admits none.

An example issue, filled — how GitHub renders the form's answers (the static
guidance block the form prepends is omitted here; the character is
illustrative, the numbers are the ones `docs/data-precedence.md` records for
item 19019):

```text
### Character name

Thalestra

### Class

Mage

### Race

Gnome

### Ruleset

Normal

### Page

/item/19019

### Section of the page

From the game client (1.60.1.71139)

### Field

item.sell_price

### Value

255355

### How you saw it

vendor-window

### Evidence

https://example.invalid/vendor-window-19019.png

### Client query (optional)

SELECT SellPrice FROM ItemSparse WHERE ID = 19019;
```

## Commits

- Conventional prefixes: `feat:`, `fix:`, `docs:`, `test:`, `build:`, `chore:`,
  `refactor:`. Imperative subject, under 72 characters.
- The body says **why**, and names the evidence. "Verified by X" only if X ran.
- Every commit leaves the tree runnable: `python3 testing/import_stress.py`, the
  guide checker, and the turn-in canaries pass before the commit exists.
- Never commit secrets, the game client, a wholesale upstream checkout (polestar
  and its fixtures are fetched), generated guides, or the dump corpus —
  `testing/vendor_gate.py` refuses tracked client art and a clone whose HEAD is
  not its recorded commit. `.gitignore`
  is the enforcement; a commit that needs an exception is a bug in the ignore file.
  A single file carried inside the repository is not that — see *Vendoring*.
- **A `Co-authored-by` trailer must name an address we control, and
  `testing/commit_identity.py` is the check.** GitHub credits
  co-authors by resolving the email, not the name, so an address verified on
  somebody else's account makes them a co-author of your commit: a trailer with
  `hermes@nousresearch.com` put an unrelated account on seventeen commits here.
  Allowed: `351139622+damnithermes@users.noreply.github.com` and
  `hermes@weedlun.me`. The checker runs as a lane in the registry, and as a
  commit-msg hook (`git config core.hooksPath ops/hooks`, once per clone), so it
  refuses the commit rather than being discovered later.

## Branches and review

- `main` is the trunk and is always releasable — `testing/merge_pr.py` refuses a
  merge unless every check is SUCCESS on the exact head sha, so a red head cannot
  land. Tags are cut from it.
- **Pull request required** when a change touches any of: a state contract
  (`wow-character/STATE-CONTRACT.md`), the importer, the guide drafter, or a
  gate (a CI check, a fixture, a canary). Those are the places where a silent
  change costs a whole guide rather than one file.
- Two maintainers means the second person reviews. A solo change waits for CI,
  ticks the PR checklist, and lands through a PR green on CI; the checklist is
  what substitutes for a reviewer, so it is not optional.
- A contribution from outside is reviewed on the same terms and needs no
  invitation: an issue for the change, a PR that passes CI, the checklist. If a
  green PR sits unanswered for a week, that is a bug in this project, not in the
  contribution.

## Working on one machine

One change, one branch, one checkout at a time; fetch and confirm `git log -1`
before touching anything. Parallel workers without lanes produced one thing
reliably: a tree nobody can explain. The board contract that once enforced this
in software retired with the 2026-12-13 harness cut — the discipline stays,
the machinery does not.

## Gates

CI must pass these on Linux — `check_product.sh` runs them, and the
`product-checks` job is what branch protection requires. Windows and macOS are unsupported — the
gates do not run there, so a change that breaks them is not caught.

| Gate | Command | What it refuses |
|---|---|---|
| Importer mutations | `python3 testing/import_stress.py` | a dump shape the importer mishandles |
| Checker self-test | `smoke_check.py --dir <golden> --self-test` | a checker that stops catching planted defects |
| Golden draft | `smoke_check.py --dir wow-leveling/tests/golden/douglas-falcon` | a draft that drifts from its evidence |
| Turn-in zones | `quest_endpoints.py --self-test` | trusting a quest's `zone` field as its turn-in |
| Auction scope | `ah_settings.py --self-test` and `--scope` on the canary settings | a resolver that reads a built-in identity or market |
| Auction planner | `auction_plan.py --self-test` | a plan that spends a reagent stack twice or sells past the book |
| Auction report + stress | `testing/auction_stress.py` | a report that contradicts its own prices, a refusal that tracebacks, or an identity literal back in module code |
| Chat read model | `testing/site_gates.py` | a search that returns NULL names, a view schema with no blocks, or a drifting golden item page |
| Chat intent corpus | `testing/ask_eval.py --self-test` and `testing/ask_eval.py --strict` | a phrasing that no longer reaches the capability it names, an import that is a dependency rather than a module living beside `ask.py`, or a corpus that stops covering an intent |
| Docs: intent and db paths | `testing/docs_gate.py --self-test` and `testing/docs_gate.py` | a rule doc that stops naming the visitor or names a file nobody can open, a credit row without a link or terms, a 0-byte `.db` at a path `db_paths.py` does not resolve, or a registered rule sentence living outside its home (or an abbreviation missing its pointer, per `testing/canonical-sentences.json`) |
| Claims: falsifiers present | `testing/claims.py --self-test` and `testing/claims.py` | a claim with no falsifier — a lineage with no reference artefact, a comparative number with no source, a route the capability manifest does not carry, or a prose rule with no gate — and a debt row dropped while its finding remains |
| Design system | `testing/design_gate.py --self-test` and `testing/design_gate.py` | a `--bs-` name the pinned release does not have, a colour pair under its AA floor, a component with no implementation, a surface the router draws but the map lacks, or a bare `!important` in the site's CSS |
| Timeline ledger | `python3 wow-timeline/tests/test_ledger.py` | a ledger that is not the bytes its inputs produce |
| Issue links | `python3 testing/issue_links.py --self-test` and `python3 testing/issue_links.py` | a merged pull request that names no issue, or an open issue a merge references with nothing recorded on it since |
| Portability | `python3 testing/portability.py` | a literal home path, a CRLF artifact, a cross-module `router/` path |
| Vendoring | `python3 testing/vendor_gate.py` | a tracked file under a `scope` root recorded in `vendor/MANIFEST.json` with no entry, a wrong hash, a licence this tree cannot carry, or a present clone whose `HEAD` is not its recorded commit — the scope and the clone list are the rules in `vendor/README.md` |

A new gate arrives with a canary that fails when the gate is blinded. A gate
without a canary is decoration.

### Where a gate's purpose is recorded

Six homes, each with one job, none restating another:

| question | file | kept true by |
|---|---|---|
| what runs, and in what order | `testing/gates.py` — the lane registry (63 lanes today) | `python3 testing/gates_parity.py` refuses a pipeline that drifts from the registry |
| why a lane exists, what it proves, its escape and its digest boundary | `docs/gates/INTENT.md` — one row per lane, plus the workflow-only supplement | `python3 testing/gate_intent.py` refuses a lane with no row or a row with no lane |
| the full explanation: the defect that created the gate, what it refuses, what a green run looks like | the gate's own module docstring | the gate's `--self-test`, which plants the defect the docstring names |
| how the mechanism runs: highway, cache, receipt, parity, `--prove` | `testing/README.md` | `python3 testing/highway.py --prove` |
| the job shape and which lanes run in which job | `.github/workflows/ci.yml` | `python3 testing/gates_parity.py`, registry against workflow |
| the reader's index: gate, command, what it refuses | the table above | `python3 testing/gate_intent.py` for the lane names; the prose is a subset, and the registry is what runs |

A new gate is a registry lane plus its INTENT row, its docstring and its
`--self-test`. A gate with no canary is deleted, not renamed.

### Where the pipeline runs

`.github/workflows/ci.yml` runs on the self-hosted runner `notthott-host`, the
machine that holds this checkout. GitHub-hosted minutes for this private
repository are exhausted, and any minute past the included quota is billable;
self-hosted minutes are not, so the pipeline has a home that costs nothing. The
trade is worth naming: the runner is not a sandbox, and CI here is a **gate, not
isolation**. A job that writes outside its workspace can reach the development
tree, and any branch pushed by a collaborator runs arbitrary code on the host as
the runner's user. That is acceptable only because the repository is private and
the people who can push are the owner and the agent. It would not be acceptable
on a public repository, and the workflow does not pretend otherwise. One runner
means the three jobs serialise: a run queues behind the one before it.

## Vendoring

Nothing is installed here, but not everything is written here. The site may
import a third-party package, and only in one way:

1. Copy the file(s) into `vendor/<name>/`, keeping the upstream licence file.
2. Add an entry to `vendor/MANIFEST.json`: `name`, `version`, `licence`,
   `upstream` (a URL), `files` with a sha256 each, and `python_module` when the
   copy is importable.
3. `python3 testing/vendor_gate.py` and `python3 testing/site_gates.py` must pass.

`vendor/README.md` has the detail, including what does not belong there. A
dependency with a native build step is out: a clone has to run with Python and
nothing else. Blizzard assets are out for a different reason — display only,
never committed: `testing/vendor_gate.py` refuses a tracked client file,
because Blizzard's artwork is display-only and this tree never carries a byte
of it.

## Adding a capability

The path through the site, in order, so a new answer is not a scavenger hunt:

1. `wow-site/CAPABILITIES.md` — a row: what a visit can reach, its schema id,
   its route, and a card id while it is still `not-yet`.
2. `wow-site/view.py` — the schema in `SCHEMAS` and the document it builds.
3. `wow-site/server.py` — the route. This file is the only place that knows a URL.
4. `testing/fixtures/chat-intent-corpus/cases.json` — the line a player would
   type, the outcome expected, and `why`. Verbatim player text gets a `source`.
5. `python3 testing/capability_gate.py` and `python3 testing/ask_eval.py`.

If a question cannot be answered yet, say so in the corpus rather than leaving
it out: the case is the issue's acceptance criterion and the roadmap at once.

## Data rule

Every number carries a source and an age. Check the record, not the recollection:
quest turn-ins live in `end.npc` spawn zones, not in the quest's `zone` field;
market prices live in the snapshot with its timestamp, not in what the price was
yesterday. When two sources disagree, report the conflict and leave the value
unresolved — an invented number is worse than a missing one.

## Releases

`VERSION` holds the toolchain version, which is independent of the addon TOC.
A snapshot is tagged `v<version>` on `main` and documented in
`RELEASES/<version>.md`, which pins the verification runs and says what is
deliberately not in version control. `CHANGELOG.md` follows Keep a Changelog.
Bump and tag only from a clean tree where every gate above passes. The v1.0
release additionally requires documented compatibility, two consecutive passing
release candidates, and owner sign-off — the one radio moment the workflow
reserves for the owner.

Release versioning and names follow the convention in `AGENTS.md` §Releases:
SemVer `X.Y.Z` since 2026-12-06, an ordered target blueprint without dates, and
a one-word verified Warcraft proper noun as the human title, recorded in
`RELEASES/NAMES.md`. The convention is non-blocking; `v0.10.0 — Norgannon` is the
pinned name for the inventory work.
