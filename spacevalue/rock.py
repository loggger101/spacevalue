# -*- coding: utf-8 -*-
"""What rock is made of, to the last element, and what taking it apart gives.

An asteroid is mostly rock, and the table named rock only by its families:
olivine, pyroxene, clay.  AsteroidCatalog's `comp_makeup` (its 0.22.0) names
every mineral in a class, down to the pure ends of each solid solution, and its
fractions add to the whole body.  This module gives each of those names a row,
and every row its elements.

A PURE END IS NOT A NEW COMMODITY.  "olivine (Mg)" and "olivine (Fe)" are one
crystal in any proportion, nothing separates them, and a buyer buys olivine.  So
a member takes its family's price, usefulness, market and processing by asking
for the family's (`sold_as`), never by a second typed copy.  What it has of its
own is its formula, and so its elements.

TAKING ROCK APART.  Rock is about 43% oxygen, and most of the rest is silicon,
magnesium, iron and aluminium.  Melt it, pass a current through it, and the
oxygen comes off while the metal is left: molten regolith electrolysis, shown in
the laboratory and never flown.  `products` says what a kilogram of a mineral
then gives, and `PLANT_KG_PER_YR_PER_KG` and `PLANT_KWH_PER_KG` what it takes.

  the plant    Guerrero-Gonzalez & Zabel, as Azami et al. 2024 report it (arXiv
               2408.05823): 6,776 kg and 311.34 kW for 25 t of ferrosilicon and
               23.9 t of oxygen a year, at the lunar south pole.  Shared by mass
               over both products, as `local_supply` has it, which is what a base
               on the Moon or Mars is priced by: one plant, one set of figures.
               Others are lighter: MIT's study of the same process has the whole
               system make up to about 7 kg of oxygen a year for each kilogram of
               it, metal not counted (Schreiner 2015, dspace.mit.edu/handle/
               1721.1/98589).  The energy is far over the 24.3 +/- 5.8 kWh for a
               kilogram of oxygen that a study of ilmenite reduction finds
               (PNAS 2025, doi.org/10.1073/pnas.2306146122).
  the yield    0.96 of each element: the oxygen the FFC-Cambridge route took out
               of a lunar simulant (Lomax et al. 2020, eprints.gla.ac.uk/196778).
               That run left mixed alloys.  Selling magnesium, aluminium and iron
               apart from each other is an assumption with no plant behind it.
"""
import re
from typing import Dict, NamedTuple, Tuple

# CIAAW abridged standard atomic weights.
ATOMIC_MASS: Dict[str, float] = {
    "H": 1.008, "C": 12.011, "N": 14.007, "O": 15.999, "Na": 22.990, "Mg": 24.305,
    "Al": 26.982, "Si": 28.085, "P": 30.974, "S": 32.06, "Cl": 35.45, "K": 39.098,
    "Ca": 40.078, "Ti": 47.867, "Cr": 51.996, "Mn": 54.938, "Fe": 55.845,
    "Co": 58.933, "Ni": 58.693, "Ru": 101.07, "Pt": 195.08, "As": 74.922,
}
ELEMENT_NAME: Dict[str, str] = {
    "H": "hydrogen", "C": "carbon", "N": "nitrogen", "O": "oxygen", "Na": "sodium",
    "Mg": "magnesium", "Al": "aluminium", "Si": "silicon", "P": "phosphorus",
    "S": "sulfur", "Cl": "chlorine", "K": "potassium", "Ca": "calcium",
    "Ti": "titanium", "Cr": "chromium", "Mn": "manganese", "Fe": "iron",
    "Co": "cobalt", "Ni": "nickel", "Ru": "ruthenium", "Pt": "platinum", "As": "arsenic",
}


class Member(NamedTuple):
    """One pure end of a family: its name, formula, density and the family it is sold as."""
    name: str
    formula: str
    density_gcm3: float
    family: str


# AsteroidCatalog's `makeup.MINERALS`, the ones with no row of their own.  Clay is
# dry: the catalog lists its water as water.
MEMBERS: Tuple[Member, ...] = (
    Member("olivine (Mg)",       "Mg2SiO4",    3.27, "olivine"),
    Member("olivine (Fe)",       "Fe2SiO4",    4.39, "olivine"),
    Member("orthopyroxene (Mg)", "MgSiO3",     3.20, "orthopyroxene"),
    Member("orthopyroxene (Fe)", "FeSiO3",     3.96, "orthopyroxene"),
    Member("pyroxene (Ca-Mg)",   "CaMgSi2O6",  3.28, "pyroxene"),
    Member("pyroxene (Ca-Fe)",   "CaFeSi2O6",  3.56, "pyroxene"),
    Member("plagioclase (Ca)",   "CaAl2Si2O8", 2.76, "plagioclase"),
    Member("plagioclase (Na)",   "NaAlSi3O8",  2.62, "plagioclase"),
    Member("plagioclase (K)",    "KAlSi3O8",   2.56, "plagioclase"),
    Member("silica",                  "SiO2",   2.30, "silicates"),
    Member("amorphous silicate (Mg)", "MgSiO3", 2.80, "silicates"),
    Member("amorphous silicate (Fe)", "FeSiO3", 3.40, "silicates"),
    Member("serpentine (Mg)", "Mg3Si2O7",   2.55, "phyllosilicates"),
    Member("serpentine (Fe)", "Fe4SiO7",    3.40, "phyllosilicates"),
    Member("serpentine (Al)", "Mg2Al2SiO7", 2.80, "phyllosilicates"),
    Member("saponite (Mg)",   "Na0.33Mg3Al0.33Si3.67O11", 2.30, "phyllosilicates"),
    Member("saponite (Fe)",   "Na0.33Fe3Al0.33Si3.67O11", 2.80, "phyllosilicates"),
    Member("calcite",   "CaCO3",   2.71, "carbonates"),
    Member("dolomite",  "CaMgC2O6", 2.86, "carbonates"),
    Member("magnesite", "MgCO3",   3.00, "carbonates"),
    Member("siderite",  "FeCO3",   3.96, "carbonates"),
)
FAMILY: Dict[str, str] = {m.name: m.family for m in MEMBERS}


def sold_as(name: str) -> str:
    """The commodity `name` is bought as: a pure end's family, anything else itself."""
    return FAMILY.get(str(name), str(name))


class Light(NamedTuple):
    """An element rock is made of: what the tables in `catalog` need of it."""
    name: str
    symbol: str
    density_gcm3: float
    usd_per_kg: float
    date: str
    source: str
    utility: float
    market: str
    world_kg_per_yr: float
    use: str


_SCENARIO = "scenario: a rounded price with no quote behind it"
# On Earth.  Worth little against a launch: at any depot the freight a kilogram
# avoids is over a hundred times these, so the ones with no quote move nothing.
# The world figures are rounded orders of magnitude, no edition recorded, and no
# cargo meets them: rock is taken apart only for a market in space.
#
# `utility` is how good a substitute a kilogram is for one launched there, as
# IN_SPACE_UTILITY has it, and as much a judgement.  Oxygen is four fifths of what
# a chemical stage burns, but it is kept cold and is no use without the other
# fifth, which still comes from Earth: ammonia's 0.60, not water's 1.00.  The
# metals take structure's 0.70.  Silicon is troilite's 0.30: cells and alloying,
# by the kilogram.  Calcium, sodium and potassium are chemicals, sulfur's 0.10.
LIGHT: Tuple[Light, ...] = (
    Light("oxygen",    "O",  1.14, 0.15, "2026-12-27",
          "scenario inside the $0.07-0.25/kg published for industrial oxygen", 0.60,
          "propellant", 4.0e11, "The larger part of a chemical stage's propellant, and air"),
    Light("magnesium", "Mg", 1.74, 2.30, "2026-11-30",
          "SMM China FOB magnesium, November 2026, $2,240-2,370/t", 0.70,
          "structural", 1.0e9, "Light structural alloy"),
    Light("aluminium", "Al", 2.70, 3.67, "2026-05-31",
          "World Bank Pink Sheet, aluminium, May 2026", 0.70,
          "structural", 7.4e10, "Tanks, structure and wiring"),
    Light("silicon",   "Si", 2.33, 2.50, "2026-12-27", _SCENARIO, 0.30,
          "structural", 4.0e9, "Solar cells, ferrosilicon and glass"),
    Light("manganese", "Mn", 7.21, 2.68, "2026-12-27",
          "meltvalue.com, manganese, December 2026", 0.70,
          "structural", 2.0e10, "An alloying metal"),
    Light("calcium",   "Ca", 1.55, 4.00, "2026-12-27", _SCENARIO, 0.10,
          "chemical", 3.0e7, "A reductant, and a conductor in vacuum"),
    Light("sodium",    "Na", 0.97, 3.00, "2026-12-27", _SCENARIO, 0.10,
          "chemical", 1.0e8, "Coolant and battery metal"),
    Light("potassium", "K",  0.86, 10.0, "2026-12-27", _SCENARIO, 0.10,
          "chemical", 2.0e5, "Fertiliser and coolant"),
)
# How far each place marks a light element down, as IN_SPACE_UTILITY_BY_DESTINATION
# does and by its arguments.  GEO and GTO: no factory, no crew, and none of the
# satellites there burns oxygen.  The Moon: 43% of its soil is oxygen, and getting it
# out is the most studied thing to do there; its metals compete as its iron does.
# Mars: MOXIE has made oxygen from the air, which is worth what carbon dioxide is.
UTILITY_AT: Dict[str, Dict[str, float]] = {
    "geo": {"oxygen": 0.10, "magnesium": 0.15, "aluminium": 0.15, "manganese": 0.15,
            "silicon": 0.05, "calcium": 0.05, "sodium": 0.05, "potassium": 0.05},
    "lunar_surface": {"oxygen": 0.10, "magnesium": 0.45, "aluminium": 0.45,
                      "manganese": 0.45, "silicon": 0.10, "calcium": 0.05,
                      "sodium": 0.10, "potassium": 0.10},
    "mars_surface": {"oxygen": 0.02, "magnesium": 0.40, "aluminium": 0.40,
                     "manganese": 0.40, "silicon": 0.10, "calcium": 0.05,
                     "sodium": 0.05, "potassium": 0.05},
}

# The plant above: kilograms of product a year for each kilogram of it, and
# kilowatt-hours for each kilogram of product, oxygen and metal alike.
PLANT_KG_PER_YR_PER_KG = (25_000.0 + 23_900.0) / 6_776.0
PLANT_KWH_PER_KG = 311.34 * 8_766.0 / 48_900.0
YIELD = 0.96

# What is sold of a mineral taken apart.  Carbon, sulfur and the rest of a
# carbonate or a sulfide are not here: neither is melted for its metal.
_PRODUCTS = frozenset({e.name for e in LIGHT} | {"iron", "titanium", "chromium"})
_ROCK_FAMILIES = frozenset({"olivine", "orthopyroxene", "pyroxene", "enstatite",
                            "plagioclase", "silicates", "phyllosilicates", "spinel",
                            "hibonite"})
# Rows whose own formula is a family's or a phase's name; the clay-dry and the
# measured ones are AsteroidCatalog's.
_FORMULA: Dict[str, str] = {
    "cohenite": "Fe2.91Ni0.09C", "schreibersite": "Fe2NiP", "pentlandite": "Fe4.5Ni4.5S8",
    "niningerite": "Mg0.65Fe0.27Mn0.08S", "organics": "C100H155O20N3S3",
    "merrillite": "Ca9NaMgP7O28", "chlorapatite": "Ca5P3O12Cl", "tetrataenite": "",
    "nickel-iron": "",
}
_ATOM = re.compile(r"([A-Z][a-z]?)(\d+(?:\.\d+)?)?")


def by_formula(formula: str) -> Dict[str, float]:
    """{element: mass fraction} of a plain formula; empty where it is not one."""
    atoms: Dict[str, float] = {}
    at = 0
    for m in _ATOM.finditer(formula):
        if m.start() != at or m.group(1) not in ATOMIC_MASS:
            return {}
        atoms[m.group(1)] = atoms.get(m.group(1), 0.0) + float(m.group(2) or 1.0)
        at = m.end()
    if not atoms or at != len(formula):
        return {}
    total = sum(n * ATOMIC_MASS[a] for a, n in atoms.items())
    return {ELEMENT_NAME[a]: n * ATOMIC_MASS[a] / total for a, n in atoms.items()}


def elements(row: dict) -> Dict[str, float]:
    """{element: mass fraction} of one reference row, empty for a family.

    By its formula, or for an alloy, which has none, by the yields it is priced
    by.  "olivine" itself has no one composition; its two ends do.
    """
    name = str(row["name"])
    found = by_formula(_FORMULA.get(name, str(row["formula"])))
    if found:
        return found
    if row["kind"] == "element":            # an atom ATOMIC_MASS does not carry
        return {name: 1.0}
    yields = row.get("yields") or {}
    return dict(yields) if sum(yields.values()) > 0.95 else {}


def products(row: dict) -> Dict[str, float]:
    """{element: kg} sold from a kilogram of one rock mineral taken apart.

    Empty for anything that is not rock, and for a family.
    """
    if sold_as(row["name"]) not in _ROCK_FAMILIES:
        return {}
    return {e: YIELD * x for e, x in elements(row).items() if e in _PRODUCTS}
