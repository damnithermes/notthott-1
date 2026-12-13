# site/

The rendered product. Static pages pre-generated from the databases: a
visitor with no agent and no context reaches every answer at a URL.

This module owns: page templates, static assets, the pre-render pipeline,
the URL structure. It does not own data truth — it renders what `data/`
builds, and it never fills a gap from memory: a missing value renders as a
named absence, with the reason.

Currently empty on purpose. The first card here declares its tiers in the
same change (which source owns each rendered field), per the surviving
precedence discipline.
