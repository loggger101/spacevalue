# -*- coding: utf-8 -*-
"""The README's numbers are the code's numbers.

A figure typed in prose rots the moment the code under it moves, and nobody
rereads prose to find out.  So the one table of numbers the README carries is
held to `DELIVERY_DESTINATIONS` here, row by row, both ways.
"""

import os
import re

import spacevalue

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
