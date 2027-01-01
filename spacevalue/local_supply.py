"""What a base could make for itself, as a limit on what it would pay.

`in_space_utility` answers two questions with one number: how useful a kilogram
is somewhere, and how much of it that place already has.  Water is 1.00 at a
depot and 0.25 on Mars not because Mars wants it less but because Mars has some.
Here the second question has an answer of its own: nobody pays more for an
imported kilogram than it costs to make one on the spot.

    local cost = plant_kg / (output kg a year x plant life)  x  (hardware + landing) $/kg
               + kWh/kg  x  $/kWh there

A kilogram made on the spot is a finished one, so the limit goes on the price
before processing.  A commodity that is then worth more flown home is flown home.

Two ways to use it, `split`.  The tables are built with the first, because the
second leans harder on the least certain figures here:

    False   the price without this, limited.  Nothing can go up.
    True    the price rebuilt from the depot's usefulness (the base profile),
            then limited.  The local discounts in IN_SPACE_UTILITY_BY_DESTINATION
            are dropped, because the limit is what they stood for; a price can go
            up where the discount was harsher than the cost of making it.

And two bases: `new` pays for landing its plant, spread over the plant's life,
as the refinery does in `catalog`; `running` has its plant and pays for energy
and spares.

Only the two surfaces have a local supply.  Everywhere else this changes nothing.
"""
from typing import Dict, NamedTuple, Optional

import pandas as pd

from . import catalog as _c
from . import rock as _rock

BASES = ("new", "running", "off")


class Process(NamedTuple):
    """One way of making something on the spot."""
    kg_per_yr_per_kg: float     # output a year for each kilogram of plant
    kwh_per_kg: float
    basis: str


# Judgements hung on published designs, none of them flown.
PROCESSES: Dict[str, Process] = {
    # Kleinhenz & Paz 2017 (AIAA 2017-0423): 1.7 t of excavators, water and
    # atmosphere processing and liquefaction, power not included, for a 480-day
    # campaign; 14.2 t of water a mission is Sanders' figure for the same case,
    # and the paper's own is 15.7 t, which would make water a tenth cheaper.
    # All of that plant is charged to the water.  The energy is derived here:
    # heating 33 kg of 3 wt% soil by 500 K and boiling off its water is about
    # 5 kWh at no loss, and 8 allows for some.  The whole fuel plant, making
    # methane and oxygen of it too, draws about five times that.
    "water":  Process(14_200.0 / 1_700.0 / (480.0 / 365.25), 8.0, "Mars regolith water plant"),
    # Guerrero-Gonzalez & Zabel, as Azami et al. 2024 report it (arXiv
    # 2408.05823): 6,776 kg and 311.34 kW for 25 t of ferrosilicon and 23.9 t of
    # oxygen a year, by molten regolith electrolysis at the lunar south pole.  Shared by mass
    # between the two, since a base wants both; charging it all to the metal
    # would double this.
    # `rock` holds the two figures, because an asteroid's rock goes through the same.
    "metal":  Process(_rock.PLANT_KG_PER_YR_PER_KG, _rock.PLANT_KWH_PER_KG,
                      "molten regolith electrolysis"),
    # This pipeline's own rig: 0.10 kg a day for each kilogram.  A digger with
    # gravity to hold it down does far better, so rock is dear here.
    "rock":   Process(0.10 * 365.25, 0.1, "the asteroid rig, on the ground"),
    # Out of the air and the water plant's hydrogen: half the water plant's rate.
    "chemical": Process(0.5 * 14_200.0 / 1_700.0 / (480.0 / 365.25), 20.0,
                        "judgement: half the water plant's rate"),
}

_METALS = ("iron", "nickel-iron", "awaruite", "kamacite", "taenite", "tetrataenite",
           "cohenite", "schreibersite", "titanium", "chromium",
           *(e.name for e in _rock.LIGHT))
_ROCK = ("olivine", "pyroxene", "orthopyroxene", "enstatite", "plagioclase", "spinel",
         "phyllosilicates", "oxides", "silicates", "hibonite", "perovskite", "ilmenite",
         "carbonates", "merrillite", "chlorapatite", "oldhamite")

# What each surface can make, by the process that makes it.  A name missing here
# has no known local source: nickel, cobalt and copper on both, and on the Moon
# everything with carbon or nitrogen in it, which it hardly has.
LOCAL: Dict[str, Dict[str, str]] = {
    "lunar_surface": {"water": "water", **{n: "metal" for n in _METALS},
                      **{n: "rock" for n in _ROCK}, "magnetite": "rock", "chromite": "rock"},
    "mars_surface":  {"water": "water", **{n: "metal" for n in _METALS},
                      **{n: "rock" for n in _ROCK}, "magnetite": "rock", "chromite": "rock",
                      **{n: "rock" for n in ("troilite", "pyrrhotite", "pentlandite",
                                             "niningerite", "daubreelite", "sulfur")},
                      "carbon dioxide": "chemical", "carbon": "chemical",
                      "organics": "chemical", "ammonia": "chemical"},
}

# A surface plant has to run through the night, so its power is a reactor's: 4,928
# kg for 40 kW, shield, radiator, converters and a 20% margin included, is NASA's
# design for a Moon base (Mason, Poston & Qualls 2008, NASA/TM-2008-215166, Table
# II).  Landed at the freight price.
POWER_KG_PER_W = 4_928.0 / 40_000.0
# What it costs a watt, as spacemission's `reactor_usd_per_w`: the 2007 study of
# that reactor is quoted at $423M for each unit after the first, about $680M now.
# The report itself was not read.  An array's $800 would be for sunlight only.
POWER_USD_PER_W = 17_000.0
# A year's spares, as a share of the plant: a judgement, and all a running base
# pays for besides energy.
SPARES_PER_YR = 0.02


def _landed_usd_per_kg(destination: str) -> float:
    """What a kilogram costs to put there, the figure the prices are built on."""
    return float(_c.value_for_destination(destination)["usd_per_kg"])


def local_cost_usd_per_kg(name: str, destination: str, base: str = "new") -> Optional[float]:
    """What a kilogram of `name` costs a base there to make, None if it cannot."""
    if base not in BASES[:2]:
        raise ValueError("base is 'new' or 'running', not %r" % (base,))
    process = LOCAL.get(str(destination), {}).get(_rock.sold_as(name))
    if process is None:
        return None
    p, landed, life = PROCESSES[process], _landed_usd_per_kg(destination), _c._INSPACE_PLANT_LIFE_YR
    share = 1.0 / life if base == "new" else SPARES_PER_YR
    plant = (_c._INSPACE_PLANT_USD_PER_KG + landed) * share / p.kg_per_yr_per_kg
    watt = POWER_USD_PER_W + POWER_KG_PER_W * landed
    return plant + p.kwh_per_kg * watt * share / 8.766


def limit_prices(table: pd.DataFrame, destination: str, base: str = "new",
                 split: bool = False) -> pd.DataFrame:
    """A copy of one destination's price table with local supply as a limit.

    Adds `local_supply_usd_per_kg`; blank where the place cannot make it.  A table
    still being built has no market columns yet; one that has them gets them
    routed again.
    """
    table = table.copy()
    markets = "annual_market_kg" in table.columns
    # A column of whole numbers would refuse the prices written below
    for col in ("price_usd_per_kg", "price_before_processing_usd_per_kg", "annual_market_kg"):
        if col in table.columns:
            table[col] = pd.to_numeric(table[col], errors="coerce").astype(float)
    local = [local_cost_usd_per_kg(n, destination, base) for n in table["name"]]
    table["local_supply_usd_per_kg"] = pd.Series(local, index=table.index, dtype=float)
    if destination not in LOCAL:
        return table
    landed, downleg = _landed_usd_per_kg(destination), _c.downleg_cost_usd_per_kg(destination)
    for i, name, cost in zip(table.index, table["name"], local):
        useful = _c.IN_SPACE_UTILITY.get(_rock.sold_as(name), _c.IN_SPACE_UTILITY_DEFAULT)
        if cost is None or useful <= 0.0:
            continue
        home = table.at[i, "terrestrial_price_usd_per_kg"]
        home = 0.0 if pd.isna(home) else float(home)
        if split:
            gross = home + useful * landed
        elif table.at[i, "value_route"] == "used in space":
            gross = float(table.at[i, "price_before_processing_usd_per_kg"])
        else:
            continue
        if not split and gross <= cost:
            continue                                # not limited: written as it was
        gross = min(gross, cost)
        used = gross - float(table.at[i, "in_space_processing_usd_per_kg"])
        route = "used in space" if used >= home - downleg else "shipped to Earth"
        table.at[i, "price_usd_per_kg"] = max(0.0, used if route == "used in space" else home - downleg)
        table.at[i, "price_before_processing_usd_per_kg"] = (
            gross if route == "used in space" else max(0.0, home - downleg))
        table.at[i, "value_route"] = route
        if "value_basis" in table.columns:
            table.at[i, "value_basis"] = (
                "what a %s base would pay to make it" % base if route == "used in space" and gross == cost
                else "terrestrial + %.2f x launch cost avoided" % useful if route == "used in space"
                else "terrestrial price less downleg")
        if markets:
            table.at[i, "annual_market_kg"] = _c.annual_market_kg(name, destination, route)
            table.at[i, "market_id"] = _c.market_id(name, destination, route)
    return table
