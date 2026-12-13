# addon/

The in-game collector. The WoW Forever addon that gathers structured
observations from play — the community's own data, with collection
mechanics the client can verify.

This module owns: the Lua addon, its TOC, its saved-data format, and the
export path into `data/`. It does not own any interpretation of the data it
collects — collection and interpretation are different modules with
different failure modes.

Currently empty on purpose. The collector's design restarts from the
founding intent: an observation carries who saw it, when, and on which
client build, or it is not an observation.
