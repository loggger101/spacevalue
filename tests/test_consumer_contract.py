# -*- coding: utf-8 -*-
"""The names other repositories read, declared here so removing one is loud.

economicspace pins a TAG of this package and installs its price releases as
its Stage 2.  Its `modules/mineral_value.py` re-exports the names below, and
the rest of that repository reads them as `master.<name>`: the destination
list feeds its command line and dashboard, and its `verify_stage2.py`
recomputes every installed row through the judgement tables.  Two repositories
split out of it read this package directly: spacemission, which is its Stage 4,
and spacesheet, which re-derives a price from the constants below.  A name
dropped between releases is found only when somebody installs the new tag and
an import fails.

A failure here does not mean the name must come back.  It means the change is
BREAKING for that consumer: a minor-version bump while this is 0.x, a line in
CHANGELOG.md, and the matching edit to whichever of them reads it.

The lists are typed, not derived: reading them out of the consumers would need
those repositories checked out, which CI does not have, and a check that skips
on every run is no check.  Refresh them by grepping economicspace's
`modules/mineral_value.py` for `spacevalue.` and `_sv.`, and the other two for
`spacevalue`.
"""

import spacevalue
from spacevalue import cargo, catalog

# Top-level names, each also in `__all__` so the wheel step covers them.
CONSUMER_SURFACE = (
    "__version__", "DATA_VERSION",
    "DELIVERY_DESTINATIONS", "MINERAL_REFERENCE", "ANNUAL_WORLD_PRODUCTION_KG",
    "annual_market_kg", "in_space_utility", "validate",
    "table_filename", "ASSET_MANIFEST",
    # Its Stage 2 installs a release with these.
    "install_release", "installed_release", "ReleaseError",
    # Its tests of `verify_stage2.py` build a table to hold it to.
    "QUOTES_DIR", "build_mineral_value_catalog",
)

# Names of `spacevalue.catalog` reached there.  A private name a consumer
# reaches is a contract all the same, and this is where it is written down.
CATALOG_SURFACE = (
    # economicspace's adapter re-exports these.
    "_COMMODITY_CLASS", "_UNLIMITED_MARKET_KG",
    "_DELIVERY_LEGS", "_LEO_USD_PER_KG", "delivered_cost_usd_per_kg",
    # spacemission's `check_docs.py` derives MODEL.md's price table with these.
    "downleg_cost_usd_per_kg", "in_space_price_usd_per_kg",
    "load_metal_snapshot", "metal_prices_from_quotes",
    # spacesheet's worksheet works a price out from these and cites each.
    "IN_SPACE_ANNUAL_DEMAND_KG", "IN_SPACE_PROCESSING_KWH_PER_KG",
    "_DEMAND_SHARE_BY_CLASS", "_INSPACE_PLANT_LIFE_YR",
    "_INSPACE_PLANT_THROUGHPUT_KG_YR", "_INSPACE_PLANT_USD_PER_KG",
    "_INSPACE_POWER_USD_PER_W",
)

# What spacemission's `calc.py` imports from `spacevalue.cargo`: the twenty its
# own code calls, then five it imports only so spacesheet and economicspace's
# `master.<name>` reach them.
# Refresh it from calc's `from spacevalue.cargo import (...)` block.
CARGO_SURFACE = (
    "market_table", "_PHASES_COL", "_DETAILED_COL", "_parse_phases",
    "_row_phases", "_row_water_fraction", "_REFINING_COLS", "_NET_PRICE_COL",
    "asteroid_refinery", "refinery_plant_kg", "_hold_refining",
    "asteroid_bulk_value_usd_per_kg", "phase_market_key", "phase_market_kg",
    "asteroid_phase_table", "saturation_price_multiplier",
    "_delivery_window_yr", "_capped_sale_value", "optimal_payload_mix",
    "asteroid_best_phase_usd_per_kg",
    "RARE_METAL_ELEMENTS", "FRACTION_TO_MINERAL", "_INSEPARABLE",
    "_RESIDUAL_PHASE", "_PHASE_MARKET_ALIAS",
)

# What a published release's manifest carries that economicspace reads.
MANIFEST_KEYS = ("release_tag", "pipeline_version", "catalog_date",
                 "quote_snapshot", "destinations", "files")
FILE_KEYS = ("bytes", "sha256")


def test_every_top_level_name_still_exists():
    missing = [n for n in CONSUMER_SURFACE if not hasattr(spacevalue, n)]
    assert not missing, ("economicspace reads these and this package no longer "
                         "exports them: " + ", ".join(missing))


def test_the_top_level_contract_is_public():
    undeclared = [n for n in CONSUMER_SURFACE
                  if n not in spacevalue.__all__ and n != "__version__"]
    assert not undeclared


def test_every_catalog_name_still_exists():
    missing = [n for n in CATALOG_SURFACE if not hasattr(catalog, n)]
    assert not missing, ("a consumer reaches these and spacevalue.catalog "
                         "no longer has them: " + ", ".join(missing))


def test_the_recorder_codec_still_exists():
    """spacemission's `checks/cargo_golden.py` records with these."""
    from spacevalue import _cargo_codec
    assert hasattr(_cargo_codec, "Encoder") and hasattr(_cargo_codec, "Decoder")


def test_every_cargo_name_still_exists():
    missing = [n for n in CARGO_SURFACE if not hasattr(cargo, n)]
    assert not missing, ("spacemission imports these and "
                         "spacevalue.cargo no longer has them: "
                         + ", ".join(missing))


def test_a_manifest_carries_what_the_installer_reads(tmp_path):
    import json
    m = spacevalue.build_release("metals-2026-10-07", str(tmp_path))
    assert [k for k in MANIFEST_KEYS if k not in m] == []
    for entry in m["files"].values():
        assert [k for k in FILE_KEYS if k not in entry] == []
    on_disk = json.load(open(str(tmp_path / spacevalue.ASSET_MANIFEST)))
    assert on_disk == m


def test_the_table_filename_is_the_asset_name_economicspace_downloads():
    assert spacevalue.table_filename("cislunar") == "mineral_value_catalog.cislunar.csv"


def test_every_config_field_has_help():
    """economicspace's dashboard shows a field's comment block as its help.

    Its Stage 2 config is its own now, but the rule is the family's, and a
    reader of this config deserves the same.
    """
    import ast
    import inspect
    src = inspect.getsource(catalog)
    lines = src.split("\n")
    node = next(n for n in ast.walk(ast.parse(src))
                if isinstance(n, ast.ClassDef) and n.name == "MineralValueConfig")
    bare = []
    for stmt in node.body:
        if not (isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name)):
            continue
        above = lines[stmt.lineno - 2].strip()
        trailing = "#" in lines[stmt.lineno - 1].split("=", 1)[-1]
        if not (above.startswith("#") or trailing):
            bare.append(stmt.target.id)
    assert not bare, "MineralValueConfig fields with no help comment: %s" % bare
