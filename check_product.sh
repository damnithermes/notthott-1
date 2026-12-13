#!/bin/sh
# check_product.sh — the one product-checks entry point.
#
# Runs every product-honesty gate and product suite. Green means: the numbers
# a page serves are real, sourced and fresh; one market one book holds; no
# model in the served loop; the docs agree with the tree; the importer and
# product tools behave as declared. This is what CI's product-checks job runs
# and what you run locally before pushing.
#
# Retired 2026-12-13: the agent-process harness (gates registry, ratchet,
# signed sets, adjudication, watchdogs). These checks need only a Python 3
# runner and this checkout.
#
# Host-local, not here (need staged databases under wow-sync/databases):
#   python3 testing/serve.py            (build wow_read.db first)
#   python3 testing/provenance_gate.py --root $HOME/notthott --exports …
#
# On the operator's host, two cases can drift from a clean checkout because
# staged (gitignored) databases exist: site_gates' flip-npc-golden and
# ask_eval --strict read what the staged data actually says. CI — a clean
# checkout — is the contract; a red local run on exactly those two is the
# staged data being newer than the fixture, not a defect.
set -u
cd "$(dirname "$0")"
fail=0
run() {
    label="$1"; shift
    printf '%s\n' "=== $label"
    if ! "$@"; then
        echo "FAIL: $label"
        fail=1
    fi
}

# --- product suites ----------------------------------------------------------
run "importer mutation suite" python3 testing/import_stress.py
run "money contract"          python3 testing/money_contract.py
run "money self-test"         python3 testing/money_contract.py --self-test
run "portability (static)"    python3 testing/portability.py
run "portability self-test"   python3 testing/portability.py --self-test
run "auction stress"          python3 testing/auction_stress.py
run "leveling smoke"          python3 wow-leveling/router/scripts/smoke_check.py --dir wow-leveling/tests/golden/douglas-falcon
run "leveling smoke self"     python3 wow-leveling/router/scripts/smoke_check.py --dir wow-leveling/tests/golden/douglas-falcon --self-test
run "quest endpoints"         python3 wow-leveling/router/scripts/quest_endpoints.py --self-test
run "char guide"              python3 wow-leveling/router/scripts/char_guide.py --self-test
run "forge plan"              python3 wow-leveling/router/scripts/gps/forge_plan.py --self-test
run "ah settings"             python3 wow-auction/router/scripts/ah_settings.py --self-test
run "timeline ledger"         python3 wow-timeline/tests/test_ledger.py
run "client build probe"      python3 wow-sync/router/scripts/client_build_probe.py --self-test
run "fetch pages"             python3 wow-sync/router/scripts/fetch_pages.py --self-test
run "item source overlay"     python3 wow-sync/router/scripts/test_item_source_overlay.py

# --- product-honesty gates ---------------------------------------------------
run "numbers gate"        python3 testing/numbers_gate.py
run "numbers self-test"   python3 testing/numbers_gate.py --self-test
run "claims audit"        python3 testing/claims.py
run "claims self-test"    python3 testing/claims.py --self-test
run "precedence gate"     python3 testing/precedence_gate.py
run "precedence self"     python3 testing/precedence_gate.py --self-test
run "provenance self"     python3 testing/provenance_gate.py --self-test
run "docs gate"           python3 testing/docs_gate.py
run "docs self-test"      python3 testing/docs_gate.py --self-test
run "vendor gate"         python3 testing/vendor_gate.py
run "vendor self-test"    python3 testing/vendor_gate.py --self-test
run "no-model gate"       python3 testing/no_model_gate.py
run "no-model self-test"  python3 testing/no_model_gate.py --self-test
run "question gate"       python3 testing/question_gate.py
run "question self-test"  python3 testing/question_gate.py --self-test
run "site gates"          python3 testing/site_gates.py
run "site gates self"     python3 testing/site_gates.py --self-test
run "absence gate"        python3 testing/absence_gate.py
run "absence self-test"   python3 testing/absence_gate.py --self-test
run "capability gate"     python3 testing/capability_gate.py
run "capability self"     python3 testing/capability_gate.py --self-test
run "coverage gate"       python3 testing/coverage_gate.py
run "coverage self"       python3 testing/coverage_gate.py --self-test
run "changelog"           python3 testing/changelog.py --check
run "changelog self"      python3 testing/changelog.py --self-test
run "serve gate"          python3 testing/serve_gate.py
run "serve gate self"     python3 testing/serve_gate.py --self-test
run "style gate"          python3 testing/style_gate.py
run "style self-test"     python3 testing/style_gate.py --self-test
run "link gate"           python3 testing/link_gate.py
run "link self-test"      python3 testing/link_gate.py --self-test
run "layout gate"         python3 testing/layout_gate.py --self-test
run "map gate"            python3 testing/map_gate.py
run "map self-test"       python3 testing/map_gate.py --self-test
run "mapping gate"        python3 testing/mapping_gate.py
run "mapping self-test"   python3 testing/mapping_gate.py --self-test
run "learning gate"       python3 testing/learning_gate.py
run "learning self-test"  python3 testing/learning_gate.py --self-test
run "search eval"         python3 testing/search_eval.py
run "search self-test"    python3 testing/search_eval.py --self-test
run "ask eval"            python3 testing/ask_eval.py --strict
run "ask self-test"       python3 testing/ask_eval.py --self-test
run "live read self"      python3 testing/live_read.py --self-test
run "refusal census"      python3 testing/refusal_census.py
run "refusal self-test"   python3 testing/refusal_census.py --self-test
run "data census"         python3 testing/data_census.py --check-doc
run "data census self"    python3 testing/data_census.py --self-test
run "issue links"         python3 testing/issue_links.py
run "issue self-test"     python3 testing/issue_links.py --self-test
run "item repair cost"    python3 testing/item_repair_cost_gate.py --self-test
run "item sweep"          python3 testing/item_sweep_gate.py --self-test
run "repair cost"         python3 testing/repair_cost_gate.py --self-test
run "price history"       python3 testing/price_history_gate.py
run "price history self"  python3 testing/price_history_gate.py --self-test
run "price supply"        python3 testing/price_supply_gate.py
run "price supply self"   python3 testing/price_supply_gate.py --self-test
run "quest log coverage"  python3 testing/quest_log_coverage_gate.py
run "quest log self"      python3 testing/quest_log_coverage_gate.py --self-test
run "reputation"          python3 testing/reputation_standing_gate.py
run "reputation self"     python3 testing/reputation_standing_gate.py --self-test
run "trainer services"    python3 testing/trainer_services_gate.py --self-test
run "page gallery"        python3 testing/page_gallery.py --self-test
run "design gate"         python3 testing/design_gate.py
run "design self-test"    python3 testing/design_gate.py --self-test
run "exploration"         python3 testing/exploration_capture_gate.py --self-test
run "observed capture"    python3 testing/observed_capture_gate.py --self-test
run "worker env gate"     python3 testing/worker_env_gate.py --self-test
run "addon release"       python3 testing/addon_release.py
run "addon release self"  python3 testing/addon_release.py --self-test
run "addon release ctr"   python3 testing/addon_release.py --contract
run "addon harness"       python3 testing/addon_harness.py --self-test
run "avatar geoset"       python3 testing/avatar_geoset.py --self-test
run "promoter self-test"  python3 testing/promote.py --self-test

if [ "$fail" -ne 0 ]; then
    echo "PRODUCT-CHECKS: RED"
    exit 1
fi
echo "PRODUCT-CHECKS: GREEN"
