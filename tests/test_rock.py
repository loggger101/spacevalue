# -*- coding: utf-8 -*-
"""The full makeup: every rock mineral's elements, and what taking it apart gives."""
import json

import pandas as pd
import pytest

from spacevalue import catalog, local_supply, rock

ROWS = {r["name"]: r for r in catalog.MINERAL_REFERENCE}


def test_a_formula_adds_to_the_whole():
    for name, row in ROWS.items():
        parts = rock.elements(row)
        if parts:
            assert sum(parts.values()) == pytest.approx(1.0, abs=0.006), name
    assert rock.by_formula("Mg2SiO4")["oxygen"] == pytest.approx(4 * 15.999 / 140.691, abs=1e-6)
    # not a formula, so no answer rather than half of one
    for text in ("(Mg,Fe)2SiO4", "(varies)", "alpha-(Fe,Ni)", "Xx2O", ""):
        assert rock.by_formula(text) == {}


def test_only_a_family_has_no_elements():
    without = {n for n, r in ROWS.items() if not rock.elements(r)}
    assert without == set(rock.FAMILY.values()) | {"oxides"}


def test_a_member_is_its_family_in_everything_but_its_makeup():
    for m in rock.MEMBERS:
        assert m.family in ROWS and m.name not in catalog._COMMODITY_CLASS
        for dest in catalog.DELIVERY_DESTINATIONS:
            assert (catalog.in_space_utility(m.name, dest)
                    == catalog.in_space_utility(m.family, dest))
            for route in (None, "used in space"):
                assert (catalog.market_id(m.name, dest, route)
                        == catalog.market_id(m.family, dest, route))
                assert (catalog.annual_market_kg(m.name, dest, route)
                        == catalog.annual_market_kg(m.family, dest, route))
            if dest in local_supply.LOCAL:
                assert (local_supply.local_cost_usd_per_kg(m.name, dest)
                        == local_supply.local_cost_usd_per_kg(m.family, dest))
        assert (catalog.in_space_processing_cost_usd_per_kg(m.name)
                == catalog.in_space_processing_cost_usd_per_kg(m.family))


def test_rock_taken_apart_gives_rows_that_have_a_price():
    for name, row in ROWS.items():
        got = rock.products(row)
        assert set(got) <= set(ROWS), name
        if got:
            whole = rock.elements(row)
            assert got == {e: rock.YIELD * x for e, x in whole.items()}, name
    rocky = {n for n, r in ROWS.items() if rock.products(r)}
    assert {"olivine (Mg)", "serpentine (Fe)", "silica", "spinel"} <= rocky
    assert not rocky & {"water", "kamacite", "troilite", "dolomite", "olivine", "carbon"}


def test_the_plant_takes_more_than_the_chemistry_does():
    """No oxide can be pulled apart for less than its heat of formation."""
    # kJ/mol of oxide, 298 K, over kg of metal and oxygen together
    least = {"MgO": 601.6 / 40.304, "SiO2": 910.7 / 60.083, "Al2O3": 1675.7 / 101.961,
             "FeO": 272.0 / 71.844, "CaO": 634.9 / 56.077}
    assert max(least.values()) / 3.6 < rock.PLANT_KWH_PER_KG
    # and it is the plant a base on the Moon is priced by
    assert local_supply.PROCESSES["metal"][:2] == (rock.PLANT_KG_PER_YR_PER_KG,
                                                   rock.PLANT_KWH_PER_KG)


def test_the_columns_say_it(tmp_path):
    import dataclasses
    cfg = dataclasses.replace(catalog.CONFIG, delivery_destination="cislunar",
                              quote_snapshot="metals-2026-10-07", output_dir=str(tmp_path))
    t = catalog.build_mineral_value_catalog(cfg).set_index("name")
    assert t.at["olivine (Fe)", "sold_as"] == "olivine" and t.at["iron", "sold_as"] == "iron"
    assert (t.at["olivine (Fe)", "price_usd_per_kg"] == t.at["olivine", "price_usd_per_kg"])
    assert json.loads(t.at["olivine (Fe)", "elements_json"])["iron"] == pytest.approx(0.5481, abs=1e-4)
    gives = t["rock_products_json"].map(json.loads)
    assert (gives.map(bool) == t["rock_plant_kwh_per_kg"].notna()).all()
    assert (gives.map(bool) == t["rock_plant_kg_per_yr_per_kg"].notna()).all()
    assert pd.isna(t.at["kamacite", "rock_plant_kwh_per_kg"])
