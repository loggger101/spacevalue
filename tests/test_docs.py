# -*- coding: utf-8 -*-
"""The documents' numbers are the code's numbers.

A figure typed in prose rots the moment the code under it moves, and nobody
rereads prose to find out.  So the README's table of destinations is held to
`DELIVERY_DESTINATIONS` here, row by row, both ways, and every number in
PRICING.md is derived again.  PRICING.md was spacemission's until 2026-12-25;
only its two tables were checked there, and ten statements in its prose had
gone stale beside them.
"""

import contextlib
import dataclasses
import io
import os
import re

import pytest
import spacecost

import spacevalue
from spacevalue import catalog, local_supply, rock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _readme_destinations():
    text = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    rows = re.findall(r"^\| `([a-z_]+)` \| ([\d,]+) \|", text, re.M)
    return {name: int(value.replace(",", "")) for name, value in rows}


def test_every_destination_is_in_the_readme_table_and_nothing_else():
    assert sorted(_readme_destinations()) == sorted(spacevalue.DELIVERY_DESTINATIONS)


def test_each_readme_price_is_the_derived_price():
    for name, typed in _readme_destinations().items():
        derived = spacevalue.DELIVERY_DESTINATIONS[name]["usd_per_kg"]
        assert typed == round(derived), (name, typed, derived)


def test_each_readme_delta_v_is_the_chain_total():
    text = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    for name, entry in spacevalue.DELIVERY_DESTINATIONS.items():
        dv = entry["dv_above_leo_m_s"]
        if not dv:
            continue
        row = re.search(r"^\| `%s` \|[^\n]*" % name, text, re.M).group(0)
        assert "{:,.0f} m/s".format(dv) in row, (name, row)


def test_every_column_the_readme_names_is_a_column():
    text = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    section = text.split("## What a row holds", 1)[1].split("\n## ", 1)[0]
    named = set(re.findall(r"^\| `([a-z_]+)` \|", section, re.M))
    named |= set(re.findall(r"`([a-z_]+)` and `([a-z_]+)` are stamped", section)[0])
    fixture = os.path.join(ROOT, "tests", "data", "prices-2026-10-07",
                           "mineral_value_catalog.leo.csv")
    header = open(fixture, encoding="utf-8").readline().strip().split(",")
    assert named and named <= set(header), sorted(named - set(header))


def test_the_readme_names_what_earth_surface_leaves_out():
    """Until 0.8.8 the README said every destination had the same columns;
    earth_surface has seven fewer, `value_route` among them."""
    text = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    para = text.split("Nothing is repriced at `earth_surface`", 1)[1].split("\n\n", 1)[0]
    said_absent = set(re.findall(r"`([a-z_]+)`", para.split(" are absent", 1)[0]))
    fixtures = os.path.join(ROOT, "tests", "data", "prices-2026-10-07")

    def header(dest):
        path = os.path.join(fixtures, "mineral_value_catalog.%s.csv" % dest)
        with open(path, encoding="utf-8", newline="") as fh:
            return fh.readline().strip().split(",")

    in_space = {d: header(d) for d in spacevalue.DELIVERY_DESTINATIONS
                if d != "earth_surface"}
    assert len({tuple(h) for h in in_space.values()}) == 1, "one in-space header"
    space_cols = set(next(iter(in_space.values())))
    earth_cols = set(header("earth_surface"))
    assert earth_cols < space_cols
    assert space_cols - earth_cols == said_absent


# ------------------------------------------------------------- PRICING.md
PLACES = [d for d in spacevalue.DELIVERY_DESTINATIONS if d != "earth_surface"]


@pytest.fixture(scope="module")
def pricing():
    """PRICING.md's text."""
    with open(os.path.join(ROOT, "PRICING.md"), encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(scope="module")
def on_earth(pricing):
    """Each commodity's Earth price, at the quotes PRICING.md names."""
    named = set(re.findall(r"`(metals-[\w-]+)`", pricing))
    assert len(named) == 1, "PRICING.md is from one snapshot, not %s" % sorted(named)
    quotes = {q.ticker: q for q in catalog.load_metal_snapshot(named.pop())}
    with contextlib.redirect_stdout(io.StringIO()):
        live = catalog.metal_prices_from_quotes(quotes)
    out = {row["name"]: row["ref_price_usd_per_kg"] for row in catalog.MINERAL_REFERENCE}
    out.update(zip(live["name"], live["live_price_usd_per_kg"]))
    return out


@pytest.fixture(scope="module")
def sold(pricing, tmp_path_factory):
    """`(name, place)`: the price and the route in tables built from PRICING.md's quotes."""
    out, folder = {}, str(tmp_path_factory.mktemp("prices"))
    for place in PLACES:
        config = dataclasses.replace(
            catalog.CONFIG, delivery_destination=place, output_dir=folder,
            quote_snapshot=re.search(r"`(metals-[\w-]+)`", pricing).group(1))
        with contextlib.redirect_stdout(io.StringIO()):
            built = catalog.build_mineral_value_catalog(config)
        for name, price, route in zip(built["name"], built["price_usd_per_kg"], built["value_route"]):
            out[name, place] = price, route
    return out


def _table(text, header):
    """The cells of each row of the table under `header`."""
    body = text.partition(header + "\n")[2].split("\n\n")[0].split("\n")[1:]
    assert body, "no table under " + header
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in body]


def test_the_destination_table_is_the_chains(pricing):
    """Every destination's price, hardware, mass ratio and burns, both ways."""
    rows = _table(pricing, "| destination | launch cost avoided, $/kg | of it stages thrown away "
                           "| kg in LEO per kg | the burns |")
    assert [row[0].strip("`") for row in rows] == PLACES
    for (_, price, stages, ratio, chain), place in zip(rows, PLACES):
        legs = catalog._DELIVERY_LEGS[place]
        assert price == format(round(spacevalue.DELIVERY_DESTINATIONS[place]["usd_per_kg"]), ",d")
        assert stages == format(round(spacecost.delivery_hardware_usd_per_kg(place)), ",d"), place
        assert ratio == "%.2f" % spacecost.delivery_mass_ratio(place), place
        assert re.findall(r"([\d,]+) m/s", chain) == [
            format(round(leg[1]), ",d") for leg in legs if leg[0] == "burn"], place
        assert re.findall(r"(\d+)% of the entry mass", chain) == [
            "%d" % round(100 * leg[1]) for leg in legs if leg[0] == "edl"], place


def test_the_price_table_is_what_the_build_gives(pricing, on_earth, sold):
    """Every cell, and the one route its commodity takes everywhere in space."""
    header = "| commodity | on Earth | " + " | ".join("`%s`" % p for p in PLACES) + " | route |"
    rows = _table(pricing, header)
    assert len(rows) >= 8
    for name, earth, *cells, route in rows:
        digits = len(earth.partition(".")[2])
        assert earth == format(on_earth[name], ",.%df" % digits) and float(
            earth.replace(",", "")) > 0, name
        at = [sold[name, place] for place in PLACES]
        assert cells == [format(round(price), ",d") for price, _ in at], name
        assert {route} == {how for _, how in at}, name


def test_what_rock_comes_to_is_derived(pricing, sold, tmp_path):
    """The table of the elements in rock, and the plant's cost, from the code."""
    header = "| from rock | on Earth | " + " | ".join("`%s`" % p for p in PLACES) + " |"
    rows = {row[0]: row[1:] for row in _table(pricing, header)}
    assert list(rows) == [e.name for e in rock.LIGHT]
    gross = {}
    for place in PLACES:
        config = dataclasses.replace(
            catalog.CONFIG, delivery_destination=place, output_dir=str(tmp_path),
            quote_snapshot=re.search(r"`(metals-[\w-]+)`", pricing).group(1))
        with contextlib.redirect_stdout(io.StringIO()):
            built = catalog.build_mineral_value_catalog(config).set_index("name")
        gross[place] = built["price_before_processing_usd_per_kg"]
    for e in rock.LIGHT:
        assert rows[e.name] == ["%.2f" % e.usd_per_kg] + [
            format(round(gross[p][e.name]), ",d") for p in PLACES], e.name
    text = " ".join(pricing.split())
    dollars = lambda value: "$" + format(round(value), ",d")
    for said in (
            "at a yield of %.0f%%" % (100 * rock.YIELD),
            "%.1f kg of product a year for each kilogram of plant, and %.0f kWh for each"
            % (rock.PLANT_KG_PER_YR_PER_KG, rock.PLANT_KWH_PER_KG),
            "come to %s for each" % dollars(catalog.in_space_processing_cost_usd_per_kg("oxygen")),
            "oxygen clears %s where a kilogram of plain rock clears %s"
            % (dollars(sold["oxygen", "cislunar"][0]), dollars(sold["olivine", "cislunar"][0]))):
        assert said in text, said


def test_every_figure_in_the_prose_is_derived(pricing, sold):
    """Each number PRICING.md states outside its tables, from the code."""
    text = " ".join(pricing.split())
    price = lambda name, place: sold[name, place][0]
    makes = lambda name, place, base="new": local_supply.local_cost_usd_per_kg(name, place, base)
    avoided = {p: spacevalue.DELIVERY_DESTINATIONS[p]["usd_per_kg"] for p in PLACES}
    down = {p: catalog.downleg_cost_usd_per_kg(p) for p in PLACES}
    stages = {p: spacecost.delivery_hardware_usd_per_kg(p) / avoided[p] for p in PLACES}
    orbits = [stages[p] for p in PLACES if stages[p] and not p.endswith("surface")]
    use, at = catalog.IN_SPACE_UTILITY, catalog.IN_SPACE_UTILITY_BY_DESTINATION
    share, tonnes = catalog._DEMAND_SHARE_BY_CLASS, catalog.IN_SPACE_ANNUAL_DEMAND_KG
    dollars = lambda value: "$" + format(round(value), ",d")
    sentences = [
        "from %s/kg to LEO" % dollars(avoided["leo"]),
        "%.0f%% of the lunar price and %.0f%% of the Mars one, against %.0f to %.0f%% in orbit"
        % (100 * stages["lunar_surface"], 100 * stages["mars_surface"],
           100 * min(orbits), 100 * max(orbits)),
        "Water is worth %s/kg at `geo` against %s at `cislunar`, and iron %s against %s"
        % tuple(dollars(price(n, p)) for n in ("water", "iron") for p in ("geo", "cislunar")),
        "%s/kg from LEO, %s from cislunar, %s from the Moon and %s from Mars"
        % tuple(dollars(down[p]) for p in ("leo", "cislunar", "lunar_surface", "mars_surface")),
        "water %.2f, the structural metals %.2f, silicates %.2f, carbon %.2f, organics %.2f"
        % tuple(use[n] for n in ("water", "iron", "silicates", "carbon", "organics")),
        "water to %.2f" % at["lunar_surface"]["water"],
        "iron to %.2f and silicates to %.2f" % (at["lunar_surface"]["iron"],
                                                at["lunar_surface"]["silicates"]),
        "water to %.2f, iron to %.2f, and carbon and silicates to %.2f"
        % (at["mars_surface"]["water"], at["mars_surface"]["iron"], at["mars_surface"]["carbon"]),
        "water to %.2f and the metals to %.2f" % (at["geo"]["water"], at["geo"]["iron"]),
        "Freight to Mars is %.0f times LEO's, and water there sells for %.0f times what it "
        "does in LEO" % (avoided["mars_surface"] / avoided["leo"],
                         price("water", "mars_surface") / price("water", "leo")),
        "%s on the Moon and %s on Mars for water, %s and %s for iron, and %s and %s for rock"
        % tuple(dollars(makes(n, p)) for n in ("water", "iron", "olivine")
                for p in ("lunar_surface", "mars_surface")),
        "Water sells for %.0f%% of its freight on the Moon and %.0f%% on Mars"
        % tuple(100 * price("water", p) / avoided[p] for p in ("lunar_surface", "mars_surface")),
        "makes water on Mars for %s" % dollars(makes("water", "mars_surface", "running")),
        "propellant %.2f, structural %.2f, shielding %.2f, chemical %.2f"
        % tuple(share[c] for c in ("propellant", "structural", "shielding", "chemical")),
        "%d t a year" % (tonnes["mars_surface"] / 1000),
        "the world mines %d t of platinum a year and the LEO depot's whole budget is %d t"
        % (catalog.ANNUAL_WORLD_PRODUCTION_KG["platinum"] / 1000, tonnes["leo"] / 1000)]
    missing = [said for said in sentences if said not in text]
    assert not missing, missing
    # What the prose says without a number.
    assert at["mars_surface"]["silicates"] == at["mars_surface"]["carbon"]
    assert at["mars_orbit"] == at["leo"] == at["cislunar"] == {} and at["gto"] is at["geo"]
    assert "carbon" not in at["lunar_surface"]
    assert all(not {"nickel", "cobalt", "copper"} & set(at[p])
               for p in ("lunar_surface", "mars_surface"))
    for place, lowered in at.items():
        assert all(value <= use[name] for name, value in lowered.items()), place
    metals = {n: price(n, "mars_surface") for n in ("platinum", "gold", "rhodium")}
    assert metals["platinum"] == price("platinum", "lunar_surface") == 0
    assert metals["gold"] > 0 < metals["rhodium"]
    for place in ("lunar_surface", "mars_surface"):
        assert price("olivine", place) < price("olivine", "cislunar")
        assert all(makes(n, place) is None for n in ("nickel", "cobalt", "copper"))
    assert price("water", "lunar_surface") < price("water", "cislunar")
