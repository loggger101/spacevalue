# -*- coding: utf-8 -*-
"""The freight these prices were written at, held by what it costs.

Which release of spacecost is installed is the business of whoever installs
both.  What matters here is that it gives the costs in `_FREIGHT_USD_PER_KG`:
the two of them are asked in a fresh interpreter, because the answer is given
when the catalog is imported.
"""
import os
import subprocess
import sys

import pytest
import spacecost

from spacevalue import catalog

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def said_with(change):
    """What importing the catalog says after `change` is made to spacecost."""
    done = subprocess.run(
        [sys.executable, "-c", "import spacecost, sys; sys.path.insert(0, %r)\n%s\n"
         "import spacevalue.catalog" % (ROOT, change)],
        capture_output=True, text=True, encoding="utf-8")
    return done.stderr.strip().splitlines()[-1] if done.returncode else ""


def test_every_destination_has_its_freight():
    assert set(catalog._FREIGHT_USD_PER_KG) == set(spacecost.DELIVERY_CHAINS)
    assert catalog._freight_moved() == []


def test_another_release_with_the_same_costs_is_the_same_freight():
    assert said_with("spacecost.__version__ = '9.9.9'") == ""
    assert said_with("f = spacecost.downleg_cost_usd_per_kg\n"
                     "spacecost.downleg_cost_usd_per_kg = lambda d: f(d) * (1 + 4e-16)") == ""


@pytest.mark.parametrize("change, said", [
    ("f = spacecost.delivered_cost_usd_per_kg\n"
     "spacecost.delivered_cost_usd_per_kg = lambda d: f(d) + 0.01 * (d == 'geo')", "geo"),
    ("f = spacecost.downleg_cost_usd_per_kg\n"
     "spacecost.downleg_cost_usd_per_kg = lambda d: f(d) + 0.01 * (d == 'leo')", "leo"),
    ("spacecost.LEO_LAUNCH_VEHICLE = 'Falcon 9 (reusable)'", "Falcon 9 (reusable)"),
    ("spacecost.DELIVERY_CHAINS['venus_orbit'] = spacecost.DELIVERY_CHAINS['geo']",
     "venus_orbit"),
    ("del spacecost.DELIVERY_CHAINS['mars_orbit']", "mars_orbit"),
])
def test_other_freight_is_refused(change, said):
    line = said_with(change)
    assert said in line and "data contract" in line, line


def test_no_spacecost_says_where_to_get_it():
    """It is not on PyPI, so pip cannot be told to fetch it by name."""
    done = subprocess.run(
        [sys.executable, "-c", "import sys; sys.path.insert(0, %r); "
         "sys.modules['spacecost'] = None; import spacevalue" % ROOT],
        capture_output=True, text=True, encoding="utf-8")
    assert done.returncode and "spacevalue[freight] @ git+" in done.stderr.splitlines()[-1]
