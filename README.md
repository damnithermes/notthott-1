# Notthott — the reboot

A Wowhead-class database site for WoW Forever where every answer carries a
source and an age. This repo is the reboot: started in alignment with the
product goals instead of arriving at them.

The founding intent, the language bake-off and its addendum, the Rust spike
verdict and the read-model seam contract live in
[`docs/decisions/`](docs/decisions/). They are the constitution; this
README is just the door.

## Modules

| module | owns |
|---|---|
| [`site/`](site/) | the rendered product — static pages pre-generated from the databases |
| [`data/`](data/) | the data engine — Rust, provenance-newtyped, the importer's future home |
| [`addon/`](addon/) | the in-game collector — the community's own observations, structured |

Rules that survive the reboot, from the founding intent: determinism
everywhere (no clock, no random, no set iteration), no model in the loop
between source and page, and every number in the tree carries its source and
its age. The full text is in the founding intent; the constitution lives in
the docs, not in slogans.

## Status

Scaffold. Every capability is `not-yet` — see
[`CAPABILITIES.md`](CAPABILITIES.md). The predecessor proof of concept lives
at [`ianweedlun/notthott`](https://github.com/ianweedlun/notthott); the
pre-reboot history of this repo is preserved under the `archive/*` tags.
