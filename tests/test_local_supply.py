"""The local-supply limit: it only lowers unless asked to rebuild, and only on a surface."""
import pandas as pd
import pytest

from spacevalue import catalog, local_supply as ls


def table(destination):
    """The columns the limit reads, for every commodity, from the package's own rules."""
    rows = []
    for ref in catalog.MINERAL_REFERENCE:
        name, home = ref["name"], ref.get("ref_price_usd_per_kg")
        price, route = catalog.in_space_price_usd_per_kg(name, destination, home)
        cost = catalog.in_space_processing_cost_usd_per_kg(name)
        rows.append(dict(name=name, terrestrial_price_usd_per_kg=home, price_usd_per_kg=price,
                         price_before_processing_usd_per_kg=price + cost if route == "used in space" else price,
                         in_space_processing_usd_per_kg=cost, value_route=route,
                         annual_market_kg=catalog.annual_market_kg(name, destination, route),
                         market_id=catalog.market_id(name, destination, route)))
    return pd.DataFrame(rows)


@pytest.mark.parametrize("destination", sorted(d for d in catalog.DELIVERY_DESTINATIONS if d != "earth_surface"))
@pytest.mark.parametrize("base", ["new", "running"])
def test_a_limit_never_raises_a_price(destination, base):
    before = table(destination)
    after = ls.limit_prices(before, destination, base)
    assert (after.price_usd_per_kg <= before.price_usd_per_kg + 1e-9).all()
    changed = (after.price_usd_per_kg < before.price_usd_per_kg - 1e-9).any()
    assert changed == (destination in ls.LOCAL)


@pytest.mark.parametrize("destination", sorted(ls.LOCAL))
@pytest.mark.parametrize("split", [False, True])
def test_nothing_sold_there_beats_making_it(destination, split):
    after = ls.limit_prices(table(destination), destination, split=split).set_index("name")
    used = after[(after.value_route == "used in space") & after.local_supply_usd_per_kg.notna()]
    assert len(used) and (used.price_before_processing_usd_per_kg <= used.local_supply_usd_per_kg + 1e-9).all()


def test_a_running_base_makes_things_for_less():
    for destination, made in ls.LOCAL.items():
        for name in made:
            new, running = (ls.local_cost_usd_per_kg(name, destination, b) for b in ("new", "running"))
            assert 0.0 < running < new


def test_every_name_is_a_commodity_with_a_process():
    known = {r["name"] for r in catalog.MINERAL_REFERENCE}
    for made in ls.LOCAL.values():
        assert set(made) <= known and set(made.values()) <= set(ls.PROCESSES)
    assert ls.local_cost_usd_per_kg("nickel", "mars_surface") is None
    with pytest.raises(ValueError):
        ls.local_cost_usd_per_kg("water", "mars_surface", "old")
