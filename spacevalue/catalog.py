# -*- coding: utf-8 -*-
"""What a kilogram of asteroid material is worth, and where it is sold.

This was Stage 2 of economicspace, the asteroid-mining profitability pipeline
(https://github.com/loggger101/economicspace), and its history comes with it:
the module was `modules/mineral_value.py` there until data contract 1.16.0.

It builds one table per delivery destination: every mineral and element that
an asteroid composition can name, with its density, its elemental yields, and
its price AT THAT DESTINATION.  A commodity sold on Earth is worth its
terrestrial price.  One sold at a depot in space is worth the better of two
fates: used there, where it is worth the launch it saves, or flown down to the
terrestrial market, less the cost of the trip.  The delivery chains and the
launch price come from spacecost.

Prices come from three places:
    - a recorded quote snapshot (`quote_snapshot`), the reproducible default
      for anything published: COMEX gold, silver, platinum, palladium and
      copper closes, recorded once and committed under spacevalue/quotes/
    - yfinance live (`use_yfinance`), today's closes, which no later run can
      reproduce; optional extra `spacevalue[live]`
    - the reference table below, which prices everything the quotes do not:
      USGS Mineral Commodity Summaries and LME figures for the base metals and
      the trace PGMs, each stamped with `ref_price_date`, and the mineralogy
      (Klein & Hurlbut, Mindat, Webmineral) that gives densities and yields

Pipeline flow:
    Quotes (recorded or live)  ->  Merge with reference table  ->
    Reprice for the destination  ->  Validate  ->  Export

Adding a new mineral or element: add a row to MINERAL_REFERENCE below and
give it a _COMMODITY_CLASS entry (asserted at import).
"""

import json
import math
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

import spacecost
from spacecost import quotes as _quotes
from spacecost import say

from . import rock as _rock


def _default_output_dir() -> str:
    """Where a build writes, unless the caller says otherwise.

    `SPACEVALUE_OUTPUT_DIR` wins when set, otherwise `./spacevalue_data` under
    the working directory.
    """
    return (os.environ.get("SPACEVALUE_OUTPUT_DIR")
            or os.path.join(os.getcwd(), "spacevalue_data"))


# Where this package keeps its recorded metal quotes.
QUOTES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "quotes")


@dataclass
class MineralValueConfig:
    """Configuration for one destination's mineral-value table."""

    # ─── SOURCE TOGGLES ──────────────────────────────────────────────────────
    # `use_yfinance` fetches today's COMEX closes.  Off by default: a library
    # that reaches for the network when asked for a price is not reproducible,
    # and a table built live cannot be built again tomorrow.
    use_yfinance:        bool = False
    use_metals_api:      bool = True   # optional metals.dev free tier (DEMO key)
    use_reference_table: bool = True   # curated USGS / LME / mineralogy fallback

    # A recorded set of metal quotes to price from, by name: one of the files
    # in spacevalue/quotes/ without its ".csv", e.g. "metals-2026-10-07".  It
    # gives the table the live closes would give, offline and the same on
    # every run, and the table's `catalog_date` is the day the quotes were
    # recorded.  "" prices the metals at their reference rows.  Setting this
    # and `use_yfinance` together is refused, and metals.dev is not consulted
    # when it is set, because its quotes are not recorded.
    quote_snapshot:      str  = ""

    # ─── METALS.DEV (optional, off unless you supply a key) ──────────────────
    # Set to your real API key to enable.  Leaving it as "DEMO" causes the
    # fetcher to silently skip; the demo endpoint is heavily rate-limited.
    metals_api_key: str = "DEMO"
    metals_api_url: str = "https://api.metals.dev/v1/latest"   # its endpoint

    # ─── DELIVERY DESTINATION  (drives EVERY price; read this) ──────────────
    # Where the mined material is actually SOLD.  This is the single most
    # consequential field in the pipeline: it selects the market, and the
    # market decides both what a kilogram is worth and which asteroids win.
    #
    #   "earth_surface"; material re-enters and is sold on Earth at
    #                     terrestrial commodity prices.  Water is worth
    #                     ~nothing; platinum is worth $57,000/kg.  Favours
    #                     metal-rich M / X types.
    #   "leo"           - delivered to and sold in low Earth orbit.  Every
    #                     commodity with in-space utility is worth the launch
    #                     cost it avoids ($2,555/kg); precious metals are
    #                     worth nothing, because no orbital market for them
    #                     exists.  Favours water- and metal-rich bulk.
    #   "gto"           - sold at a refuelling depot in geostationary transfer
    #                     orbit ($5,168/kg), topping up GEO-bound satellites
    #                     before their apogee burn.  The first leg of the GEO
    #                     chain, so it is the cheaper of the two to supply
    #                     from Earth; it serves GEO's customers one burn
    #                     earlier, so it takes GEO's utility profile.
    #   "geo"           - sold at a geostationary servicing depot
    #                     ($8,462/kg).  The only destination in this model
    #                     with a paying customer TODAY: ~610 active
    #                     satellites, and MEV-1 / MEV-2 have already docked
    #                     with commercial GEO spacecraft.  A narrow market
    #                     though; see IN_SPACE_UTILITY_BY_DESTINATION, where
    #                     it is the only destination that discounts the
    #                     METALS rather than the volatiles.
    #   "cislunar"      - sold at a lunar-vicinity (NRHO) depot, worth the
    #                     larger launch cost avoided ($7,236/kg, derived).
    #                     Also the CHEAPEST of the orbital options to reach
    #                     from an asteroid; see Module 4's return-Δv model.
    #   "lunar_surface", sold at a Moon base.  $48,227/kg: nearest
    #                     destination, but airless, so all 6,100 m/s from LEO
    #                     is propulsive, and the tug and lander that do it
    #                     are thrown away (72% of the price is that hardware).
    #   "mars_orbit"    - sold at a 1-sol Mars-orbit depot ($9,154/kg).  The
    #                     Mars destination that nothing lands on, so it pays
    #                     no entry-survival fraction and, crucially, competes
    #                     with EARTH freight rather than with the Martian
    #                     crust; see IN_SPACE_UTILITY_BY_DESTINATION.
    #   "mars_surface"  - sold at a Mars base.  $140,732/kg: the atmosphere
    #                     brakes most of the arrival, but the tug and the whole
    #                     entry system, descent stage included, are expended
    #                     (85% of the price; spacecost 0.23.0, rc-981, rc-982).
    #
    # The two surface figures are MARGINAL-TRANSPORT LOWER BOUNDS.  They
    # price the propellant and stages needed to move a kilogram, on the
    # cheapest LEO price a buyer can book today (Falcon Heavy expendable,
    # spacecost v0.4.0), with no first-of-kind development, no programme
    # overhead and no launch-cadence limit.  Real delivered cost today is far
    # higher; CLPS lunar landers run on the order of $1M/kg for ~100 kg
    # payloads.  Treat these as "what it could cost at industrial scale", not
    # "what it costs now".
    #
    # v1.3.0: this used to reprice water only.  It now reprices everything,
    # which is the consistent form of the same correction; see
    # DELIVERY_DESTINATIONS and IN_SPACE_UTILITY below for the numbers, the
    # derivation, and which parts are judgement rather than measurement.
    #
    # economicspace's Stage 4 carries a delivery_destination of its own,
    # and it must MATCH the one a table was priced for; it selects the mission
    # architecture that actually delivers the cargo there.  Every row carries
    # the destination it was priced for, so a reader can check.
    delivery_destination: str = "earth_surface"

    # What a base on the Moon or Mars could make for itself limits what it pays:
    # nobody buys an imported kilogram for more than it costs to make one on the
    # spot.  "new" is a base that has to buy and land the plant first, spread over
    # the plant's life; "running" is one that has its plant and pays for energy and
    # spares, so everything it can make sells for less; "off" sets no limit, as
    # before 1.26.0.  Orbits have nothing to dig, so this moves no price there.
    # The plants, and what each place can make, are `spacevalue.local_supply`.
    local_supply: str = "new"

    # ─── NETWORK ─────────────────────────────────────────────────────────────
    request_timeout: int = 60   # seconds per HTTP request

    # ─── OUTPUT ──────────────────────────────────────────────────────────────
    # "" means $SPACEVALUE_OUTPUT_DIR, else ./spacevalue_data, at build time.
    output_dir:       str = ""
    catalog_filename: str = "mineral_value_catalog.csv"   # the table written

    # ─── PRICE UNITS ─────────────────────────────────────────────────────────
    # Every price in this pipeline, live OR reference, is normalised to
    # USD per kilogram before it lands in the output frame.  This constant
    # is the single source of truth for that unit; every column carries the
    # `_usd_per_kg` suffix so the unit is unmistakable downstream.
    PRICE_UNIT: str = "USD/kg"

    # ─── DATA CONTRACT VERSION ───────────────────────────────────────────────
    # Stamped into every output CSV, and the only way to tell which code
    # produced a given table.  BUMP IT when a change moves any number a build
    # produces.  The rule is ONE-DIRECTIONAL: changing a number means bumping,
    # and a bump does NOT mean a number changed, so nothing may read a version
    # as evidence that a result moved.  It is not `spacevalue.__version__`,
    # the package release, which moves for changes that alter no output byte.
    # What each contract changed is CHANGELOG.md, not this comment: the
    # dashboard economicspace builds scrapes a field's comment block as its
    # help, and a changelog here was once 267 lines of it.
    pipeline_version: str = "1.26.0"

    # ─── DISPLAY ─────────────────────────────────────────────────────────────
    preview_rows:      int = 20   # rows per table in the CLI preview

    def resolved_output_dir(self) -> str:
        """`output_dir`, or the environment/CWD default when it is blank."""
        return self.output_dir or _default_output_dir()


CONFIG = MineralValueConfig()


# ─────────────────────────────────────────────────────────────────────────────
# UNIT-CONVERSION HELPERS
# ─────────────────────────────────────────────────────────────────────────────
# yfinance quotes precious metals in USD per troy ounce and copper in
# USD per pound.  USGS quotes base metals in USD per tonne.  We funnel
# everything through these helpers so the output column is always
# `price_usd_per_kg` regardless of the source.

TROY_OZ_PER_KG = 32.150_746_568   # 1 kg = 32.1507... troy oz
LB_PER_KG      = 2.204_622_621    # 1 kg = 2.20462... pounds
KG_PER_TONNE   = 1_000.0


def _per_troy_oz_to_per_kg(usd_per_oz: float) -> float:
    """Precious-metal quote to $/kg. This is the yfinance path (GC=F, SI=F, PL=F, PA=F)."""
    return float(usd_per_oz) * TROY_OZ_PER_KG


def _per_lb_to_per_kg(usd_per_lb: float) -> float:
    """Copper's quote to $/kg. yfinance prices HG=F per pound, alone among these."""
    return float(usd_per_lb) * LB_PER_KG


def _per_tonne_to_per_kg(usd_per_tonne: float) -> float:
    """USGS and LME base-metal quotes to $/kg. Metric tonne, so exactly /1,000."""
    return float(usd_per_tonne) / KG_PER_TONNE


# ─────────────────────────────────────────────────────────────────────────────
# MINERAL REFERENCE TABLE
# ─────────────────────────────────────────────────────────────────────────────
# One row per entity that Module 1's TAXONOMY_COMPOSITION can name OR that the
# user might want to value separately.  Splits cleanly into two kinds:
#
#   • ELEMENTS  - actually tradable commodities, priced by markets.
#                 Live-price columns get filled by the fetchers.
#   • MINERALS  - rock-forming compounds, priced via their valuable elemental
#                 yield (e.g. magnetite = Fe ore; nickel-iron ≈ 90 % Fe + 10 %
#                 Ni by mass).  The `yields` dict maps the mineral onto the
#                 element rows so Module 3 can compute mass × composition ×
#                 yield × price without any extra wiring.
#
# Density values (`density_gcm3`) are bulk physical constants drawn from
# standard mineralogy references (Klein & Hurlbut "Manual of Mineralogy",
# Mindat.org, Webmineral.com).  They do NOT vary by source and never need
# to be re-fetched.
#
# Reference prices (`ref_price_usd_per_kg`) are listed for sources that the
# live fetcher cannot reach (LME metals, non-Pt/Pd PGMs, water-in-space) plus
# every element as a fallback for offline / API-down runs.  `ref_price_date`
# records when each figure was last reviewed so the user can decide whether
# to update it.

# Reference snapshot date for the static price column.  Update this whenever
# you refresh ref_price_usd_per_kg values (the numbers below, when a fresh
# audit re-reviews the static prices, bump this stamp).
_REF_PRICE_DATE = "2026-05-29"

# Data contract 1.20.0: the metals General_Research flagged as stale (rc-302 to
# rc-308, rc-313, rc-324, rc-325) were re-reviewed together on this date, each
# against the latest figure of a public series.  Rows not re-reviewed (cobalt,
# osmium, the bulk rows) keep the date above.  LBMA's daily prices are no
# longer public, so the PGMs moved to Johnson Matthey's base prices and gold
# and silver to Umicore's indications, both stated per row.
_REF_PRICE_AUDIT_DATE = "2026-11-10"


# ─────────────────────────────────────────────────────────────────────────────
# WATER VALUE BY DELIVERY DESTINATION  (v1.2.0)
# ─────────────────────────────────────────────────────────────────────────────
# Water is the pipeline's single most consequential price.  It is ~100% of the
# bulk value of every C / B / D-type asteroid, so whichever number goes here
# determines the entire top of the profitability ranking.
#
# Water has no intrinsic scarcity value; it is worth what it costs to put it
# where the customer is.  So the price is a function of DESTINATION, not of
# the asteroid:
#
#   earth_surface; you flew it down a gravity well to a planet that is 71%
#                   ocean.  It is worth bulk industrial water, and even that
#                   overstates it once you account for the fact that nobody
#                   needs it.  This is what a sample-return architecture
#                   actually delivers.
#   leo           - worth the launch cost it avoids, which is Module 3's LEO
#                   anchor read straight off spacecost, so the two modules
#                   stay consistent by construction.
#   cislunar      - worth the cost of lifting it to lunar vicinity.  Roughly
#                   3× the LEO figure, tracking the Δv difference between LEO
#                   and a TLI/NRHO depot.
#
# BEFORE v1.2.0 this table did not exist and water was hardcoded at the LEO
# figure while Module 4's mission model returned the material to Earth's
# surface; pricing the cargo as if it had been left in orbit.  That single
# inconsistency was worth a factor of ~4 million on C-type asteroids and
# inverted the entire ranking.

# ─────────────────────────────────────────────────────────────────────────────
# DELIVERY DESTINATIONS  -  what a kilogram is worth, and where  (v1.3.0)
# ─────────────────────────────────────────────────────────────────────────────
#
# Material sold in space is worth the launch cost it AVOIDS.  That number is
# not asserted here; it is derived from the rocket equation, from the Δv
# ladder in Module 3's DELTA_V_REFERENCE, and from a real launch price.  Every
# constant and every leg of that derivation lives in `spacecost.delivery`.
#
# THE NAMES BELOW STAY BOUND ON PURPOSE, they are not leftovers.
# economicspace's worked calculation reaches `_DELIVERY_LEGS`,
# `_LEO_USD_PER_KG` and `delivered_cost_usd_per_kg` through its Stage 2
# adapter, and carries all three on its `BORROWED` register.  Deleting an
# alias here is a breaking change for it rather than a tidy-up;
# tests/test_consumer_contract.py names them.
#
# WHAT MOVED AND WHAT IS STILL TYPED is documented in spacecost/delivery.py.
# The short version: every chain delta-v is a DELTA_V_REFERENCE lookup now, so
# the table is the one authority; the six downleg departure burns are NOT,
# because two of them have no row at all and a third disagrees with its row by
# 2 m/s, and deriving all six uniformly would have moved two published prices
# under a change that moves none.

# The LEO anchor, off `LAUNCH_VEHICLES_REFERENCE` rather than typed.  Since
# spacecost v0.4.0 it is whatever vehicle the package's stated rule selects
# (operational, open to any buyer, priced by the launcher itself, cheapest
# headline $/kg) and asserts at import: Falcon Heavy (expendable).  Until
# v0.4.0 it was Falcon 9 (reusable), called "the cheapest operational
# figure", which it never was.  The name is `spacecost.LEO_LAUNCH_VEHICLE`,
# and the output notes read it rather than typing it.
_LEO_USD_PER_KG = spacecost.LEO_LAUNCH_USD_PER_KG

# The leg chains.  `None` and `[]` are DIFFERENT and both are used:
# `earth_surface` has no chain and avoids no launch, `leo` has an EMPTY chain
# and avoids the whole LEO price.  `_build_destination_table` below tests
# `is None` for exactly that reason, and a truthiness test there would price
# Earth's surface at the whole LEO price.
_DELIVERY_LEGS = spacecost.DELIVERY_CHAINS

delivered_cost_usd_per_kg = spacecost.delivered_cost_usd_per_kg

# THE FREIGHT EVERY PRICE HERE WAS WRITTEN AT, in $/kg: from Earth to the
# destination, and from there home.  spacecost works them out; these are held
# so that any release of it giving the same costs will do, and one giving
# others is refused at import instead of quietly pricing with them.  Moving a
# figure here is a new data contract and a new price release.  Held to 1e-12
# and not to the last bit, which `exp` rounds differently in another C library.
_FREIGHT_VEHICLE = "Falcon Heavy (expendable)"
_FREIGHT_USD_PER_KG: Dict[str, Tuple[float, float]] = {
    "earth_surface": (0.0, 0.0),
    "leo":           (2555.0, 25369.951037708917),
    "gto":           (5168.406530106761, 24831.72057973766),
    "geo":           (8461.961346746166, 33735.00287027558),
    "cislunar":      (7236.490329905104, 27161.385343944003),
    "lunar_surface": (48226.75754966641, 43530.62070241556),
    "mars_orbit":    (9154.067686134826, 29822.868721306837),
    "mars_surface":  (140732.30109968368, 92052.22438878153),
}


def _freight_moved() -> List[str]:
    """What spacecost says differently from the figures above, one line each."""
    moved = []
    if spacecost.LEO_LAUNCH_VEHICLE != _FREIGHT_VEHICLE:
        moved.append("the launcher is %s, not %s"
                     % (spacecost.LEO_LAUNCH_VEHICLE, _FREIGHT_VEHICLE))
    for key in sorted(set(_FREIGHT_USD_PER_KG) | set(spacecost.DELIVERY_CHAINS)):
        if key not in _FREIGHT_USD_PER_KG or key not in spacecost.DELIVERY_CHAINS:
            moved.append("only one of the two has %s" % key)
            continue
        flown = spacecost.DELIVERY_CHAINS[key] is not None
        now = (spacecost.delivered_cost_usd_per_kg(key) if flown else 0.0,
               spacecost.downleg_cost_usd_per_kg(key))
        for what, new, old in zip(("there", "home"), now, _FREIGHT_USD_PER_KG[key]):
            if not math.isclose(new, old, rel_tol=1e-12):
                moved.append("%s, %s: $%r/kg, not $%r" % (key, what, new, old))
    return moved


if _freight_moved():
    raise ImportError(
        "spacevalue's prices are written at another freight than spacecost %s "
        "gives (%s).  Install the spacecost pyproject.toml names, or move "
        "_FREIGHT_USD_PER_KG with a new data contract."
        % (spacecost.__version__, "; ".join(_freight_moved())))


# Terrestrial bulk-industrial water, for the earth_surface case.  Municipal /
# industrial bulk water runs $0.0005-0.002/kg; asteroid water landed on Earth
# competes with rain.  $0.001/kg and its band are a SCENARIO with no named
# sale point.  One delivered comparator: Omaha MUD's 2026 Schedule W-3, $1.9657
# per CCF above 5,000 CCF a month, at its 748 US gal per CCF is $0.000694/kg
# before the monthly minimum, service charge and 2% in-city addition; one
# utility's tariff, not an asteroid-water netback (General_Research rc-602).
_EARTH_SURFACE_WATER_USD_PER_KG = 0.001


# ─── THE PROSE THAT GOES IN THE CSV, AND WHY IT IS FORMATTED ────────────────
# 🚨  THESE STRINGS ARE OUTPUT.  They are written into the `notes` column of
# `mineral_value_catalog.csv`, so a number typed here is a number shipped to a
# reader, and it rots exactly like any other copy.  Every delta-v, mass
# fraction and percentage below is therefore INTERPOLATED FROM THE CHAIN the
# sentence is describing, not retyped beside it: if a `DELTA_V_REFERENCE` row
# moves, the chain moves and the sentence moves with it.
#
# The four figures that are NOT the chain are named constants with their
# citations, rather than digits buried mid-sentence, so a reader can see at a
# glance which numbers this table asserts and which it derives.  They are
# comparisons and context, not terms in the price.
_GEO_COPLANAR_GTO_BURN_M_S = 1_477.0   # the same apogee burn with no plane change
# 28.5 deg is a named reference scenario: Cape Canaveral's latitude standing
# in for the plane a GTO starts in, a comparator rather than a
# trajectory-specific transfer plane (General_Research rc-604).
_PARKING_INCLINATION_DEG   = 28.5      # reference launch-plane scenario
# Two-body: circularising at 200 km from spacecost's 2.65 km/s Hohmann arrival
# v-infinity, as its low-Mars-orbit TEI row derives it; not a DRA 5.0 figure
# (General_Research rc-769).
_MARS_200KM_CAPTURE_M_S    = 2_100.0   # circularising instead of binding an ellipse
_MARS_1SOL_ORBIT_KM        = (250, 33_793)   # NASA DRA 5.0 staging orbit, altitudes


def _burns(key) -> list:
    """The burn delta-v of a destination's chain, in flight order, m/s."""
    return [l[1] for l in (_DELIVERY_LEGS.get(key) or []) if l[0] == "burn"]


def _entry_survival_pct(key) -> float:
    """The `edl` leg's surviving mass fraction as a percentage, or 0.0."""
    for leg in (_DELIVERY_LEGS.get(key) or []):
        if leg[0] == "edl":
            return float(leg[1]) * 100.0
    return 0.0


def _build_destination_notes() -> Dict[str, str]:
    """The per-destination sentence, with every chain figure interpolated."""
    gto, geo, cis = _burns("gto"), _burns("geo"), _burns("cislunar")
    lun, m_o, m_s = _burns("lunar_surface"), _burns("mars_orbit"), _burns("mars_surface")
    plane_change = geo[1] - _GEO_COPLANAR_GTO_BURN_M_S
    return {
        "leo":           f"{spacecost.LEO_LAUNCH_VEHICLE} $/kg-to-LEO, "
                         "straight off Module 3.",
        "gto":           f"LEO -> GTO ({gto[0]:,.0f} m/s), the perigee burn "
                         "alone, into a "
                         f"{_PARKING_INCLINATION_DEG:.1f} deg transfer orbit "
                         "with its apogee at GEO (a reference scenario: Cape "
                         "Canaveral's latitude standing in for the launch "
                         "plane).  The depot sits in the plane "
                         "the launch puts it in, so no plane change is paid, "
                         "and this is the first leg of the geo chain: a GTO "
                         "kilogram is never the dearer of the two.",
        "geo":           f"LEO -> GTO ({geo[0]:,.0f} m/s), then an apogee burn "
                         f"of {geo[1]:,.0f} m/s that circularises and removes "
                         f"{_PARKING_INCLINATION_DEG:.1f} deg of "
                         "inclination at once.  Coplanar that burn would be "
                         f"{_GEO_COPLANAR_GTO_BURN_M_S:,.0f}, so "
                         f"{plane_change:,.0f} m/s of this price is the "
                         "reference launch plane, Cape Canaveral's latitude "
                         "standing in for the launch site.  Dearer per kilogram "
                         "than a cislunar depot, and a far narrower market "
                         "once it arrives.",
        "cislunar":      f"TLI + NRHO insertion ({cis[0]:,.0f} m/s) on one "
                         "cryo stage: an approximate cross-study benchmark, "
                         "a TLI from a 185 km parking orbit (NASA-CR-195527, "
                         "Table 2.1) plus a fast TLI-to-NRHO insertion "
                         "(Benson, Asher & Reese 2025, slide 5), from "
                         "different missions.",
        "lunar_surface": f"TLI + LOI ({lun[0]:,.0f} m/s) on a cryo stage, then "
                         f"powered descent ({lun[1]:,.0f} m/s) on a lander, "
                         "all three Apollo figures (NASA SP-4029).  "
                         "No atmosphere, so "
                         "every metre per second is propulsive — the Moon is "
                         "the nearest destination and among the dearest to "
                         "land on.",
        "mars_orbit":    f"TMI ({m_o[0]:,.0f} m/s), then {m_o[1]:,.0f} m/s of "
                         "capture into the "
                         f"{_MARS_1SOL_ORBIT_KM[0]:,d} x "
                         f"{_MARS_1SOL_ORBIT_KM[1]:,d} km 1-sol staging orbit "
                         "(NASA DRA 5.0, NASA/SP-2009-566, printed p. 22).  "
                         "Binding an ellipse is far cheaper than "
                         "circularising: the same arrival costs "
                         f"{_MARS_200KM_CAPTURE_M_S:,.0f} m/s into a 200-km "
                         "orbit, a two-body calculation at spacecost's "
                         "Hohmann arrival v-infinity, not a DRA figure.  "
                         "Nothing enters the atmosphere, so unlike "
                         "mars_surface there is no entry-survival fraction "
                         "on top.",
        "mars_surface":  f"TMI ({m_s[0]:,.0f} m/s), then entry, descent and "
                         "landing as one step, landing "
                         f"{_entry_survival_pct('mars_surface'):.0f}% of entry "
                         "mass, about MSL's and Perseverance's "
                         "entry-to-rover ratios: 899 of 3,153 kg, 28.5%, "
                         "and 1,026 of 3,369 kg, 30.5% (entry masses, "
                         "Edquist et al. 2022, Table 3; rover masses, JPL's "
                         "MSL fact sheet and NASA's Mars 2020 "
                         "flight-mechanics paper).  Powered descent is "
                         "inside that ratio, so no separate landing burn is "
                         "charged, and the discarded entry system is priced "
                         "as heat shield, structure and the rest, each at its "
                         "own rate (EDLAS Phase 3, Table 5; spacecost 0.23.0, "
                         "General_Research rc-981, rc-982).  Mars is far but "
                         "its atmosphere does most of the braking for free.",
    }


_DESTINATION_NOTES = _build_destination_notes()


def _build_destination_table() -> Dict[str, dict]:
    """Materialise the destination table, deriving every in-space price."""
    out = {}
    for key, legs in _DELIVERY_LEGS.items():
        if legs is None:                     # Earth's surface avoids no launch
            out[key] = {
                "usd_per_kg": 0.0,
                "dv_above_leo_m_s": 0.0,
                "basis": "terrestrial market price",
                "notes": "Material delivered to Earth's surface avoids no "
                         "launch, so it is worth its terrestrial commodity "
                         "price and nothing more.",
            }
            continue
        dv_total = sum(l[1] for l in legs if l[0] == "burn")
        cost     = delivered_cost_usd_per_kg(key)
        hardware = spacecost.delivery_hardware_usd_per_kg(key)
        out[key] = {
            "usd_per_kg": cost,
            "dv_above_leo_m_s": dv_total,
            "basis": ("launch cost avoided (LEO)" if not legs
                      else f"launch cost avoided (LEO + {dv_total:,.0f} m/s"
                           + (" + entry" if any(l[0] == "edl" for l in legs) else "")
                           + ")"),
            "notes": (f"Derived from ${_LEO_USD_PER_KG:,.0f}/kg to LEO "
                      f"({spacecost.LEO_LAUNCH_VEHICLE}, Module 3): "
                      + _DESTINATION_NOTES.get(key, "")
                      + f"  Needs {spacecost.delivery_mass_ratio(key):,.2f} kg "
                        f"in LEO per kg delivered"
                      + (f", plus ${hardware:,.0f}/kg for the stages the "
                         f"chain expends." if hardware else ".")),
        }
    return out


DELIVERY_DESTINATIONS: Dict[str, dict] = _build_destination_table()

# The solar system as one economy: not a place with a price of its own but every
# place in space at once.  Its table is theirs, one after another, and
# `delivery_destination` says whose a row is.
SOLAR_SYSTEM = "solar_system"
HUBS = tuple(k for k, d in DELIVERY_DESTINATIONS.items() if d["usd_per_kg"] > 0.0)
INSTALLABLE = (*DELIVERY_DESTINATIONS, SOLAR_SYSTEM)


# ─── DOWNLEG: GETTING IT FROM A DEPOT TO THE TERRESTRIAL MARKET ──────────────
# A commodity with no in-space demand is not worthless at a depot; it is
# worth its Earth price MINUS whatever it costs to fly it the rest of the way
# down.  Someone has to pay that leg; the miner selling at the depot eats it
# in the price.
#
# Moved to `spacecost.delivery` with the delivery chains above, and for the
# same reason: the capsule, TPS and recovery lines were three more
# hand-retyped copies of `OPERATIONAL_COSTS_REFERENCE` rows, and they are read
# off that table now.
#
# The surface cases are punishing, and correctly so: hauling material back UP
# out of a gravity well you just landed in is close to the worst thing you can
# do with it.  Mars in particular costs more to ship home from than platinum
# is worth (gold, rhodium and iridium still clear it), the honest answer: you
# do not mine asteroids to deliver platinum to Mars and then fly it back.
downleg_cost_usd_per_kg = spacecost.downleg_cost_usd_per_kg


# ─── IN-SPACE UTILITY BY COMMODITY ───────────────────────────────────────────
# How much of the launch-cost-avoided a commodity actually captures at an
# in-space destination.  1.0 means it is a drop-in substitute for the same
# mass launched from Earth; 0.0 means there is no in-space market for it at
# all and it can only be sold by flying it down.
#
# THESE ARE ENGINEERING JUDGEMENTS, NOT MEASUREMENTS.  Unlike the price
# above, which is derived from the rocket equation and a real launch price,
# no market exists yet to calibrate these against.  They are the single
# biggest soft assumption in the in-space case, so they live here as one
# obvious table rather than being buried per-entry.
#
# This table is the BASE PROFILE, and it describes a destination with no local
# resources of any kind: LEO and cislunar, where the only alternative to
# importing a kilogram from an asteroid is launching that kilogram from Earth.
# Planetary surfaces have a third option, dig it up locally, and they get
# per-destination overrides in IN_SPACE_UTILITY_BY_DESTINATION below.
IN_SPACE_UTILITY: Dict[str, float] = {
    # Volatiles, the canonical in-space commodity.  Water is propellant
    # feedstock, radiation shielding, life support and coolant.  The step
    # after extracting and conditioning it depends on the propulsion route:
    # a chemical hydrolox depot electrolyses it to H2 and O2 (NASA's PTD-1
    # flew HYDROS-C, which electrolyses water and burns the gases), while a
    # water resistojet uses it directly (AQUARIUS on EQUULEUS, Sekine et al.
    # 2024; spacecost's Water row).  Neither says what extracting water from
    # asteroid ice takes (General_Research rc-864).
    # The four water factors, 1.00 here (LEO, cislunar, Mars orbit), 0.80 at
    # GEO, 0.60 on the lunar surface and 0.25 on Mars, are SCENARIOS: each
    # destination's comment gives a use or local-supply reason, and none is a
    # derivation or calibration with a buyer, local supply or market boundary.
    # The in-space price is utility x launch cost avoided, less processing, so
    # every 0.10 of a factor moves water's price by a tenth of that
    # destination's launch cost avoided (General_Research rc-823).
    "water":            1.00,
    # Structural metals.  Discounted for the in-space manufacturing gap:
    # raw Fe-Ni is not a pressure vessel, and the melting / forming plant that
    # turns it into one is not costed anywhere in this pipeline.
    # 0.70 is a scenario informed by manufacturing maturity, not a measured
    # substitution fraction.  NASA's in-space metals TMP closed with no
    # in-space mechanical or volumetric testing (Roberts et al. 2023), and
    # ESA's MELT, the first metal printer on ISS (2024), compared four prints
    # with Earth copies (NASA ISAM State of Play 2026, p. 266).  Neither
    # gives a delivered product, throughput or demand (General_Research
    # rc-424).
    "iron":             0.70,
    "nickel":           0.70,
    "cobalt":           0.70,
    "copper":           0.70,   # wiring, coils, heat exchangers
    "nickel-iron":      0.70,
    "awaruite":         0.70,
    "magnetite":        0.40,   # oxide, needs reduction before it is metal
    "troilite":         0.30,   # sulphur source, minor structural use
    # v1.11.0.  Chromium and titanium are structural alloying metals, and
    # take the structural discount; their ores, like magnetite, need reducing
    # first.  Schreibersite is a metal phosphide and sits with the alloy.
    # Both are inherited scenarios.  Schreibersite takes nickel-iron's
    # factors with no phosphide-specific product or mass balance (rc-483).
    # The oxide ores' 0.40 and their overrides have no ore-to-product yield
    # behind them; NASA's ilmenite reduction (NASA-CR-171982) is an oxygen
    # product, a process comparator and not a utility (rc-450).
    "chromium":         0.70,
    "titanium":         0.70,
    "schreibersite":    0.70,
    "chromite":         0.40,
    "ilmenite":         0.40,
    # Silicates.  Usable as bulk radiation shielding and as 3-D-printing /
    # sintering feedstock, but a poor per-kg substitute for engineered
    # structure, and available in quantity from the Moon as well.  0.25 is a
    # COMPOSITE of all of that, not a shielding ratio to water: as shielding
    # alone, dry regolith comes within ~1.2x of water on NASA's GCR
    # cell-transformation metric at 10-30 g/cm2 (NASA TP-3473, Fig. 15,
    # digitised by General_Research, rc-296), so the 4:1 gap here is
    # feedstock and market judgement, not shielding physics, and no source
    # quantifies that non-shielding part: 0.25 is a scenario.
    "olivine":          0.25, "pyroxene":        0.25, "orthopyroxene": 0.25,
    "enstatite":        0.25, "plagioclase":     0.25, "spinel":        0.25,
    "phyllosilicates":  0.25, "oxides":          0.25, "silicates":     0.25,
    # Carbon and organics: composites, plastics, agriculture feedstock.  Both
    # are engineering scenarios.  The one cited route is Mars-made plastic
    # from CO2 and H2 (Moses & Bushnell, NASA/TM-2016-219182, sec. 3.1.2),
    # not asteroid carbon (rc-430).  C1 chondrites carry up to 6% organics
    # (Lewis, NASA SP-509) and methane is a resistojet fluid (Morren et al.,
    # NASA TM-100113), but neither sizes polymer or agriculture demand
    # (rc-429).
    "carbon":           0.40,
    "organics":         0.20,
    # v1.11.0, the other volatiles and chemicals.  Ammonia is FEEDSTOCK for
    # nitrogen, the gas a closed habitat leaks and cannot make: it must be
    # dissociated and the N2 separated and purified, at best 1.216 kg of NH3
    # per kg of N2, the hydrogen left over (rc-977).  It is also a resistojet
    # propellant; CO2 is the carbon feed for Sabatier methane.  Both are
    # discounted off water's 1.00 because neither is the depot's main trade.
    # Sulfur and phosphorus are process chemicals and fertiliser, by the kg.
    # All six factors here are engineering scenarios; the sources give uses,
    # not a fraction of launch cost avoided.  Ammonia: a 30 kW arcjet reaches
    # <800 s at ~30% efficiency (JPL Pub 90-4, p. 41), and a crew loses
    # 9-4,620 kg of nitrogen a mission, by destination (ICES-2026-238, Table
    # 4) (rc-425).  CO2: a resistojet fluid (NASA TM-100113) and the Sabatier
    # feed (ICES-2019-077) (rc-426).  Carbonates: Lewis's NIAC propellant
    # study needs 352 t of CO2 per 1,000 t of propellant (NNX15AL85G, p. 30)
    # but does not take it from carbonates (rc-431).  Phosphorus: CELSS
    # diets need ~0.8-0.9 g a person-day (NASA CR-4229, p. 60), and plant
    # nutrient recovery targets 60% (NTRS 20160006646) (rc-427).  Sulfur:
    # ISS's Sabatier record has it as a catalyst poison (ICES-2026-601,
    # PDF p. 2), and no source gives a demand for it (rc-428, rc-802).
    "ammonia":          0.60,
    "carbon dioxide":   0.30,
    "carbonates":       0.25,   # the CO2 source, and otherwise shielding rock
    "sulfur":           0.10,
    "phosphorus":       0.10,
    # v1.12.0, the detailed phases, each at the row of the mineral it resolves
    # or the ore it is: the alloys at nickel-iron's 0.70, the Fe and Ni
    # sulfides at troilite's 0.30, perovskite at ilmenite's, hibonite at
    # spinel's.  Oldhamite and the phosphates follow CARBONATES: as they are,
    # they are shielding rock at 0.25, and the element they carry (S, P) is
    # priced as that element when they are taken apart.  At sulfur's or
    # phosphorus's 0.10 they would be worth LESS than the residual rock they
    # are carved out of, so naming a phosphate would make a body worse for a
    # reason with no physics in it: caught on the first priced table.
    # Each is an inherited proxy, not a phase-specific derivation: the Fe-Ni
    # phases at nickel-iron's 0.70 (rc-472); the sulfides at troilite's
    # 0.30, whose nearest source is lunar sulfur concrete made from
    # recovered sulfur, not ore (Grugel, NASA/TM-2008-215250) (rc-447);
    # oldhamite and the phosphates at carbonates' 0.25 (rc-473); hibonite at
    # spinel's, with no hibonite-specific use (rc-454).
    "kamacite":         0.70, "taenite":      0.70, "tetrataenite": 0.70,
    "cohenite":         0.70,
    "pyrrhotite":       0.30, "pentlandite":  0.30, "niningerite":  0.30,
    "daubreelite":      0.30, "oldhamite":    0.25,
    "merrillite":       0.25, "chlorapatite": 0.25,
    "perovskite":       0.40, "hibonite":     0.25,
    # data contract 1.26.0: the elements rock is taken apart into, whose figures
    # and reasons are in `rock.LIGHT`.
    **{e.name: e.utility for e in _rock.LIGHT},
    # Gallium, germanium, rhenium, tungsten and molybdenum stay at 0.00 with
    # the precious metals: nobody in orbit buys them for their own sake.
    # Everything not listed, the precious metals above all, defaults to 0.0.
    # That does NOT make them worthless at a depot: a zero here means only
    # that nobody in orbit wants the material for its own sake, so it is
    # valued by shipping it down instead (terrestrial price less the downleg).
    # See in_space_price_usd_per_kg.
}
IN_SPACE_UTILITY_DEFAULT = 0.0


# ─── UTILITY BY DESTINATION  (v1.7.0) ────────────────────────────────────────
# Until v1.7.0 one utility table served every in-space destination, so a
# kilogram of olivine was assumed to be worth the same fraction of its freight
# on the surface of Mars as at a propellant depot in LEO.  It is not, and the
# reason is not distance; it is that THE ALTERNATIVE TO IMPORTING IS NOT
# ALWAYS LAUNCHING FROM EARTH.
#
#   LEO, cislunar    Empty space.  Nothing is available locally at any price,
#                    so the only substitute for asteroid material is the same
#                    material launched from Earth.  These keep the base table
#                    above; they are the calibration anchor, and every
#                    override below is defined as a deviation from them.
#   lunar_surface    Sits on 4×10^19 t of silicate regolith containing 5-15 wt%
#                    FeO plus mare ilmenite, and (at the poles) water ice.
#   mars_surface     Sits on metres-thick mid-latitude ground ice (SHARAD /
#                    SWIM), 1-3 wt% hydrated regolith measured by Curiosity's
#                    SAM, a 95.1% CO2 atmosphere, and a globally oxidised
#                    iron-rich crust.
#
# So the correction runs mostly DOWNWARD, and hardest at the destination that
# is furthest away, which inverts the naive reading of the price table above.
# Mars has the dearest freight ($140,732/kg) AND the poorest market for bulk
# asteroid material, because a settlement with an atmosphere and a crust makes
# its own water, carbon and rock.  Do not "fix" that by raising these back up:
# the high delivered cost is what Earth would pay, and the low utility is the
# competition Earth's freight does not face.
#
# Every override runs DOWNWARD.  That is not modesty, it is the only direction
# this table can be moved without the change becoming a way to manufacture
# viability, which is the one thing the in-space case must not be tuned into.
#
# CONSIDERED AND REJECTED: giving the precious metals a small non-zero
# utility (0.05) at the two SURFACE destinations.  The physical argument is
# sound; a crewed base runs fuel cells, electrolysers and Sabatier reactors
# and wants Pt/Pd/Ru catalysts, where a propellant depot genuinely does not.
# It was dropped because this module prices each commodity with ONE $/kg and
# ONE market depth, and in_space_price_usd_per_kg routes on unit price alone.
# Gold at a lunar base would then route "used in space" at $76,060/kg into a
# 25 kg/yr catalyst market, beating a $30,061/kg route into a 3,000,000 kg/yr
# terrestrial one, a five-order-of-magnitude cliff in market depth, invisible
# to the router, that would make precious-metal bodies look worse for a reason
# with no physics in it.  The real behaviour is a blend (sell the first few kg
# in space, fly the rest home) and this pipeline cannot express a blend.
# Restoring it needs a quantity-aware route choice first, not a bigger table.
#
# Softer than the base table, which is already the softest thing in the
# pipeline.  These are judgements about economies that do not exist.
IN_SPACE_UTILITY_BY_DESTINATION: Dict[str, Dict[str, float]] = {
    "leo":      {},                  # base profile, no local resources
    # \U0001f6a8  v1.9.0.  GEO IS THE FIRST DESTINATION WHOSE OVERRIDES RUN DOWNWARD
    # ON THE METALS AND THE ROCK RATHER THAN ON THE VOLATILES, and it is a
    # different ARGUMENT from every block below, not a different number.
    #
    # The lunar and martian overrides are about local SUPPLY: a settlement
    # standing on a crust can dig up its own water and iron, so imported
    # material competes with local mining.  Nothing is mined at GEO and
    # nothing ever will be.  These discounts are about local DEMAND, which is
    # the other half of what this table means: utility is "how good a
    # substitute 1 kg of this is for a LAUNCHED kg here", and nobody launches
    # a kilogram of copper to geostationary orbit.  A GEO depot exists to
    # refuel and service satellites; there is no factory 36,000 km up, no
    # crew, and no construction site.  So the volatiles keep most of their
    # value and the feedstock loses nearly all of it.
    #
    # That makes GEO the destination most sensitive to this table, which
    # is the softest thing in the pipeline.  The price above is derived from
    # the rocket equation; the numbers below are judgement about a market
    # that does not exist yet.  They are also still overrides that run
    # DOWNWARD from the base profile, which is the invariant that keeps this
    # table from becoming a way to manufacture viability.
    "geo": {
        # Propellant feedstock is the whole business case, and water is the
        # feedstock: electrolysed for orbit-raising, or fed to a water
        # thruster directly.  Discounted off the base 1.00 because a depot
        # with no crew has no life support and no coolant loop to fill, which
        # is two of the four uses the base profile is built on.
        "water":            0.80,
        # There is no manufacturing at GEO.  The base profile already
        # discounts raw Fe-Ni to 0.70 for "the melting and forming plant that
        # turns it into a pressure vessel is not costed anywhere in this
        # pipeline"; at GEO that plant is not merely uncosted, it is
        # implausible.  Ni / Co / Cu are discounted here where the two
        # surfaces leave them alone, and the reason is the one above: those
        # overrides are about there being no local ORE, this one is about
        # there being no local FACTORY.
        # 0.15 is a scenario: an ISS printing demonstration (ESA MELT) does
        # not establish a GEO factory or an asteroid-alloy chain (rc-424).
        "iron":             0.15, "nickel":       0.15, "cobalt":     0.15,
        "copper":           0.15, "nickel-iron":  0.15, "awaruite":   0.15,
        "magnetite":        0.05, "troilite":     0.05,
        # Bulk shielding is the one real use for rock here, and GEO spends
        # most of its time outside the magnetosphere, so it is not zero.  It
        # is not 0.25 either: nobody bolts raw olivine to a comsat.
        "olivine":          0.05, "pyroxene":     0.05, "orthopyroxene": 0.05,
        "enstatite":        0.05, "plagioclase":  0.05, "spinel":        0.05,
        "phyllosilicates":  0.05, "oxides":       0.05, "silicates":     0.05,
        # No chemical plant and no agriculture.
        "carbon":           0.05,
        "organics":         0.05,
        # v1.11.0.  The same two arguments: no factory for the metals, and no
        # crew, agriculture or chemistry for the rest.  Ammonia keeps some
        # value as resistojet propellant, which is the business GEO is in.
        # The flight behind that use is ATS-4's ammonia resistojet (Shaw,
        # Pugmire & Callens, AIAA 69-296): designed for geosynchronous
        # stationkeeping, it ran 825 h and used 35% of a 3 lb load, but in
        # the decaying elliptical orbit ATS-4 was left in, not at GEO.  It
        # shows the application; nothing sizes a GEO ammonia market, and the
        # 0.40 is a valuation scenario.  The 30 kW arcjet report (JPL Pub
        # 90-4) is a performance comparator for a different thruster
        # (General_Research rc-976).
        "chromium":         0.15, "titanium":     0.15, "schreibersite": 0.15,
        "chromite":         0.05, "ilmenite":     0.05, "carbonates":    0.05,
        "ammonia":          0.40, "carbon dioxide": 0.05,
        "sulfur":           0.05, "phosphorus":   0.05,
        # v1.12.0.  As the rows they resolve: the alloys as nickel-iron, the
        # rest as the ores and rock beside them.
        "kamacite":         0.15, "taenite":      0.15, "tetrataenite": 0.15,
        "cohenite":         0.15,
        "pyrrhotite":       0.05, "pentlandite":  0.05, "niningerite":  0.05,
        "daubreelite":      0.05, "oldhamite":    0.05,
        "merrillite":       0.05, "chlorapatite": 0.05,
        "perovskite":       0.05, "hibonite":     0.05,
        # Precious metals stay at the base 0.00 and route down, as everywhere.
    },
    "cislunar": {},                  # base profile, no local resources
    # 🚨  v1.8.0.  mars_orbit TAKES THE BASE PROFILE, AND THE EMPTY DICT IS
    # THE WHOLE POINT.  It will look like an oversight next to the block
    # below, and copying mars_surface's overrides up into it is the one edit
    # that would destroy this destination's meaning.
    #
    # The overrides below exist because a settlement STANDING ON a crust can
    # dig up its own water, iron and rock, so asteroid material competes with
    # local mining.  A depot in a 1-sol orbit competes with nothing of the
    # kind: everything martian is 3,400 km down a gravity well that costs
    # 4,100 m/s of ascent to climb, which is more than the 3,600 m/s of TMI
    # that brought the cargo from Earth in the first place.  The alternative
    # to importing a kilogram HERE is launching that kilogram from Earth,
    # which is the exact condition the base profile is calibrated on.
    #
    # So the ISRU discount that carries the mars_surface result is not a
    # property of Mars, it is a property of being ON Mars, and this
    # destination is the control that says so.
    "mars_orbit": {},                # base profile: the crust is 4,100 m/s away
    "lunar_surface": {
        # Polar ice is real and is the entire premise of a lunar base, but it
        # is in permanently shadowed craters at ~40 K with no sunlight to work
        # by.  Discounted, not eliminated.
        "water":            0.60,
        # Regolith is 5-15 wt% FeO and the mare carries ilmenite; hydrogen
        # reduction and molten regolith electrolysis both work at lab scale.
        "iron":             0.45,
        "nickel-iron":      0.45,
        "awaruite":         0.45,
        "magnetite":        0.25,
        # Ni / Co / Cu are NOT discounted.  No concentrated ore of any of them
        # is known on the Moon, and they are what motors, batteries and wiring
        # are made of; the base table's 0.70 already prices the manufacturing
        # gap.
        # Shipping silicate rock to a body made of silicate rock.  Kept just
        # above zero for the specific phases nobody has demonstrated
        # separating from regolith, not for bulk shielding mass.
        "olivine":          0.03, "pyroxene":       0.03, "orthopyroxene": 0.03,
        "enstatite":        0.03, "plagioclase":    0.03, "spinel":        0.03,
        "phyllosilicates":  0.03, "oxides":         0.03, "silicates":     0.03,
        # Carbon is one of the genuinely scarce elements on the Moon;
        # solar-wind implantation leaves it at ~100 ppm, which is not a
        # resource.  No discount.  v1.11.0: nor for CO2 or ammonia, the
        # volatiles of carbon and nitrogen, which are scarcer still.
        # v1.11.0.  Mare basalt is up to ~20 wt% ilmenite, the most studied
        # lunar ore there is, so its titanium competes with local supply the
        # way the regolith's iron does.
        "titanium":         0.45,
        # v1.12.2.  And chromium, by the same argument: its ore is discounted
        # here (chromite 0.25, chromite-bearing mare basalt) and the metal had
        # kept the base 0.70, so a chromite hold was valued through its
        # chromium at the full structural price and the ore discount bought
        # nothing.  Asserted with iron and titanium; see _UTILITY_FAMILIES.
        "chromium":         0.45,
        "ilmenite":         0.03,
        "chromite":         0.25,
        "carbonates":       0.03,   # as rock; its CO2 is priced as CO2
        # v1.12.0.  The alloys compete with regolith iron as nickel-iron does;
        # perovskite with mare ilmenite; hibonite, oldhamite and the
        # phosphates are rock as carbonates are (their S and P are priced as
        # S and P).  The Fe and Ni sulfides take the base, as troilite does.
        "kamacite":         0.45, "taenite":      0.45, "tetrataenite": 0.45,
        "cohenite":         0.45,
        # v1.12.1.  Schreibersite sits with the alloy (base 0.70, geo 0.15,
        # mars_surface 0.40, all nickel-iron's) and was the one alloy phase
        # left at the base here, worth 0.70 of a launched kilogram where
        # every Fe-Ni phase beside it took 0.45.  Found by holding the table
        # to the families its own comments state; see _UTILITY_FAMILIES.
        "schreibersite":    0.45,
        # Aluminium has no row: a lunar base does use qualified Al alloy (the
        # Apollo LM's rigid structure; 2024-T3 in ESAS pressure-shell sizing,
        # Belvin et al. 2006, AIAA 2006-7338, p. 10), but turning asteroid
        # hibonite or plagioclase into alloy is deferred, so hibonite stays
        # rock.  A market for it would need buyer lots or a deployment
        # cadence and a qualified product route (General_Research rc-1100).
        "perovskite":       0.03, "hibonite":     0.03, "oldhamite":    0.03,
        "merrillite":       0.03, "chlorapatite": 0.03,
        # Precious metals stay at the base 0.00 and route down; see the
        # rejected-change note above.
    },
    "mars_surface": {
        # Mars has more accessible water than anywhere in the model except
        # Earth.  Importing water to Mars is the least defensible trade the
        # flat table used to permit, and the Mars headline result rested on it.
        "water":            0.25,
        # A globally oxidised, iron-rich crust, plus loose meteoritic iron
        # sitting on the surface (Meridiani "Heat Shield Rock").
        "iron":             0.40,
        "nickel-iron":      0.40,
        "awaruite":         0.40,
        "magnetite":        0.15,
        "troilite":         0.15,   # Mars has abundant crustal sulphate
        # Ni / Co / Cu again undiscounted, no known concentrated martian ore.
        # Basalt, everywhere, for free.
        "olivine":          0.02, "pyroxene":       0.02, "orthopyroxene": 0.02,
        "enstatite":        0.02, "plagioclase":    0.02, "spinel":        0.02,
        "phyllosilicates":  0.02, "oxides":         0.02, "silicates":     0.02,
        # The atmosphere is 95.1% CO2 by volume: Curiosity's annual mean at
        # Gale crater, 0.951 +/- 0.003 (Trainer et al. 2019, Table 3), a site
        # measurement whose corrections use Gale's 846 Pa annual mean.  636 Pa
        # is a different figure, the NSSDCA Mars Fact Sheet's reference at
        # the mean radius (400-870 Pa with season).  Collecting it is
        # demonstrated on the ground: KSC's MARCO POLO freezers met 88 g/h of
        # CO2 at 50 psia over four 7-hour integrated tests (KSC 2016 Annual
        # Report).  The carbon itself costs nothing; delivered CO2, methane
        # and other carbon products each cost their processing, so these
        # factors are scenarios, not derived from the abundance
        # (General_Research rc-979).  Sabatier + electrolysis turns it and
        # the local water into methane and onward feedstock, which is most of
        # what "organics" would be for.
        "carbon":           0.02,
        "organics":         0.05,
        # v1.11.0.  The same atmosphere is the CO2, and 2.59% of it is N2, the
        # nitrogen an ammonia import would supply.  The crust is sulfate-rich
        # (Curiosity, Opportunity), and its basalt is Fe-Ti-Cr oxide-bearing.
        "carbon dioxide":   0.02,
        "carbonates":       0.02,
        "ammonia":          0.30,
        "sulfur":           0.05,
        "schreibersite":    0.40,
        "chromite":         0.02,
        "ilmenite":         0.02,
        # v1.12.2.  The basalt is Fe-Ti-Cr oxide-bearing, which is why the two
        # ores above sit at 0.02, and its titanium and chromium compete with
        # local supply the way its iron does, so they take iron's 0.40.  Left
        # at the base 0.70 they undid the ore discounts: Stage 4 values an ore
        # at the better of its own price and its yields, and ilmenite worth
        # $3,696/kg as rock was valued at $68,087 through its titanium.  The
        # lunar block made this argument for titanium in v1.11.0.  Ni / Co /
        # Cu stay undiscounted: no concentrated martian ore of them is known.
        "titanium":         0.40,
        "chromium":         0.40,
        # v1.12.0.  The alloys as nickel-iron; the Fe and Ni sulfides as
        # troilite, since the crust is sulfate-rich; perovskite and hibonite as
        # the basalt's oxides; oldhamite and the phosphates as rock, as
        # carbonates are (their S and P are priced as S and P).
        "kamacite":         0.40, "taenite":      0.40, "tetrataenite": 0.40,
        "cohenite":         0.40,
        "pyrrhotite":       0.15, "pentlandite":  0.15, "niningerite":  0.15,
        "daubreelite":      0.15, "oldhamite":    0.02,
        "merrillite":       0.02, "chlorapatite": 0.02,
        "perovskite":       0.02, "hibonite":     0.02,
        # Precious metals stay at the base 0.00 and route down; see the
        # rejected-change note above.  At Mars that is zero for the ones worth
        # less than the downleg (platinum), not for gold, rhodium or iridium.
    },
}

# data contract 1.26.0: the light elements' own discounts, from `rock`.
for _place, _over in _rock.UTILITY_AT.items():
    IN_SPACE_UTILITY_BY_DESTINATION[_place].update(_over)
del _place, _over

# v1.16.0.  gto TAKES GEO's PROFILE, BY REFERENCE, AND THAT IS THE ARGUMENT
# RATHER THAN A SHORTCUT.  A refuelling depot in GTO serves exactly the
# customers the GEO depot does, the GEO-bound satellites, one burn earlier:
# no factory, no crew, no construction, and a business that is propellant.  So
# GEO's case for every override above holds here word for word, and a second
# typed copy of the block would be two judgements waiting to disagree.  What
# differs between the two is the price (the rocket equation) and the depth of
# the market (IN_SPACE_ANNUAL_DEMAND_KG), not what a kilogram substitutes for.
IN_SPACE_UTILITY_BY_DESTINATION["gto"] = IN_SPACE_UTILITY_BY_DESTINATION["geo"]


# v1.12.0: the rule the comment above states, asserted.  An override that ran
# UPWARD would be a way to manufacture viability, and this table grows by
# hand every time a commodity is added.
_UPWARD = sorted((dest, name) for dest, over in IN_SPACE_UTILITY_BY_DESTINATION.items()
                 for name, u in over.items()
                 if u > IN_SPACE_UTILITY.get(name, IN_SPACE_UTILITY_DEFAULT))
assert not _UPWARD, "utility overrides must run DOWNWARD from the base: %s" % _UPWARD
del _UPWARD

# v1.12.1: the families the comments above state, asserted at every
# destination.  Each row of a family is priced "as" its first member, and a
# destination override added for one member and not the rest is the defect
# this caught: schreibersite at lunar_surface kept the base 0.70 while every
# Fe-Ni phase there took 0.45.  A judgement may move a family; it may not
# split one.
_UTILITY_FAMILIES: Dict[str, List[str]] = {
    "the alloy, as nickel-iron": ["nickel-iron", "awaruite", "kamacite", "taenite",
                                  "tetrataenite", "cohenite", "schreibersite"],
    "the sulfides, as troilite": ["troilite", "pyrrhotite", "pentlandite",
                                  "niningerite", "daubreelite"],
    "S and P carriers, as carbonates": ["carbonates", "oldhamite", "merrillite",
                                        "chlorapatite"],
    "perovskite, as ilmenite": ["ilmenite", "perovskite"],
    "hibonite, as spinel": ["spinel", "hibonite"],
    # v1.12.2.  A metal whose local ore a destination discounts competes with
    # local supply as that destination's iron does.  Ni, Co and Cu are not in
    # it: no concentrated ore of any of them is known on the Moon or Mars.
    "the metals with a local ore, as iron": ["iron", "titanium", "chromium",
                                             "magnesium", "aluminium", "manganese"],
}
_SPLIT = sorted(
    (dest, family) for dest in list(IN_SPACE_UTILITY_BY_DESTINATION) + [""]
    for family, names in _UTILITY_FAMILIES.items()
    if len({IN_SPACE_UTILITY_BY_DESTINATION.get(dest, {}).get(
        n, IN_SPACE_UTILITY.get(n, IN_SPACE_UTILITY_DEFAULT)) for n in names}) > 1)
assert not _SPLIT, "a utility family is priced at two levels: %s" % _SPLIT
del _SPLIT


def in_space_utility(name: str, destination: str) -> float:
    """How good a substitute 1 kg of `name` is for a launched kg at `destination`.

    Per-destination override first, base profile second, 0.0 last.  An unknown
    destination falls through to the base profile, which is the conservative
    choice: it assumes no local competition, so it can only over-value the
    material, and the caller has already warned about the unknown key.
    """
    dest = str(destination or "").strip().lower()
    name = _rock.sold_as(name)
    override = IN_SPACE_UTILITY_BY_DESTINATION.get(dest, {})
    if name in override:
        return float(override[name])
    return float(IN_SPACE_UTILITY.get(name, IN_SPACE_UTILITY_DEFAULT))


# ─── HOW BIG IS THE MARKET?  (v1.5.0) ────────────────────────────────────────
# Prices in this pipeline were static at the point of sale: a mission could
# return any quantity of platinum and still sell every kilogram at spot.  That
# is the one remaining assumption that flatters the model in a direction
# nothing else corrects, because the whole "just fly more missions" lever;
# nre_amortization_missions, has no natural stopping point without it.
#
# Terrestrial figures are USGS Mineral Commodity Summaries annual primary
# production.  Bulk commodities Earth has in effective abundance carry a
# deliberately huge number so saturation never binds on them.
# kg of NH3 per kg of its nitrogen: NIST's NH3 molecular weight over CIAAW's
# abridged atomic weight of N.
_NH3_PER_N = 17.0305 / 14.007

ANNUAL_WORLD_PRODUCTION_KG: Dict[str, float] = {
    # Precious: small markets, and the ones asteroid mining always targets
    "osmium":         5.0e2,      # ~500-550 kg/yr over 2024-25 (IPA/SFA factsheet, 2026), a by-product of a by-product
    # Iridium, rhodium and ruthenium: no edition or series is recorded for these
    # three, and USGS MCS does not report them one by one, so they are rounded
    # scenario figures, not mine production read from MCS.  The comparator is
    # a different series: Johnson Matthey's PGM Market Report 2026 gives 2025
    # total primary supply of 7.1 t Ir (p. 34), 21.8 t Rh (p. 32) and 30.2 t
    # Ru (p. 33); the stored figures run 5.6% and 5.5% above it for the first
    # two and 0.7% below for ruthenium (General_Research rc-524).
    "iridium":        7.5e3,      # ~7.5 t
    "rhodium":        2.3e4,      # ~23 t
    "ruthenium":      3.0e4,      # ~30 t
    # Platinum, palladium, gold, silver and the three base metals below:
    # world mine output is a gross SCALE proxy for the Earth market, not what
    # buyers would take of an asteroid supplier's metal, and no offtake or
    # market share is modelled (General_Research rc-1030, rc-1032, rc-1050
    # to rc-1054).  The flows it is not, for comparison, all 2025:
    #   platinum   173 t mined, 52 t recycled, 273 t demand (WPIC Platinum
    #              Quarterly Q3 2026, Table 7);
    #   palladium  205.0 t primary, 97.4 t secondary, 315.3 t demand
    #              (Johnson Matthey PGM Market Report 2026, p. 30);
    #   gold       3,671.6 t mined, 1,404.3 t recycled, 5,002.3 t demand,
    #              of it 2,175.3 t investment, 863.3 t central banks, 1,638.0
    #              t jewellery and 322.8 t technology (World Gold Council,
    #              Gold Demand Trends FY 2025, Table 1);
    #   silver     26,331 t mined, 6,145 t recycled, 35,166 t demand, 20,446 t
    #              of it industrial (World Silver Survey 2026, Appendix 1);
    #   cobalt     270 kt mined, 276 kt demand in all forms, ~77 kt of it as
    #              refined metal (Cobalt Institute, Cobalt Market Report
    #              2025, Fig. 7);
    #   copper     23.197 Mt mined, 28.656 Mt refined, 28.201 Mt refined use
    #              (ICSG forecast release, April 2026, p. 2);
    #   nickel     3.875 Mt primary production, 3.577 Mt use (INSG, October
    #              2026).
    # Selling into the exchange is a further condition: LPPM good delivery
    # (99.95% Pt), COMEX Rules 111101, 112101 and 113101 (Grade 1 cathode,
    # 999 Ag, 995 Au) and LME (99.80% Ni, 99.8% Co), each with approved
    # brands.  Those apply to physical settlement only; the reference prices
    # here are benchmarks, not a delivery.
    "platinum":       1.7e5,     # ~170 t mined, 2025e (USGS MCS 2026)
    "palladium":      1.9e5,      # ~190 t mined, 2025e (USGS MCS 2026)
    "gold":           3.3e6,      # ~3,300 t mined, 2025e (USGS MCS 2026)
    "silver":         2.6e7,      # ~26,000 t mined, 2025e (USGS MCS 2026, Silver), mine output and not demand (rc-523)
    # Base metals; large markets, saturation effectively never binds
    "cobalt":         3.1e8,      # ~310,000 t mined, 2025 (USGS MCS 2026)
    "copper":         2.3e10,     # ~23 Mt mined, 2024 and 2025e; refinery 29 Mt, 2025e (USGS MCS 2026)
    "nickel":         3.9e9,      # ~3.9 Mt mined, 2025e (USGS MCS 2026)
    # Iron is priced as No. 1 heavy-melting scrap but capped at world PIG
    # IRON: a broad substitution scenario, not the scrap market.  The scrap
    # flows, each with its own coverage: ~630 Mt/yr of recycled steel used
    # in steelmaking (BIR, World Steel Recycling in Figures 2021-2025) and
    # 93.7 Mt of ferrous scrap imports in 2025 (worldsteel 2026).  None is
    # absorbable demand for asteroid iron (General_Research rc-941).
    "iron":           1.3e12,     # world pig-iron production, 1,300 Mt 2025e (USGS MCS 2026)
    # The rows v1.11.0 added, each USGS MCS 2026 world production for 2025e,
    # the latest annual estimate (data contract 1.24.0; until then MCS 2025's
    # figure for 2024, General_Research rc-528, rc-530 to rc-533, rc-541),
    # except germanium, which no USGS edition totals.
    # Germanium's 140 t names no source, year or boundary.  MCS 2025 and 2026
    # publish no world total ("global production data were limited", MCS
    # 2026, p. 96); World Mining Data 2026, p. 121, totals 150 t for 2024,
    # partly estimated, 140 t of it China.  A scenario, kept for want of a
    # like-for-like figure (General_Research rc-542).
    "germanium":      1.4e5,      # ~140 t, scenario (no USGS world total)
    # Rhenium: primary, recovered with Cu and Mo; footnote 7 excludes
    # secondary rhenium (MCS 2026, p. 157; 79,800 kg for 2024).
    "rhenium":        8.1e4,      # 81,000 kg mined, 2025e; was 62 t
    # Gallium: primary LOW-purity production (MCS 2026, p. 83; 848 t for
    # 2024), not high-purity refinery output or capacity.
    "gallium":        9.0e5,      # 900 t primary low-purity, 2025e; was 760 t
    # Tungsten: mine production, tungsten content (MCS 2026, p. 201; 82,000 t
    # for 2024).
    "tungsten":       8.5e7,      # 85,000 t W, 2025e; was 81,000 t
    # Molybdenum: USGS MCS 2026, Molybdenum, printed p. 131, world mine
    # production 260,000 t for 2025e (it revises 2024 to 256,000 t, from MCS
    # 2025's 260,000).  Mine output is a scale proxy for the market, not a
    # sales figure (General_Research rc-869).  Both it and the price are in
    # CONTAINED Mo; first use was ~304,700 t of Mo in 2025 (IMOA 2026), a
    # throughput comparator (rc-1055).
    "molybdenum":     2.6e8,      # ~260,000 t mined, 2025e (USGS MCS 2026)
    # Titanium: world SPONGE production (MCS 2026, p. 197; 380,000 t for
    # 2024).  The table's footnote excludes 2024's domestic sponge production
    # in Utah; the 2025e U.S. row is zero.
    "titanium":       3.7e8,      # 370,000 t sponge, 2025e; was 320,000 t
    # Chromium: chromite ore mined, GROSS weight (MCS 2026, p. 66, footnote
    # 12; 49.6 Mt for 2024), the market it trades in.  Not contained Cr: the
    # row prices chromium METAL and the cap counts each kg of ORE as a kg of
    # it.  Chromite is at most 46.5% Cr (ideal FeCr2O4; Tharisa's
    # metallurgical product is 40-42% Cr2O3), so as a metal market the cap
    # is at least twice too large; it is kept as an ore-scale proxy, which
    # no Earth-surface cargo is expected to reach (General_Research rc-892).
    "chromium":       5.1e10,     # 51 Mt chromite ore, 2025e; was 47 Mt
    # Elemental P4 has no USGS series (MCS reports phosphate-rock mine output).
    # JRC EUR 30704 EN, sec. 7.2, p. 31, says world P4 production "is not
    # known" and estimates 900-1,200 kt/yr; 1 Mt is an approximate scenario
    # inside that (General_Research rc-529).
    "phosphorus":     1.0e9,      # ~1 Mt elemental P4 (phosphate rock is 240 Mt)
    # Sulfur is not this group's MCS 2025 figure (85 Mt for 2024).  MCS 2026
    # revises 2024 to 83.9 Mt and estimates 84.0 Mt for 2025 (Sulfur, p. 2);
    # 83 Mt is a rounded figure whose edition is not recorded, about 1% under
    # both, and is kept (General_Research rc-527).
    "sulfur":         8.3e10,     # ~83 Mt
    # Ammonia: world PLANT production, 160 Mt of NITROGEN for 2025e (MCS 2026,
    # Nitrogen, p. 136; 156 Mt N for 2024, revised from MCS 2025's 150),
    # converted to NH3 product mass, because the row prices and caps kg of
    # NH3: x 17.0305 / 14.007 (NIST NH3 molecular weight, CIAAW N) = 194.5 Mt
    # of NH3.  A proxy for what the market could absorb, not sales (data
    # contract 1.25.0; General_Research rc-902).  Until 1.25.0 the kg of N
    # stood as kg of NH3, 18% short.
    "ammonia":        1.6e11 * _NH3_PER_N,   # 194.5 Mt NH3, 2025e
    # ~230 Mt/yr of CO2 USED, all physical uses (IEA, Putting CO2 to Use,
    # 2019, p. 3, after IHS Markit 2018), mostly enhanced oil recovery and
    # on-site urea.  Not merchant sales, which run about 30 Mt/yr (S&P Global
    # Commodity Insights, 2025, p. 7): the ceiling is total use, by owner
    # decision (General_Research rc-526).
    "carbon dioxide": 2.3e11,
    # Effectively unlimited on Earth.  These are SENTINELS, not market
    # estimates (General_Research rc-824, rc-929, rc-930): 1.0e15 is
    # _UNLIMITED_MARKET_KG, the value every unlisted row also gets (the bulk
    # silicates, plagioclase, carbonates and the other rock rows; rc-1015,
    # rc-1024), and economicspace expects no Earth-surface ceiling to bind.
    # 1.0e12 for carbon and organics is a scenario too: natural graphite mine
    # output was ~1.8 Mt in 2025e (USGS MCS 2026, pp. 92-93), 1/556 of it, and
    # no series measures organics.  A finite water market would need a buyer,
    # measure and year; world water withdrawals are not absorbable sales.
    "water":          1.0e15,
    "carbon":         1.0e12,
    "silicates":      1.0e15,
    "organics":       1.0e12,
    **{e.name: e.world_kg_per_yr for e in _rock.LIGHT},    # data contract 1.26.0
}
_UNLIMITED_MARKET_KG = 1.0e15

# What a theoretical in-space base can actually ABSORB per year, all
# commodities competing for the same import budget.
#
# JUDGEMENT, not measurement; no such market exists.  Anchored to
# publicly discussed architectures: a Starship-class refuelling campaign needs
# on the order of 1,000 t of propellant in LEO per Mars departure; an
# Artemis-scale NRHO depot is a fraction of that; surface bases are smaller
# again and would supply much of their own water locally from regolith or ice.
#
# This is what stops a single mission "selling" 40 tonnes of water to a Mars
# outpost at full launch-cost-avoided.  A base that imports 20 t/yr does not
# pay the same price for the 400th tonne as for the first.
IN_SPACE_ANNUAL_DEMAND_KG: Dict[str, float] = {
    # Judgement: a few Starship-class departures' worth a year.  For scale,
    # NASA's DSEV Mars concept flies 39 tankers of 90 t per mission and four
    # departures in 2028-2037, 1,404 t/yr annualised (Howard 2021, NTRS
    # 20210021084, pp. 4 and 13), 2.8x this: one architecture's modelled
    # capacity, not a market (General_Research rc-381).  No source is
    # recorded for the 500 t, nor for the ~1,000 t per departure in the block
    # comment above: both are scenario scale.
    "leo":           500_000.0,
    # v1.9.0.  The only row here anchored on hardware that EXISTS: active
    # geostationary satellites at roughly 70 kg/yr of station-keeping
    # propellant each.  v1.13.0 recounts them: 613 active payloads in the
    # operational band (McDowell, GCAT "Space Activities in 2025", Table 22,
    # Jan 2026) where 1.9.0 had ~550, at the 72.7 kg/yr per satellite that
    # 40,000 / 550 implied.  That makes it the smallest market of any orbit in
    # the table (Mars' surface is smaller), which is the point of having
    # it: `earth_surface` is the destination where saturation is numerically
    # inert and 100% of rows run to the fleet ceiling, and nothing anchored
    # the other end.  The count depends on catalog and rule, and 613 is kept
    # as dated: in Nov 2026 CelesTrak's active payloads whose whole orbit lies
    # within GEO +/-300 km number 585 (602 by mean altitude), and GCAT's
    # current catalogue gives 524 by the same envelope (General_Research
    # rc-290, R365-R367).  No rule is chosen yet, so neither replaces it.
    "geo":            44_600.0,
    # v1.16.0.  Anchored on what is LAUNCHED into GTO rather than on what sits
    # there, because nothing stays: 34 launches to GTO in 2025 (McDowell,
    # "Space Activities in 2025", Table 14(e)), each carrying a chemically
    # propelled comsat of ~6 t (Toson et al., D-Orbit, IAC-16-C4.6), whose
    # apogee propellant is 40-50% of the mass injected into GTO (Byers, NASA
    # TM-103174).  At the low end of that band, 34 x 6,000 x 0.40 = 81,600
    # kg/yr: propellant a depot could hand over instead of it being launched.
    # The low end because all-electric buses carry far less and the table runs
    # conservative.  Deeper than GEO's row, which counts station-keeping on the
    # standing fleet; this counts one orbit raise per new satellite.
    # An IDEALISED scenario (General_Research rc-393): the three sources are
    # not shown to describe the same satellites, i.e. that every GTO launch
    # carried one ~6 t chemical platform.  No cohort-level figure replaces it.
    "gto":            81_600.0,
    # Anchors for when these two are revisited, not a re-pin: Kornuta et al.
    # 2019 (Commercial Lunar Propellant Architecture) put near-term demand for
    # lunar-derived propellant at 450 t/yr, ~4.5x the cislunar row, with 100
    # t/yr in its Moon-only scenario and ~1,640 t/yr from all customers; the
    # DARPA LunA-10 rail-network study (Northrop Grumman 2024) projects
    # 500-2,500 t/yr under a Starship price ladder.  Both are forecasts of a
    # market that does not yet exist, so the rows stay judgement.
    "cislunar":      100_000.0,
    "lunar_surface":  50_000.0,
    # v1.8.0.  LARGER than the surface base it serves, which is the one row of
    # this table that does not fall off with distance.  A Mars-orbit depot is
    # transport infrastructure rather than a settlement: what it holds is the
    # propellant for descent, ascent and the trans-Earth stage, and in DRA 5.0
    # that is tens of tonnes per opportunity against a base's consumables.
    # 60 t/yr is ~128 t per 2.14-year synodic period, roughly one crewed
    # mission's in-space propellant, and still well under cislunar's 100 t.
    # A conservative one-mission scenario: NASA's notional scale is "100s
    # metric tons per year for human Mars transportation" (Sanders &
    # Kleinhenz 2024, NTRS 20240002713, p. 3), an unfunded vision, not a
    # depot forecast (General_Research rc-391).
    "mars_orbit":     60_000.0,
    # The same slide's "10's of metric tons of commodities per year for
    # initial commercial usage" is the order-of-magnitude anchor; 20 t/yr
    # stays judgement, since NASA forecasts no Mars-surface demand (rc-392).
    "mars_surface":   20_000.0,
}

# v1.16.0: asserted rather than defaulted.  `annual_market_kg` treats a
# destination missing from the table above as TERRESTRIAL, i.e. unbounded,
# which is right for earth_surface and silently wrong for anything in space: a
# new destination that forgot its row would sell every kilogram at full price.
# The same defect shape calc 1.19.2 fixed for launch windows, closed the same
# way: the destination table names its members, and this row must cover them.
_NO_CEILING = sorted(k for k, d in DELIVERY_DESTINATIONS.items()
                     if d["usd_per_kg"] > 0.0 and k not in IN_SPACE_ANNUAL_DEMAND_KG)
assert not _NO_CEILING, (
    "in-space destinations with no IN_SPACE_ANNUAL_DEMAND_KG row: %s" % _NO_CEILING)
del _NO_CEILING


# ─── WHAT THE BUDGET IS SPENT ON  (v1.7.0) ───────────────────────────────────
# The comment above has said "all commodities competing for the same import
# budget" since v1.5.0, but the code handed EVERY commodity the full budget
# independently, so a Mars base that imports 20 t/yr would take 20 t of water
# AND 20 t of platinum AND 20 t of olivine.  That mattered little while the
# precious metals had zero in-space utility everywhere; it stopped being
# harmless the moment v1.7.0 gave them a non-zero utility at a settlement.
#
# Each commodity now gets a SHARE of the destination's annual import mass.
# Shares are per CLASS, and every commodity in a class can absorb the whole
# class share, because within a class they are substitutes; a base wanting
# shielding mass does not care whether it arrives as olivine or pyroxene.
# The four bulk classes partition the budget; the trace slice is additive and
# negligible.
#
# JUDGEMENT, like everything else in this block.  Anchored on what a
# propellant-and-construction outpost actually consumes by mass: propellant
# dominates, structure is next, shielding is bulky but occasional, and
# catalysts are measured in kilograms.
# No source apportions an import budget by class.  Kornuta et al. (2019) give
# lunar propellant demand of 450-1,640 t/yr, and LunA-10 500-2,500 t/yr of
# propellant transport plus 100 t of one-time construction (Northrop Grumman
# 2024, p. 5); neither splits the rest.  The shares are allocation scenarios
# (General_Research rc-432).
_DEMAND_SHARE_BY_CLASS: Dict[str, float] = {
    "propellant":  0.55,   # water; refuelling is most of any depot's tonnage
    "structural":  0.25,   # metals: pressure vessels, trusses, wire, motors
    "shielding":   0.15,   # bulk silicate: GCR/SPE mass, sintering feedstock
    "chemical":    0.05,   # carbon and organics: composites, agriculture
    "trace":       0.0005, # PGMs and Au/Ag: catalysis and contacts, kg-scale
}

# ─── THE ALLOCATIONS ARE NOT ORDERS  (data contract 1.25.0) ──────────────────
# Every in-space allocation (destination budget x class share) and every
# utility factor is a scenario.  No buyer, contract or purchase cadence stands
# behind any of them, and each keeps its value until one does.  What the
# record shows, by destination, and what a buyer case would have to specify
# first (General_Research rc-977, rc-980, rc-1010, rc-1027 to rc-1040,
# rc-1048, rc-1062 to rc-1077, rc-1079 to rc-1082, rc-1085, rc-1088 to
# rc-1092, rc-1099, rc-1101 to rc-1104):
#
# LEO.  Water is flown as use and interface: Orbit Fab's Furphy tanker moved
#   its three-gallon load between tanks on ISS (ISS National Lab, 2023), and
#   Vigoride-5 raised its orbit on distilled water (Momentus, 2023).  A water
#   buyer case names eligible buyers, grade, refillable tanks and orbit, and
#   keeps life-support water apart from propellant.  Ammonia flies as ISS
#   external coolant, 272 kg a loop (JSC-18073, p. 3): fills and
#   replacements would be orders of their own.  ESA's ISS metal printer ran
#   316L stainless wire, four specimens under 1 kg (ESA 2022, 2024), so
#   nickel-iron needs a feed conversion and acceptance this does not model.
#   Basalt-fabric MMOD shields (Cline et al. 2025) are a test, with no feed,
#   yield or panel orders.  ISS's Sabatier runs on crew CO2 and vents the
#   rest (Barta et al. 2015): captive feed, no external intake.  Its
#   trace-contaminant oxidizer holds ~1 kg of 0.5 wt% Pd catalyst, ~5 g Pd a
#   bed (Perry et al. 2006); palladium stays at 0.00.
# GEO and GTO.  GEO's 44.6 t is gross station-keeping scale, and its 24.5 t
#   propellant slice is not externally serviceable demand.  The offers on
#   record are xenon (up to 1,000 kg, Astroscale LEXI) and hydrazine (up to
#   100 kg for $20M; a planned 50 kg Kamino demonstration) from Orbit Fab,
#   whose RAFTI lists Type I deionised water as compatible media; MEV serves
#   with its own fuel.  None gives a water buyer count or annual purchase.
#   As a sensitivity, a one-year offer of 1,000 kg of water sells all of it
#   into the published allocation, and 245.3 kg if only 1% of it is
#   compatible, at the same price; bulk water is not a delivered refuelling
#   service, which these offers price.
#   GTO's 81.6 t is apogee propellant used as an all-class budget, and the
#   vehicles it counts do not burn water or ammonia: INSAT's apogee system is
#   MON-3/MMH (ISRO LPSC), 115 West B and Thuraya-4 raised orbit
#   electrically (Eutelsat 2015, Space42 2025), so the shared water/ammonia
#   pool there is a sensitivity.  "GTO" is one standard orbit; real
#   injections differ (MTG-S1 300 x 65,000 km at 21 deg, MTG-I1 ~250 x
#   36,000 km at 6 deg, EUMETSAT 2025), and a depot's reach needs its own
#   orbit, timing and shuttle cost.
# Cislunar.  The NRHO depot is hypothetical: the 2020 Gateway logistics award
#   guaranteed two missions a provider and no commodity offtake, and NASA
#   OIG's ML-26-002 (June 2026) describes a shift from Gateway staging toward
#   surface infrastructure.  55 t of water is 42.8 t of 6:1 hydrolox plus
#   12.2 t of surplus oxygen at spacecost's 9/7 kg of water per kg, and PEM
#   and solid-oxide electrolysers want different feedwater (Paz 2023): no
#   buyer has said whether it takes conditioned water or propellant.  The
#   nickel-iron row assumes raw Fe-Ni alloy delivered as feedstock, standing
#   in for launched structural metal of equal mass, with no orbital forming
#   or acceptance step; HALO's primary structure was built on Earth (NASA
#   2025), and LunA-10's 100 t is one-time construction.  Orion's measured 2.14x cabin-to-shelter dose
#   ratio (George et al. 2024) is vehicle shielding, not a depot purchase.
# Lunar surface.  7.5 t of silicate shielding covers 10 or 5 m2 at RP-1257's
#   75 or 150 g/cm2 by mass alone, against local regolith; PAVER's laser-
#   melted simulant (Gines-Palomares et al. 2023) is the paving comparator.
#   Neither silicates nor ilmenite is credited with oxygen: LR-1 took 2.3 wt%
#   O2 from 25 kg of simulant (Toro Medina et al. 2026), LEIA asks for 10 t/yr
#   scalability, basalt 70035 gave 2.93-4.61 wt% (Gibson et al. 1994), and
#   liquefaction and storage come after (CryoFILL, Johnson et al. 2023, 2025)
#   - a separate product, and one feed is never both rock and oxygen.  A wet
#   ilmenite route dissolved 23.7% of the Fe with no deposit yield (Wajima
#   2026).  Local aluminium is a supply scenario, not modelled: wire from
#   stock 99.9% alumina (Walls et al. 2026; leach yields to 44%, Ortega et
#   al. 2025), mixed alloys from highland electrolysis (Schild et al. 2025;
#   ~52 kWh/kg O2 in vacuum, Meier et al. 2025), MELT-CR's goal (Henry et al.
#   2024); hibonite stays bulk rock.  Carbothermal reactors recycle carbon
#   (Haggerty et al. 2025), so carbon demand is make-up loss: 2.5 t/yr at a
#   1% loss means 250 t circulating.  Grid studies cable in copper (Thomas et
#   al. 2023) or aluminium (Barth & Pike 2022); no conductor buyer.  Crops
#   take soluble P (KH2PO4, NASA TM-111678), and 2.5 t of merrillite is ~505
#   kg P before losses; schreibersite corrodes to 71% orthophosphate, 23%
#   phosphite (Gull et al. 2022), so its P value is a contained-P proxy.
#   Sulfur concrete at 30 wt% S (Katzer & Kobaka 2024) turns 2.5 t/yr into
#   ~3.4 m3, and whether a customer takes raw sulfide or recovered S is not
#   said.  LCROSS's 5.6 +/- 2.9 wt% at Cabeus (Colaprete et al. 2010) and
#   exposed ice in ~3.5% of cold traps (Li et al. 2018) are site
#   observations, not plant output.  NASA's two-crew 14-day case takes 17.1
#   kg of N2 gas and no ammonia (Lynch et al. 2023).  A 2 kW regenerative
#   fuel-cell prototype went to NASA Glenn (Infinity 2026), development, not
#   an in-situ platinum order.  Oxygen has no row: crew use 0.82 kg a person-
#   day plus 8.2 kg contingency a habitat (Chen & Sweterlitsch 2022) is a
#   life-support end use apart from oxidiser.  Helium-3 has no row anywhere:
#   Bluefors' up-to-10,000 L/yr Interlune agreement (2025) gives no price or
#   reference conditions, and Itokawa's grains show solar helium, not a grade
#   (Nagao et al. 2011).
# Mars orbit.  33 t of water is a third of one 100 t architecture batch for 78
#   t of hydrolox (Palaszewski 2021); Phobos's and Deimos's metal-OH band
#   (Fraeman et al. 2014) is not a reserve.  The transit-habitat trade builds
#   in Al-Li and assembles at Gateway (Ziglar & Elsperman 2024): no Mars-
#   orbit structure purchase.
# Mars surface.  NASA's Compass plant makes 300 t of LOX/CH4 in 20 months on a
#   150 t water stock, trading Earth delivery against ice and soil (Oleson et
#   al. 2024); 11 t/yr is ~12% of its 90 t/yr equivalent, not a schedule.  Its
#   4.6 kg/h of CH4 burns atmospheric CO2, which 1 t of imported CO2 would
#   feed for 79 h: imports are a contingent supplement.  A Mars mission needs
#   119-4,620 kg of N2 (ICES-2026-238), at most 5,617 kg of NH3 at ideal
#   conversion, and water and ammonia share one propellant key.  Ammonia is
#   feedstock for generated, purified N2 (1.216 kg NH3 per kg N2 at best; the
#   separator, NASA-CR-137484); local N2 is 2.59% of the air, 59.85 kg of
#   intake per kg at full capture, and arrives mixed with argon (Inglezakis
#   2026), so 0.30 is a scenario pending a cost comparison.  3 t of shielding
#   is 15 m2 at HIDH's 20 g/cm2; compacted Mars-1a reaches 30-50 MPa (Chow et
#   al. 2017).  1 t of sulfur binds a 50/50 sulfur concrete (Wan et al.
#   2016); Curiosity found elemental S at Convict Lake, in no stated quantity
#   (NASA 2024).  MGS-1 reduces to Fe and Fe-Si (Nababan et al. 2025), and no
#   plant is shown to undercut imports.  Heat Shield Rock is 7 wt% Ni
#   (Schroder et al. 2008) at 50-60 kg (Chappelow & Golombek 2010), 3.5-4.2 kg
#   of Ni: a find, not an ore.  MOXIE's nickel-ceramic cathode (Hoffman et al.
#   2023) and a 27.89 g Ni-catalyst bench charge (Franco et al. 2019) are
#   uses, not markets.  Oxygen sells for next to nothing: MOXIE made 122 g in
#   16 runs, up to 12 g/h (NASA 2023), and a human mission would make its ~31 t
#   of ascent oxygen locally (Hoffman et al. 2022).

_COMMODITY_CLASS: Dict[str, str] = {
    "water":           "propellant",
    "iron":            "structural", "nickel":       "structural",
    "cobalt":          "structural", "copper":       "structural",
    "nickel-iron":     "structural", "awaruite":     "structural",
    "magnetite":       "structural", "troilite":     "structural",
    "olivine":         "shielding",  "pyroxene":     "shielding",
    "orthopyroxene":   "shielding",  "enstatite":    "shielding",
    "plagioclase":     "shielding",  "spinel":       "shielding",
    "phyllosilicates": "shielding",  "oxides":       "shielding",
    "silicates":       "shielding",
    "carbon":          "chemical",   "organics":     "chemical",
    "platinum":        "trace",      "palladium":    "trace",
    "rhodium":         "trace",      "ruthenium":    "trace",
    "iridium":         "trace",      "osmium":       "trace",
    "gold":            "trace",      "silver":       "trace",
    # v1.7.1: the PGM ORE MINERALS, which were missing.  They are the same
    # metals as the eight rows above; sperrylite is PtAs2, laurite is RuS2,
    # native-pgm is the alloy, so "trace" is the only class they can be in.
    # Absent, they fell through the `.get(..., "shielding")` default below and
    # would have been handed **0.15 of a depot's entire import budget** rather
    # than 0.0005: 75,000 kg/yr at LEO against 250, a factor of 300.
    "sperrylite":      "trace",      "laurite":      "trace",
    "native-pgm":      "trace",
    # v1.11.0.  Asserted below, so a row added without a class fails at import.
    "chromium":        "structural", "titanium":     "structural",
    "schreibersite":   "structural", "chromite":     "structural",
    "ilmenite":        "structural",
    "ammonia":         "propellant",
    "carbon dioxide":  "chemical",   "carbonates":   "chemical",
    "sulfur":          "chemical",   "phosphorus":   "chemical",
    "gallium":         "trace",      "germanium":    "trace",
    "rhenium":         "trace",      "tungsten":     "trace",
    "molybdenum":      "trace",
    # v1.12.0, each in the class of the row it resolves or the ore it is.
    "kamacite":        "structural", "taenite":      "structural",
    "tetrataenite":    "structural", "cohenite":     "structural",
    "pyrrhotite":      "structural", "pentlandite":  "structural",
    "niningerite":     "structural", "daubreelite":  "structural",
    "oldhamite":       "chemical",   "merrillite":   "chemical",
    "chlorapatite":    "chemical",   "perovskite":   "structural",
    "hibonite":        "shielding",
    **{e.name: e.market for e in _rock.LIGHT},              # data contract 1.26.0
}

# The bulk classes must partition the budget, or the "one import budget"
# framing is a fiction again.  Asserted rather than commented, because the
# failure mode this replaces was exactly a comment that outlived its code.
assert abs(sum(v for k, v in _DEMAND_SHARE_BY_CLASS.items() if k != "trace")
           - 1.0) < 1e-9, "bulk demand shares must sum to 1.0"


def annual_market_kg(
    name: str, destination: str, route: Optional[str] = None,
) -> float:
    """Annual absorbable quantity for `name` at `destination`, in kg/yr.

    `route` is the value_route from in_space_price_usd_per_kg.  It matters
    because THE MARKET THAT SATURATES IS THE ONE YOU ACTUALLY SELL INTO.  A
    commodity with no in-space demand is flown down and sold on Earth, so it
    is bounded by terrestrial annual production, not by a depot's import
    budget; before v1.7.0 platinum at LEO was capped at the depot's 500 t/yr
    when the real constraint is the world's 180 t/yr.

    Passing route=None keeps the in-space ceiling, which is what a caller with
    no routing information should assume at an in-space destination.
    """
    dest = str(destination or "").strip().lower()
    name = _rock.sold_as(name)
    terrestrial = ANNUAL_WORLD_PRODUCTION_KG.get(str(name), _UNLIMITED_MARKET_KG)
    if dest not in IN_SPACE_ANNUAL_DEMAND_KG:
        return terrestrial
    if route == "shipped to Earth":
        return terrestrial
    share = _DEMAND_SHARE_BY_CLASS.get(
        _COMMODITY_CLASS.get(str(name), "shielding"), _DEMAND_SHARE_BY_CLASS["trace"]
    )
    return IN_SPACE_ANNUAL_DEMAND_KG[dest] * share


def market_id(
    name: str, destination: str, route: Optional[str] = None,
) -> str:
    """The market `name` sells into, which is what a ceiling belongs to.

    `annual_market_kg` gives every commodity of a demand class that class's
    whole share of one import budget, so each row carries the SAME allowance
    and the rows of a class are substitutes drawing on it.  This names the
    allowance; two rows with one id spend one ceiling.

    Shipped to Earth, or sold at Earth, a commodity has its own world market, so
    the id is its name.  Two ceilings that merely match are not one market.
    """
    dest = str(destination or "").strip().lower()
    name = _rock.sold_as(name)
    if dest not in IN_SPACE_ANNUAL_DEMAND_KG or route == "shipped to Earth":
        return str(name)
    return "in-space " + _COMMODITY_CLASS.get(str(name), "shielding")


# ─── IN-SPACE MANUFACTURING  (v1.6.0) ────────────────────────────────────────
# Raw asteroid metal is not a pressure vessel.  Until now the gap between
# "kilogram of Fe-Ni at a depot" and "kilogram of usable structure" was hidden
# inside the 0.70 utility factor, which meant the refining and forming plant
# was assumed into existence and never costed.  It is now explicit and
# derived, so the utility factor means only what it says: how good a
# substitute the finished article is for one launched from Earth.
#
# Two costs, both from Module 3 rates:
#
#   ENERGY   kWh per kg of feedstock, times the capital cost of a Watt in
#            space.  A $800/W-EOL solar train delivering power for 15 years
#            supplies 15 × 8,766 = 131,490 Wh per installed Watt, so energy
#            costs $800 / 131,490 = $0.0061/Wh ≈ $6.08/kWh, roughly 100×
#            terrestrial industrial power, which is the whole reason in-space
#            processing is not obviously free.
#            The 15 years are at full rated output with no outage or
#            degradation, a scenario: at an availability f the energy cost
#            scales as 1/f, so f = 0.8 gives ~$7.60/kWh (General_Research
#            rc-482).
#
#   PLANT    $300k/kg of deep-space hardware, at 100 kg/yr of throughput per
#            kg of plant over a 15-year life ⇒ 1,500 kg processed per kg of
#            plant ⇒ $300,000 / 1,500 = $200 per kg processed.
_INSPACE_POWER_USD_PER_W        = 800.0     # Module 3 "Power system (solar + battery)"
_INSPACE_PLANT_LIFE_YR          = 15.0
_INSPACE_PLANT_USD_PER_KG       = 300_000.0 # Module 3 "Mining payload recurring cost"
_INSPACE_PLANT_THROUGHPUT_KG_YR = 100.0     # Module 3 "In-space processing plant throughput"

# Energy to turn raw feedstock into something usable, kWh per kg.
#   water       filtration and phase change only; already nearly a product
#   metals      reduction + melting + forming.  Terrestrial electric-arc /
#               direct-reduction steelmaking runs 4-5 kWh/kg; electrowinning
#               iron is similar.  No carbothermic shortcut in space.  One
#               comparator: hydrogen direct reduction, 3.48 kWh/kg of liquid
#               steel, most of it the electrolyser (Vogl, Ahman & Nilsson
#               2018, J. Clean. Prod. 203, 736).  Different feed and product,
#               so 5.0 stays an engineering allowance (General_Research
#               rc-366).
#   silicates   sintering for shielding blocks or print feedstock.  1.0 is a
#               LOW-ENERGY SCENARIO: microwave-sintering lunar simulants into
#               construction material took 69-98 MJ/kg, 19-27 kWh/kg (Liu et
#               al. 2025, J. Eur. Ceram. Soc. 45, 117047), 19-27x this.  Not
#               the same route or product, so it is a comparator (rc-390).
#   carbon      pyrolysis / compounding
#   carbon, organics  2.0 each, an engineering scenario with no source;
#               organics has no stated route (rc-437)
#   water       0.5 is purification only, freeze distillation and
#               filtration, not extraction or electrolysis.  Paz 2023 (NTRS
#               20230005189) sets that boundary but gives no energy, so 0.5
#               is an engineering scenario (rc-434)
IN_SPACE_PROCESSING_KWH_PER_KG: Dict[str, float] = {
    "water":            0.5,
    "iron":             5.0,  "nickel":     5.0,  "cobalt": 5.0,  "copper": 5.0,
    "nickel-iron":      5.0,  "awaruite":   5.0,
    "magnetite":        7.0,  # oxide, reduction first
    "troilite":         4.0,
    "olivine":          1.0, "pyroxene":       1.0, "orthopyroxene": 1.0,
    "enstatite":        1.0, "plagioclase":    1.0, "spinel":        1.0,
    "phyllosilicates":  1.0, "oxides":         1.0, "silicates":     1.0,
    "carbon":           2.0,
    "organics":         2.0,
    # v1.11.0.  Order-of-magnitude process energies, as the rows above are:
    #   ammonia, CO2       fractional distillation of the ice, like water
    #   sulfur             melting and filtering
    #   carbonates         calcination: ~0.5 kWh/kg of CaCO3 is the reaction's
#                      theoretical minimum (3.18 GJ/t CaO, McMillan et al.
#                      2016, NREL/TP-6A50-66763, p. 162), not a kiln's use,
#                      which is 3.6-7.5 MJ/kg of lime in heat plus 10-45
#                      kWh/t of electricity (Table N-1).  1.0 is an
#                      engineering scenario (General_Research rc-395)
#   phosphorus         elemental P4; the electric-furnace route from
#                      phosphate rock uses up to 14 kWh/kg P4 (Matos et al.
#                      2021, JRC EUR 30704 EN, p. 30).  8.0 is an engineering
#                      scenario with no like-boundary source (rc-394)
    #   schreibersite      as the alloy it is, plus leaching out the P
    #   chromite/ilmenite  oxide reduction, as magnetite
    #   chromium           aluminothermic / electrolytic reduction
    #   titanium           FFC-Cambridge electrolysis; Kroll runs 30-50.  FFC
#                      measured 21.5 kWh/kg Ti (optimised porous TiO2) and
#                      ~17 with an inert anode (Hu et al. 2018, JOM 70, 129,
#                      pp. 133-135): extraction only, so 20 is an allowance
#                      for the whole route (General_Research rc-389)
    # Each value in this block and the v1.12.0 one is an engineering
    # scenario per kg of raw feed, with no route calculation:
    #   ammonia, CO2   the water analogy; nothing measures either (rc-439)
    #   sulfur         Li et al. 2014 distil zinc-leach residue at 0.59
    #                  kWh/kg residue, 1.24 per kg of sulfur: another feed
    #                  and denominator (rc-442)
    #   schreibersite  Gull, Feng & Pasek 2022 corrode it in water and
    #                  report no energy (rc-443)
    #   chromite, ilmenite  NASA-CR-171982 reduces ilmenite with ~51 MWh
    #                  for 10 t of O2 from 662 t of mare feed, an oxygen
    #                  product (rc-440)
    #   chromium       18.5 kWh/kg Cr is electrolysis alone, after
    #                  ferrochrome (USGS OFR 2011-1253, Table 19) (rc-441)
    "ammonia":          0.5,
    "carbon dioxide":   0.5,
    "sulfur":           1.0,
    "carbonates":       1.0,
    "phosphorus":       8.0,
    "schreibersite":    6.0,
    "chromite":         7.0,
    "ilmenite":         7.0,
    "chromium":        10.0,
    "titanium":        20.0,
    # v1.12.0.  The alloys as nickel-iron; the sulfides, oldhamite included,
    # as troilite (roasting frees the sulfur, and the metal then pays its
    # own); the phosphates and hibonite as rock, by grinding (the P then pays
    # phosphorus's 8.0 when it is taken apart); perovskite as the Ti ores.
    # Transfers, not derivations: one troilite rate across six sulfides
    # (rc-438); perovskite at the Ti ores' 7.0 (rc-440); cohenite, a
    # carbide, at nickel-iron's 5.0 with no carbon or product boundary, where
    # Vogl's 3.48 kWh/kg is liquid steel (rc-452); the phosphates and
    # hibonite at 1.0, against 0.01-0.03 kWh/kg for terrestrial phosphate
    # rock grinding (USGS OFR 2011-1253, Table 35), which says nothing of
    # hibonite (rc-453).
    "kamacite":         5.0, "taenite":      5.0, "tetrataenite": 5.0,
    "cohenite":         5.0,
    "pyrrhotite":       4.0, "pentlandite":  4.0, "niningerite":  4.0,
    "daubreelite":      4.0, "oldhamite":    4.0,
    "merrillite":       1.0, "chlorapatite": 1.0, "hibonite":     1.0,
    "perovskite":       7.0,
    # data contract 1.26.0: an element out of rock, by the plant in `rock`.
    **{e.name: _rock.PLANT_KWH_PER_KG for e in _rock.LIGHT},
}
# Kilograms a year for each kilogram of plant, where it is not the refinery's
# _INSPACE_PLANT_THROUGHPUT_KG_YR.
IN_SPACE_PLANT_KG_PER_YR: Dict[str, float] = {
    e.name: _rock.PLANT_KG_PER_YR_PER_KG for e in _rock.LIGHT}


def in_space_energy_usd_per_kwh() -> float:
    """Capital cost of a kilowatt-hour delivered in deep space."""
    wh_per_installed_w = _INSPACE_PLANT_LIFE_YR * 365.25 * 24.0
    return _INSPACE_POWER_USD_PER_W / wh_per_installed_w * 1000.0


def in_space_processing_cost_usd_per_kg(name: str) -> float:
    """Cost of refining 1 kg of raw feedstock into a usable in-space product.

    Energy at the in-space capital rate, plus the amortised refinery.  Zero
    for anything with no listed process; the caller then treats it as sold
    as-is, which is the conservative reading.
    """
    name = _rock.sold_as(name)
    kwh = IN_SPACE_PROCESSING_KWH_PER_KG.get(name)
    if kwh is None:
        return 0.0
    energy = kwh * in_space_energy_usd_per_kwh()
    rate   = IN_SPACE_PLANT_KG_PER_YR.get(name, _INSPACE_PLANT_THROUGHPUT_KG_YR)
    plant  = _INSPACE_PLANT_USD_PER_KG / (rate * _INSPACE_PLANT_LIFE_YR)
    return energy + plant


def value_for_destination(destination: str) -> dict:
    """Look up the delivered-value basis for a delivery destination.

    An unknown destination raises ValueError naming the valid ones.  It used
    to warn and price at earth_surface, so a typo produced a full catalog of
    plausible prices for a destination nobody asked for.
    """
    key = str(destination or "").strip().lower()
    if key not in DELIVERY_DESTINATIONS:
        raise ValueError(f"Unknown delivery_destination {destination!r}.  "
                         f"Valid: {', '.join(sorted(DELIVERY_DESTINATIONS))}")
    return DELIVERY_DESTINATIONS[key]


def in_space_price_usd_per_kg(
    name: str, destination: str, terrestrial_usd_per_kg: Optional[float],
) -> Optional[Tuple[float, str]]:
    """Value of 1 kg of `name` sitting at `destination`, and how it is realised.

    Returns (usd_per_kg, route), or None at earth_surface, where the
    terrestrial price already stands.

    A kilogram at a depot has two possible fates, and it is worth the better
    of them:

      USE IT IN SPACE.  Worth what an equivalent kilogram delivered from Earth
        would have cost: its purchase price PLUS the launch bill.  Note the
        PLUS, v1.3.0 replaced the terrestrial price with the launch cost,
        which quietly threw the material itself away.  Scaled by
        `in_space_utility`, which is how good a substitute it actually is for
        the launched article.  Only available where demand exists (utility>0).

      SHIP IT DOWN.  Worth the terrestrial price less the cost of the onward
        leg to the surface.  Always available, and it is what puts a real,
        non-zero number on platinum at a depot: nobody in orbit wants
        platinum, but it is still platinum.

    Floored at zero, material too cheap to be worth the freight is worth
    nothing, not a negative.
    """
    dest = value_for_destination(destination)
    if dest["dv_above_leo_m_s"] is None or dest["usd_per_kg"] <= 0.0:
        return None                                   # earth_surface

    terrestrial = float(terrestrial_usd_per_kg or 0.0)
    utility     = in_space_utility(name, destination)

    # v1.6.0: selling into the in-space market means delivering a usable
    # product, not raw rock, so the refinery comes out of the price.
    use_in_space = (terrestrial + utility * dest["usd_per_kg"]
                    - in_space_processing_cost_usd_per_kg(name)
                    if utility > 0 else None)
    ship_to_earth = terrestrial - downleg_cost_usd_per_kg(destination)

    if use_in_space is not None and use_in_space >= ship_to_earth:
        return max(0.0, use_in_space), "used in space"
    return max(0.0, ship_to_earth), "shipped to Earth"


def _new_element(name: str, formula: str, density: float, price: float,
                 notes: str) -> dict:
    """A v1.11.0 element row: reference-priced, no live source.

    One constructor for the eleven rows added with the mineral phases, so the
    fields they all leave empty cannot be left out of one of them.
    """
    return {
        "name":                  name,
        "kind":                  "element",
        "formula":               formula,
        "density_gcm3":          density,
        "yfinance_ticker":       None,
        "yfinance_unit":         None,
        "metals_dev_key":        None,
        "ref_price_usd_per_kg":  price,
        "ref_price_date":        _NEW_ROW_PRICE_DATE,
        "notes":                 notes,
    }


# The publication date of USGS Mineral Commodity Summaries 2025, whose 2024
# figures the v1.11.0 rows are the order of.  Not today's date, which would
# claim a quote nobody took.
_NEW_ROW_PRICE_DATE = "2025-01-31"

# The publication date of USGS Mineral Commodity Summaries 2026 (USGS
# Publications Warehouse, mcs2026), for the rows data contract 1.24.0
# re-pinned to its 2025e annual figures (General_Research rc-881, rc-888,
# rc-891, rc-900, rc-901, rc-920).  Each row's note names the series.
_MCS_2026_DATE = "2026-02-06"


# ─── THE NICKEL-IRON ALLOY, AND THE THREE IT IS MADE OF  (v1.12.0) ───────────
# The bulk alloy: an analyst-selected IIIAB iron-meteorite analogue.  No
# table or sample set is cited for the Fe / Ni / Co fractions; the Lodders
# 2003 and Walker 2012 names beside the row are for the PGM traces
# (General_Research rc-815).  Moved here from the
# nickel-iron row, unchanged and in the same order (the row's `yields_json` is
# this dict's json.dumps, so the order is part of the output), because the
# alloys below are derived from it.
_NICKEL_IRON_YIELDS: Dict[str, float] = {
    # Bulk metals, typical IIIAB iron-meteorite Fe-Ni alloy.
    "iron":      0.900,    # ~90 wt% Fe
    "nickel":    0.090,    # 7-10 wt% Ni in IIIAB octahedrites
    "cobalt":    0.005,
    # Platinum-group metals (PGMs).  Siderites average 30 ppm total
    # platinum metals (Wright & Fleischer, USGS Bulletin 1214-A, 1965,
    # p. A1; per-element siderite ranges in its Table 15, p. A17, which
    # draws on Nichiporuk & Brown among others).  The per-element split
    # below is ANALYST-SELECTED: no table or sample set gives it, and the
    # "IIIAB medium-octahedrite means" it was once said to be calibrated
    # to are not identified.  It sums to 35.5 ppm + 1 ppm Au
    # (General_Research rc-835).  Ir bumped from 2→4 ppm (the 0.01-19 ppm
    # range once cited here has no recorded source).  Ru + Os added (were missing in v1.1.0-1.1.1),
    # both concentrate in the metallic phase and are present at
    # 1-5 ppm in nearly every iron meteorite group.
    "platinum":  1.5e-5,   # 15 ppm   (Pt is the dominant PGM)
    "palladium": 1.0e-5,   # 10 ppm
    "ruthenium": 3.0e-6,   #  3 ppm   ★ NEW v1.1.2
    "iridium":   4.0e-6,   #  4 ppm   ↑ from 2 ppm
    "osmium":    2.0e-6,   #  2 ppm   ★ NEW v1.1.2
    "rhodium":   1.5e-6,   #  1.5 ppm  ↓ from 2 (rebalanced for sum)
    "gold":      1.0e-6,   #  1 ppm
    # v1.11.0: the rest of what meteoritic metal carries.  Order-of-
    # magnitude means over the common iron groups (Scott & Wasson
    # 1975; the group ranges span one to three decades): Cu 150-300
    # ppm, Ga 2-100, Ge 0.1-500, Mo ~7, W ~1, Re 0.01-5.  They move
    # the value only at `earth_surface`; in space every one of them
    # ships home against a downleg it cannot pay.
    # The six figures are a nominal scenario, not a computed statistic.
    # Class-matched comparator (General_Research rc-877): Chabot & Zhang
    # 2022, Table 1, IIIAB block, 243 sample rows, equal weight.  Medians:
    # Cu 159, Ga 19.8, Ge 37.9-41.0, W 0.88 ppm.  Re has 72 upper limits
    # among 243 rows, so its median is bounded at 0.126-0.135 ppm and its
    # mean at 0.384-0.395; the 0.3 sits between them.  The table has no Mo:
    # Hidaka et al. 2019, Table 2, gives Cape York (IIIAB) 7.66 +/- 0.35
    # ppm, one meteorite, which supports the scale of the 7 ppm only.
    # Priced as refined products they are not yet (General_Research rc-1055
    # to rc-1059).  Each figure is CONTAINED metal at the reference price,
    # with no conversion, recovery or buyer; a tonne of this alloy holds 7 g
    # Mo, 1 g W, 0.3 g Re, 40 g Ge and 20 g Ga.  To be sold it would become:
    #   Mo  technical oxide, >=57% Mo, <0.1% S (IMOA): 12.28 g of it at full
    #       recovery, $29.07/kg of physical product at $51/kg contained;
    #   W   APT, 88.5% WO3: ~1.42 g at full recovery.  DLA's Elmet tungsten
    #       offtake (2026) buys ores, concentrates and sodium tungstate by
    #       delivery order, quantities redacted: not an APT or asteroid buy;
    #   Re  99.9% or 99.99% pellets, or APR (Rhenium Alloys); USGS counts
    #       20-25 t of secondary Re beside the 81 t primary, closed-loop
    #       catalyst recycling excluded;
    #   Ge  refinery feed of at least 0.5 wt% Ge, Umicore's intake (more than
    #       half its feed is recycled): 125x enrichment of this alloy first;
    #       140 t was refinery output outside the U.S., recycling included,
    #       in USGS's 2020 Yearbook;
    #   Ga  high-purity 6N or 7N (Nichia), whose output was ~320 t in 2024
    #       (MCS 2025), against the 900 t low-purity proxy.
    "copper":     1.5e-4,  # 150 ppm
    "germanium":  4.0e-5,  #  40 ppm (IIIAB ~40, IAB up to 500)
    "gallium":    2.0e-5,  #  20 ppm (IIIAB ~20)
    "molybdenum": 7.0e-6,  #   7 ppm
    "tungsten":   1.0e-6,  #   1 ppm
    "rhenium":    3.0e-7,  #   0.3 ppm
}

# Module 1's catalog data contract 1.8.0 (`comp_phases_detailed`) names the
# alloy's two halves and says how much of each a class holds: an ordinary
# chondrite's metal is Ni-rich, mostly taenite and tetrataenite, where an iron
# meteorite's is mostly kamacite.  What each half IS belongs here, beside the
# prices, and is DERIVED rather than typed, so the three cannot disagree with
# the bulk alloy they came from:
#
#   NICKEL     kamacite ~6.5 wt% (the alpha phase saturates near 7), taenite
#              ~30 (taken with the plessite it grades into; 20-50 in the
#              phase), tetrataenite ~50 (ordered FeNi).  The lever rule
#              between the first two returns the taenite share of the bulk:
#              (9.0 - 6.5) / (30 - 6.5) = 0.106, a Widmanstatten octahedrite.
#   EVERYTHING ELSE partitions between the two halves by a ratio D =
#              taenite / kamacite, and each half's content is then fixed by
#              requiring the octahedrite mix to give back the bulk row EXACTLY.
#              The direction of each D is what laser-ablation work on iron
#              meteorites reports -- Pd, Pt, Au and Cu into taenite, Co into
#              kamacite, Ir, Os, Ru, Re and the refractory siderophiles nearly
#              even -- and the magnitudes are a judgement, not a measurement.
#   IRON       the remainder, with the bulk row's unassigned ~0.5% (its S, P
#              and C) left unassigned in each half as well, so iron gives back
#              0.900 exactly too.
#   TETRATAENITE  taenite's trace contents at 50% Ni: the same gamma family,
#              ordered below ~320 C.  Its value as a rare-earth-free magnet has
#              no market to price, so it is priced by what it yields.
#
# So an iron meteorite's metal is the old nickel-iron row to rounding, and an
# ordinary chondrite's carries more of the taenite-loving metals per kilogram.
# That is the conservative direction of a known understatement: LL-chondrite
# metal holds 50-220 ppm precious metals (Kargel 1994), against the ~48 this
# gives an S-type's.
# The ratios below stay judgement (General_Research rc-433).  The measured
# comparator is ordinary-chondrite metal only, and differs by group: Gilmour &
# Herd 2020, Table 4, taenite/kamacite for H Ru 3.3, Pd 5.4, Os 2.1, Ir 1.9,
# Pt 3.0; L Ru 1.9, Rh 1.5, Pd 3.3, Os 2.4, Ir 2.2, Pt 2.2; LL Ru 3.5, Rh 3.0,
# Pd 4.5, Os 1.9, Ir 1.9, Pt 2.2.  Ru, Os and Ir run near 2, not this
# table's 1.0, but no class-specific transfer basis is chosen.
# Kamacite's 6.5 wt% Ni is the IIIAB analogue's.  An enstatite (Xe) body's
# kamacite is poorer: six EH3 spots in PCA 91461 hold 2.60-3.17 wt% Ni
# (Sikdar & Rai 2021, Table 3), with Ni-rich perryite beside it, so the
# class's Ni is overstated by this default.  An EH- or assay-specific grade
# belongs in a scenario with its phase mass stated (rc-1045).
_KAMACITE_NI     = 0.065
_TAENITE_NI      = 0.30
_TETRATAENITE_NI = 0.50
_TAENITE_OVER_KAMACITE: Dict[str, float] = {
    "cobalt":    0.4,
    "copper":    3.0,
    "platinum":  2.0,
    "palladium": 3.0,
    "gold":      3.0,
    "rhodium":   1.5,
    # every other element of the bulk row: 1.0
}
_TAENITE_SHARE_OF_BULK = ((_NICKEL_IRON_YIELDS["nickel"] - _KAMACITE_NI)
                          / (_TAENITE_NI - _KAMACITE_NI))


def _unmixed_alloys() -> Dict[str, Dict[str, float]]:
    """{kamacite, taenite, tetrataenite: yields}, derived from the bulk row.

    Keys in the bulk row's order, so each row's `yields_json` is fixed.
    """
    bulk = _NICKEL_IRON_YIELDS
    s_t = _TAENITE_SHARE_OF_BULK
    unassigned = 1.0 - sum(bulk.values())
    kam: Dict[str, float] = {}
    tae: Dict[str, float] = {}
    for element, b in bulk.items():
        if element in ("iron", "nickel"):
            continue
        d = _TAENITE_OVER_KAMACITE.get(element, 1.0)
        kam[element] = b / ((1.0 - s_t) + s_t * d)
        tae[element] = d * kam[element]

    def assemble(ni: float, traces: Dict[str, float]) -> Dict[str, float]:
        """One alloy: iron as the remainder, then nickel, then the traces."""
        out ={"iron": 1.0 - unassigned - ni - sum(traces.values()), "nickel": ni}
        out.update(traces)
        return out

    return {"kamacite":     assemble(_KAMACITE_NI, kam),
            "taenite":      assemble(_TAENITE_NI, tae),
            "tetrataenite": assemble(_TETRATAENITE_NI, dict(tae))}


_ALLOY_YIELDS = _unmixed_alloys()

# Asserted, not commented: the two halves in the octahedrite's proportions ARE
# the bulk row, element by element, or the derivation above is wrong.
for _element, _bulk in _NICKEL_IRON_YIELDS.items():
    _mixed = ((1.0 - _TAENITE_SHARE_OF_BULK) * _ALLOY_YIELDS["kamacite"][_element]
              + _TAENITE_SHARE_OF_BULK * _ALLOY_YIELDS["taenite"][_element])
    assert abs(_mixed - _bulk) <= 1e-12 * max(1.0, _bulk), (
        "kamacite + taenite do not give back nickel-iron's %s: %r vs %r"
        % (_element, _mixed, _bulk))
del _element, _bulk, _mixed


def _new_mineral(name: str, formula: str, density: float,
                 yields: Dict[str, float], price: Optional[float],
                 notes: str) -> dict:
    """A v1.12.0 mineral row: priced by its yields, and by `price` as it is.

    One constructor for the rows added with the detailed phases, so the
    fields they share cannot be left out of one of them.  `price` None means
    the mineral has no market of its own, only its yields.
    """
    return {
        "name":                  name,
        "kind":                  "mineral",
        "formula":               formula,
        "density_gcm3":          density,
        "yields":                yields,
        "ref_price_usd_per_kg":  price,
        "ref_price_date":        _NEW_ROW_PRICE_DATE if price is not None else None,
        "notes":                 notes,
    }


MINERAL_REFERENCE: List[dict] = [

    # ══════════════════════════════════════════════════════════════════════
    # ELEMENTS  (tradable commodities, with live-price tickers where available)
    # ══════════════════════════════════════════════════════════════════════

    {   # ── Iron ─────────────────────────────────────────────────────────
        "name":                  "iron",
        "kind":                  "element",
        "formula":               "Fe",
        "density_gcm3":          7.874,
        "yfinance_ticker":       None,           # iron ore (TIO=F) is CNY/MT, skip
        "yfinance_unit":         None,
        "metals_dev_key":        None,
        "ref_price_usd_per_kg":  0.319,          # USGS No. 1 HMS composite, 2025
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "Priced as refined steel scrap: No. 1 heavy melting "
                                 "composite, delivered, $319/t average for 2025 "
                                 "(USGS MCS 2026), within its $303-366/t monthly "
                                 "range for Jan-Nov 2025.  Re-reviewed 2026-11-10 "
                                 "and kept: it is still the latest national annual "
                                 "figure.  SteelBenchmarker's East-of-Mississippi "
                                 "No. 1 HMS was $374/t on 2026-10-28, one region at "
                                 "one date, so it is a comparator only.  "
                                 "Asteroid mining produces refined iron from "
                                 "nickel-iron alloy, NOT iron ore — so the "
                                 "relevant sale price is steel scrap / refined "
                                 "metal, not iron ore, whose average unit value "
                                 "at U.S. mines was $89/t in 2025e ($0.089/kg; "
                                 "$141.78/t in 2021; USGS MCS 2026).",
    },
    {   # ── Nickel ───────────────────────────────────────────────────────
        "name":                  "nickel",
        "kind":                  "element",
        "formula":               "Ni",
        "density_gcm3":          8.908,
        "yfinance_ticker":       None,           # LME, not on yfinance
        "yfinance_unit":         None,
        "metals_dev_key":        "nickel",
        "ref_price_usd_per_kg":  15.436,         # World Bank, October 2026 average
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "LME nickel.  Reference $15,436/t, the World Bank "
                                 "Pink Sheet monthly average for October 2026 "
                                 "(November 2026 edition); $18,806/t for May "
                                 "until data contract 1.20.0.",
    },
    {   # ── Cobalt ───────────────────────────────────────────────────────
        "name":                  "cobalt",
        "kind":                  "element",
        "formula":               "Co",
        "density_gcm3":          8.86,
        "yfinance_ticker":       None,
        "yfinance_unit":         None,
        "metals_dev_key":        "cobalt",
        "ref_price_usd_per_kg":  33.00,          # LME cobalt ~$33 000/tonne
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "LME cobalt cash, $15/lb average for 2025e = "
                                 "$33.07/kg (USGS MCS 2026; U.S. spot cathode was "
                                 "$21/lb = $46.30/kg); trace constituent of FeNi "
                                 "alloys.",
    },
    {   # ── Copper ───────────────────────────────────────────────────────
        "name":                  "copper",
        "kind":                  "element",
        "formula":               "Cu",
        "density_gcm3":          8.96,
        "yfinance_ticker":       "HG=F",         # COMEX copper, USD / lb
        "yfinance_unit":         "lb",
        "metals_dev_key":        "copper",
        "ref_price_usd_per_kg":  14.508,
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "COMEX copper front-month.  Reference $14,508/t, "
                                 "the World Bank Pink Sheet monthly average for "
                                 "October 2026 (November 2026 edition); $13,543/t "
                                 "for May until data contract 1.20.0.",
    },
    {   # ── Gold ─────────────────────────────────────────────────────────
        "name":                  "gold",
        "kind":                  "element",
        "formula":               "Au",
        "density_gcm3":          19.32,
        "yfinance_ticker":       "GC=F",         # COMEX gold, USD / troy oz
        "yfinance_unit":         "troy_oz",
        "metals_dev_key":        "gold",
        "ref_price_usd_per_kg":  130_335.9,      # $4,053.90/oz (Umicore, 2026-11-10)
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "COMEX gold front-month.  Reference $130,335.9/kg "
                                 "= $4,053.90/oz, Umicore's 10am indicative price "
                                 "on 2026-11-10 (an indication, not a fixing; "
                                 "LBMA's daily prices are no longer public).  Was "
                                 "$4,525.75/oz, LBMA 2026-05-29.",
    },
    {   # ── Silver ───────────────────────────────────────────────────────
        "name":                  "silver",
        "kind":                  "element",
        "formula":               "Ag",
        "density_gcm3":          10.49,
        "yfinance_ticker":       "SI=F",         # COMEX silver, USD / troy oz
        "yfinance_unit":         "troy_oz",
        "metals_dev_key":        "silver",
        "ref_price_usd_per_kg":  1_675.1,
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "COMEX silver front-month.  Reference $1,675.1/kg "
                                 "= $52.10/oz, Umicore's 10am indicative price on "
                                 "2026-11-10 (an indication, not a fixing).  Was "
                                 "$75.78/oz, LBMA 2026-05-29.",
    },
    {   # ── Platinum ─────────────────────────────────────────────────────
        "name":                  "platinum",
        "kind":                  "element",
        "formula":               "Pt",
        "density_gcm3":          21.45,
        "yfinance_ticker":       "PL=F",         # NYMEX platinum, USD / troy oz
        "yfinance_unit":         "troy_oz",
        "metals_dev_key":        "platinum",
        "ref_price_usd_per_kg":  50_219.5,       # $1,562/oz (JM base, 2026-11-10)
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "NYMEX platinum front-month.  Reference $50,219.5/kg "
                                 "= $1,562/oz, the Johnson Matthey base price, New "
                                 "York, 2026-11-10.  Was $1,912/oz, LBMA "
                                 "2026-05-29.",
    },
    {   # ── Palladium ────────────────────────────────────────────────────
        "name":                  "palladium",
        "kind":                  "element",
        "formula":               "Pd",
        "density_gcm3":          12.02,
        "yfinance_ticker":       "PA=F",         # NYMEX palladium, USD / troy oz
        "yfinance_unit":         "troy_oz",
        "metals_dev_key":        "palladium",
        "ref_price_usd_per_kg":  33_629.7,       # $1,046/oz (JM base, 2026-11-10)
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "NYMEX palladium front-month.  Reference "
                                 "$33,629.7/kg = $1,046/oz, the Johnson Matthey "
                                 "base price, New York, 2026-11-10.  Was $1,364/oz, "
                                 "LBMA 2026-05-29.",
    },
    {   # ── Rhodium ──────────────────────────────────────────────────────
        "name":                  "rhodium",
        "kind":                  "element",
        "formula":               "Rh",
        "density_gcm3":          12.41,
        "yfinance_ticker":       None,           # no liquid futures market
        "yfinance_unit":         None,
        "metals_dev_key":        "rhodium",
        "ref_price_usd_per_kg":  302_217.0,      # $9,400/oz (JM base, 2026-11-10)
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "OTC quote.  Reference $302,217/kg = $9,400/oz, the "
                                 "Johnson Matthey base price, New York, 2026-11-10 "
                                 "(was $9,950/oz, May 8 2026 spot).  "
                                 "Trace PGM in M-type / iron-meteorite analogues.",
    },
    {   # ── Iridium ──────────────────────────────────────────────────────
        "name":                  "iridium",
        "kind":                  "element",
        "formula":               "Ir",
        "density_gcm3":          22.56,
        "yfinance_ticker":       None,
        "yfinance_unit":         None,
        "metals_dev_key":        "iridium",
        "ref_price_usd_per_kg":  324_722.5,      # $10,100/oz (JM base, 2026-11-10)
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "OTC quote.  Reference $324,722.5/kg = $10,100/oz, "
                                 "the Johnson Matthey base price, New York, "
                                 "2026-11-10 (was $8,000/oz, JM's Q1-2026 high).  "
                                 "Trace PGM in iron-meteorite analogues.",
    },
    {   # ── Ruthenium ────────────────────────────────────────────────────
        "name":                  "ruthenium",
        "kind":                  "element",
        "formula":               "Ru",
        "density_gcm3":          12.45,
        "yfinance_ticker":       None,
        "yfinance_unit":         None,
        "metals_dev_key":        "ruthenium",
        "ref_price_usd_per_kg":  61_086.4,       # $1,900/oz (JM base, 2026-11-10)
        "ref_price_date":        _REF_PRICE_AUDIT_DATE,
        "notes":                 "OTC quote.  Reference $61,086.4/kg = $1,900/oz, the "
                                 "Johnson Matthey base price, New York, 2026-11-10 "
                                 "(was $1,750/oz, JM's Q1-2026 high).  Trace PGM.",
    },
    {   # ── Osmium ───────────────────────────────────────────────────────
        "name":                  "osmium",
        "kind":                  "element",
        "formula":               "Os",
        "density_gcm3":          22.59,
        "yfinance_ticker":       None,
        "yfinance_unit":         None,
        "metals_dev_key":        None,           # not on metals.dev
        "ref_price_usd_per_kg":  13_000.0,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Specialty quote; very illiquid.  No exchange-"
                                 "traded benchmark: $300-400/oz since the 2000s "
                                 "($9,645-12,860/kg; IPA/SFA factsheet, 2026), and "
                                 "$13,000/kg is $404/oz, just above that band.",
    },
    {   # ── Water (the most valuable in-space resource) ───────────────────
        "name":                  "water",
        "kind":                  "element",
        "formula":               "H2O",
        "density_gcm3":          1.00,
        "yfinance_ticker":       None,
        "yfinance_unit":         None,
        "metals_dev_key":        None,
        # This is the TERRESTRIAL price, bulk industrial water, what a
        # kilogram of it is worth once landed.  At an in-space destination
        # apply_delivery_destination() overwrites it with the launch cost
        # avoided; see DELIVERY_DESTINATIONS and IN_SPACE_UTILITY above.
        # Keeping the conservative earth_surface figure here means a bypassed
        # resolver under-values water rather than over-values it.
        "ref_price_usd_per_kg":  0.001,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Price depends entirely on where the water is SOLD, "
                                 "not on the asteroid — see DELIVERY_DESTINATIONS. "
                                 "Set MINERAL_CONFIG.delivery_destination to 'leo' or "
                                 "'cislunar' to price it as launch cost avoided; the "
                                 "default 'earth_surface' prices it as what it is once "
                                 "landed, which is bulk industrial water.",
    },

    # ══════════════════════════════════════════════════════════════════════
    # ELEMENTS AND VOLATILES ADDED WITH THE MINERAL PHASES  (v1.11.0)
    # ══════════════════════════════════════════════════════════════════════
    # Module 1's catalog data contract 1.7.0 divides every body into mineral
    # phases (`comp_phases`), and a phase is only worth what its products are
    # worth.  These are the products the new phases yield that no row here
    # priced: the sulfur in troilite, the phosphorus in schreibersite, the
    # chromium in chromite, the titanium in ilmenite, the CO2 and ammonia of
    # an outer-belt body's ices and a C-type's carbonates, and the trace
    # metals of meteoritic Fe-Ni that were never in the alloy's yields.
    #
    # REFERENCE PRICES ONLY, NO LIVE TICKER, AND THEY ARE APPROXIMATE.
    # None of these trades on a futures market this module reads.  Each is
    # the order of the 2024 figure in USGS Mineral Commodity Summaries 2025
    # (published 2025-01-31) where USGS carries one, and a trade price where
    # it does not; the note says which.  Data contract 1.24.0 moved sulfur,
    # chromium, titanium, germanium, rhenium and molybdenum to MCS 2026's
    # 2025e annual figures, dated to its publication (2026-02-06), and their
    # `ref_price_source` names the series.  They are the SOFT half of the value:
    # at an in-space destination every row sold there is worth
    # utility x launch cost avoided, thousands of $/kg, against which a $/kg
    # terrestrial price is noise, and every row shipped home is worth its
    # terrestrial price less a ~$25,000/kg downleg, which floors all five
    # trace metals at zero anywhere but `earth_surface`.  That is the honest
    # answer, not a gap: gallium is not worth flying down from a depot.
    dict(_new_element("sulfur", "S", 2.07, 0.18,
                 "Elemental sulfur, U.S. average unit value f.o.b. mine and/or "
                 "plant, $180/t for 2025e (USGS MCS 2026, Sulfur, p. 182); "
                 "2024 revised to $46.42/t.  Was $0.10/kg until data "
                 "contract 1.24.0.  Tampa's contract price, a different "
                 "series, was $310 per long ton in early October 2025 (p. "
                 "183).  In space: sulfur concrete binder and sulfuric-acid "
                 "leachant."),
         ref_price_date=_MCS_2026_DATE),
    _new_element("phosphorus", "P", 1.82, 3.00,
                 "Elemental (P4), $3,000/t, a rounded scenario: the trade "
                 "source behind it is not recorded, and USGS lists phosphate "
                 "rock, not the element.  Comparators: China's 2024 "
                 "yellow-phosphorus market average, CNY 22,993/t (Baiinfo, "
                 "via Chengxing's 2024 annual report, p. 10) = $3.20/kg at "
                 "7.1957 CNY/USD (Federal Reserve G.5A, 2024); and U.S. 2024 "
                 "gross exports under HS 280470, all phosphorus of any grade, "
                 "$5.06/kg (UN Comtrade via WITS).  In space: fertiliser for "
                 "agriculture."),
    dict(_new_element("chromium", "Cr", 7.19, 13.01,
                 "Chromium metal, gross weight, U.S. annual price $5.90/lb "
                 "for 2025e (Argus, via USGS MCS 2026, Chromium, p. 66) = "
                 "$13.01/kg; 2024 revised to $5.30/lb.  No process grade is "
                 "named (the row called it aluminothermic, with no source).  "
                 "Was $11/kg until data contract 1.24.0.  Stainless "
                 "alloying."),
         ref_price_date=_MCS_2026_DATE),
    # Ilmenite's and perovskite's Ti is credited at this SPONGE price with no
    # oxide-to-sponge chain.  A real sponge buy is a qualified lot: MIDHANI's
    # July 2025 call is a 1,500 kg Grade II lot (Kroll, vacuum-distilled, O
    # <= 0.060 wt%) beside ~600 t a year, 4.75 t of ideal ilmenite or 4.26 t
    # of perovskite at full recovery (rc-1060).
    dict(_new_element("titanium", "Ti", 4.51, 12.00,
                 "Titanium sponge, U.S. imports, landed duty-paid unit value, "
                 "$12/kg for 2025e (USGS MCS 2026 v1.3, Titanium and Titanium "
                 "Dioxide, pp. 196-197 and footnote 4); 2024 revised to "
                 "$13.30, and $10.6-12.4/kg in 2020-2023.  Was $13/kg, MCS "
                 "2025's 2024e, until data contract 1.24.0.  Structural."),
         ref_price_date=_MCS_2026_DATE),
    _new_element("gallium", "Ga", 5.91, 500.0,
                 "High-purity refined gallium, $500/kg in 2024e and "
                 "$450-625/kg over 2020-2024: USGS MCS 2025, Gallium, p. 74 "
                 "and footnote 1, the average unit value of U.S. imports of "
                 "99.999% and 99.99999% gallium.  MCS 2026 (p. 82, footnote "
                 "2) prints a different series, the customs value of all "
                 "gallium metal imports under HTS 8112.92.1000: $439/kg in "
                 "2024 and $580/kg in 2025e.  Iron meteorites carry 2-100 ppm."),
    dict(_new_element("germanium", "Ge", 5.32, 4100.0,
                 "Germanium metal, minimum 99.999%, European annual average "
                 "price, $4,100/kg for 2025e (USGS MCS 2026, Germanium, p. 88 "
                 "and footnote 4); 2024 revised to $1,991.  Was $2,500/kg, a "
                 "point inside MCS 2025's 2024 range, until data contract "
                 "1.24.0.  Siderophile: iron meteorites carry 0.1-500 ppm."),
         ref_price_date=_MCS_2026_DATE),
    dict(_new_element("rhenium", "Re", 21.02, 2600.0,
                 "Rhenium metal pellets, 99.99%, annual price $2,600/kg for "
                 "2025e (USGS MCS 2026, Rhenium, p. 156); 2024 revised to "
                 "$1,360.  Was $1,500/kg until data contract 1.24.0.  "
                 "Comparator, a different market and date: Shanghai Metals "
                 "Market's China ex-works pellets (min. 99.99%), $5,835.85/kg "
                 "ex-VAT on 2026-11-20.  Highly siderophile, tracks osmium in "
                 "meteoritic metal."),
         ref_price_date=_MCS_2026_DATE),
    dict(_new_element("tungsten", "W", 19.25, 353.10,
                 "APT, CIF Rotterdam 88.5%, $2,500-3,100/mtu on 2026-11-05 "
                 "(Shanghai Metals Market), midpoint $2,800 = $353.10/kg of "
                 "contained W (1 mtu = 7.93 kg W, USGS MCS 2025), on the same "
                 "APT-to-contained-W basis as before.  Until data contract "
                 "1.20.0 it was $45, the start-of-2025 $331/mtu; USGS MCS 2026 "
                 "has APT at $675 by the end of 2025.  Contained W in APT, not "
                 "refined metal."),
         ref_price_date="2026-11-05"),
    dict(_new_element("molybdenum", "Mo", 10.28, 51.00,
                 "Priced as U.S. molybdic oxide (57% Mo, Argus), per kg of "
                 "CONTAINED Mo, $51/kg for 2025e (USGS MCS 2026, Molybdenum, "
                 "pp. 130-131, footnote 4); 2024 revised to $47.72.  The "
                 "oxide assessment is a proxy for the element.  Was $44/kg "
                 "until data contract 1.24.0.  December 2025's monthly "
                 "average was $51.578/kg (USGS Mineral Industry Surveys)."),
         ref_price_date=_MCS_2026_DATE),
    _new_element("carbon dioxide", "CO2", 1.56, 0.10,
                 "$100/t, a scenario: no market or date is recorded behind "
                 "it, and CO2 is not a USGS commodity.  Comparators, each a "
                 "different market: large-volume U.S. bulk purchases at "
                 "roughly $30-100/t (S&P Global, Yes, CO2 is a Commodity, "
                 "March 2025, p. 8); and a delivered food-grade (99.5%) "
                 "municipal bid at $0.138/lb = $0.304/kg (St. Johns County "
                 "IFB 2918, 2026, pp. 26 and 33).  Density is the solid's, "
                 "source and temperature not recorded: material volume, not "
                 "the volume of a shipped tank (saturated liquid is 0.805 "
                 "kg/L at 290 K, Span & Wagner 1996, Table 34).  In space: "
                 "process feed, the carbon for Sabatier methane and a "
                 "resistojet fluid; not a cabin gas, whose diluent is "
                 "nitrogen and whose CO2 is held to 3 mmHg (NASA-STD-3001 "
                 "Vol. 2 Rev F, V2 6002 and V2 6004)."),
    _new_element("ammonia", "NH3", 0.82, 0.485,
                 "Anhydrous ammonia, U.S. Gulf Coast FOB annual average, $440 "
                 "per SHORT ton for 2024 (Green Markets, cited by USGS MCS "
                 "2025, Nitrogen, pp. 128-129, footnote 3) = $485 per metric "
                 "ton at 907.18474 kg/short ton.  The 2024 observation; the "
                 "reference date is MCS 2025's publication.  MCS 2026 keeps "
                 "2024 at $440 and gives $450 for 2025e ($0.496/kg).  "
                 "Density is the solid's, source and temperature not "
                 "recorded: material volume, not a tank's (ISS's cooling "
                 "loops hold 272 kg of liquid NH3 in 394 L, JSC-18073, p. 3).  "
                 "In space: nitrogen for atmospheres, fertiliser, and "
                 "resistojet propellant."),
    # data contract 1.26.0: the elements rock is made of, from `rock.LIGHT`.
    *(dict(_new_element(e.name, e.symbol, e.density_gcm3, e.usd_per_kg,
                        e.use + ".  Out of rock taken apart by molten electrolysis, "
                        "shown in the laboratory and never flown."),
           ref_price_date=e.date) for e in _rock.LIGHT),

    # ══════════════════════════════════════════════════════════════════════
    # MINERALS  (rock-forming compounds, priced via elemental yield)
    # ══════════════════════════════════════════════════════════════════════
    # `yields` maps mineral → {element_name: mass-fraction}.  Module 3 will
    # use these to break a mineral mass back into its tradable element masses.

    {   # ── Nickel-iron alloy ─────────────────────────────────────────────
        # Typical iron-meteorite analogue: ~90 % Fe, ~9 % Ni, ~0.5 % Co,
        # plus PGM trace abundances.  Lodders 2003 and Walker 2012 are
        # named for average chondritic / iron-meteorite compositions, but
        # neither is the table behind these yields, which are
        # analyst-selected (see the PGM comment above; General_Research
        # rc-835).
        "name":                  "nickel-iron",
        "kind":                  "mineral",
        "formula":               "FeNi",
        "density_gcm3":          7.90,
        "yfinance_ticker":       None,
        "yfinance_unit":         None,
        "metals_dev_key":        None,
        "ref_price_usd_per_kg":  None,           # priced via yields, not directly
        "ref_price_date":        None,
        # v1.12.0: the table moved above MINERAL_REFERENCE, unchanged, so the
        # three alloys it unmixes into can be derived from it.
        "yields": _NICKEL_IRON_YIELDS,
        "notes":                 "Iron-meteorite analogue (IIIAB octahedrite), "
                                 "analyst-selected: no table or sample set is "
                                 "cited for the Fe / Ni / Co fractions, and the "
                                 "trace citations are for the PGMs — "
                                 "Fe + Ni + trace PGMs + Au.  Total PGM ≈ 37 ppm matches "
                                 "siderite literature.  Yields cover all 6 PGMs as of v1.1.2.",
    },
    {   # ── Magnetite ────────────────────────────────────────────────────
        "name":                  "magnetite",
        "kind":                  "mineral",
        "formula":               "Fe3O4",
        "density_gcm3":          5.17,
        # A concentrate sale is a different route, not modelled: Fortescue's
        # Iron Bridge makes a 67% Fe product and realised $120 per DRY tonne
        # of magnetite while shipping 9.0 M WET tonnes in FY26 (two bases),
        # and no buyer of asteroid concentrate is on record (rc-1093).
        "yields": {"iron": 0.724},   # stoichiometric Fe in Fe3O4
        "ref_price_usd_per_kg":  None,
        "ref_price_date":        None,
        "notes":                 "Iron-oxide ore; priced as Fe content.  0.724 is "
                                 "ideal Fe3O4, the stoichiometric benchmark.  "
                                 "Returned Bennu magnetite (Righter et al. "
                                 "2026, Table 3, 17 spots) reports 89.5-92.0 "
                                 "wt% total iron as FeO, 69.6-71.5 wt% Fe on "
                                 "that basis: a feed sensitivity, before any "
                                 "beneficiation or recovery.",
    },
    {   # ── Troilite ─────────────────────────────────────────────────────
        "name":                  "troilite",
        "kind":                  "mineral",
        "formula":               "FeS",
        "density_gcm3":          4.61,
        # Stoichiometric FeS: Fe 55.85, S 32.07.  v1.11.0 added the sulfur,
        # which until then was "ignored (low value)"; at a depot it is not.
        "yields": {"iron": 0.635, "sulfur": 0.365},
        "ref_price_usd_per_kg":  None,
        "ref_price_date":        None,
        "notes":                 "Iron sulfide, standing for all Fe sulfides "
                                 "(troilite, pyrrhotite).  Yields Fe and S at "
                                 "ideal FeS.  EH3 troilite carries 0.34-0.41 "
                                 "wt% Ti and 0.32-0.46 wt% Cr (Sikdar & Rai "
                                 "2021, Table 3, six spots, one meteorite), "
                                 "not credited: a Ti or Cr credit needs "
                                 "phase-resolved assays and a recovery route, "
                                 "and must not count metal already in the "
                                 "accessory phases.",
    },
    # ── v1.11.0: the accessory and metal phases Module 1 now names ─────────
    {   # ── Schreibersite ────────────────────────────────────────────────
        # (Fe,Ni)3P as Fe2NiP: Fe 111.70, Ni 58.69, P 30.97 of 201.36.
        "name":                  "schreibersite",
        "kind":                  "mineral",
        "formula":               "(Fe,Ni)3P",
        "density_gcm3":          7.40,
        "yields": {"iron": 0.555, "nickel": 0.291, "phosphorus": 0.154},
        "ref_price_usd_per_kg":  None,
        "ref_price_date":        None,
        "notes":                 "Fe-Ni phosphide, 1.5-3% of iron-meteorite and "
                                 "enstatite-chondrite metal.  The phosphorus "
                                 "source in an asteroid.  Yields are ideal "
                                 "Fe2NiP, a grade scenario: measured Ni runs "
                                 "15-25 wt% in iron-meteorite nodules "
                                 "(Henderson 1965) and 42-51 wt% in Javorje's "
                                 "massive and taenite-border grains (Miler & "
                                 "Gosar 2011, Table 1).  Contained grade, "
                                 "recovery and sale price are separate.",
    },
    {   # ── Chromite ─────────────────────────────────────────────────────
        # FeCr2O4: Fe 55.85, Cr 104.00, O 64.00 of 223.84.
        # A concentrate sale is a different route, not modelled: Tharisa's
        # metallurgical product is 40-42 wt% Cr2O3 with under 5% silica, and
        # USGS's gross chromite ore was $290/t in 2025e; neither prices
        # asteroid concentrate (rc-1086).
        "name":                  "chromite",
        "kind":                  "mineral",
        "formula":               "FeCr2O4",
        "density_gcm3":          4.79,
        "yields": {"chromium": 0.465, "iron": 0.250},
        "ref_price_usd_per_kg":  None,
        "ref_price_date":        None,
        "notes":                 "Cr-Fe spinel oxide; ~0.5 wt% of ordinary "
                                 "chondrites, ~1% of HEDs.  Yields are ideal "
                                 "FeCr2O4.  Returned Bennu chromite (Righter et "
                                 "al. 2026, Table 3, two rows of one point) "
                                 "holds 30.9-32.0 wt% Cr and 22.1-22.3 wt% Fe "
                                 "unnormalised: a feed sensitivity, not an ore "
                                 "grade.  A saleable product needs its own "
                                 "beneficiation and recovery.",
    },
    {   # ── Ilmenite ─────────────────────────────────────────────────────
        # FeTiO3: Fe 55.85, Ti 47.87, O 48.00 of 151.71.
        "name":                  "ilmenite",
        "kind":                  "mineral",
        "formula":               "FeTiO3",
        "density_gcm3":          4.72,
        "yields": {"titanium": 0.316, "iron": 0.368},
        "ref_price_usd_per_kg":  None,
        "ref_price_date":        None,
        "notes":                 "Fe-Ti oxide; ~1 wt% of eucrites.  The same "
                                 "mineral lunar ISRU plans reduce for oxygen.  "
                                 "Yields are ideal FeTiO3.  The one Bennu "
                                 "ilmenite analysed (Righter et al. 2026, "
                                 "Table 3) holds 31.6 wt% Fe, 29.3 Ti and 3.9 "
                                 "Mn unnormalised: a feed sensitivity; "
                                 "recovery belongs to the product route.",
    },
    {   # ── Carbonates ───────────────────────────────────────────────────
        # CO2 is 44.0% of calcite, 47.7% of dolomite: the calcite figure.
        "name":                  "carbonates",
        "kind":                  "mineral",
        "formula":               "(Ca,Mg,Fe)CO3",
        "density_gcm3":          2.80,
        "yields": {"carbon dioxide": 0.44},
        "ref_price_usd_per_kg":  0.02,           # US crushed stone, $18.50/t 2025e (USGS MCS 2026)
        # Dated to the edition it cites since data contract 1.25.0 (was MCS
        # 2025's publication date; rc-1024).
        "ref_price_date":        _MCS_2026_DATE,
        "notes":                 "Priced as an aggregate scenario: all U.S. crushed "
                                 "stone, $18.50/t for 2025e (USGS MCS 2026), "
                                 "rounded; limestone and dolomite were $14.28 and "
                                 "$15.24/t across all end uses in 2023 (USGS "
                                 "Minerals Yearbook).  No qualifying product or "
                                 "landing market is specified, and the annual "
                                 "market is the unlimited sentinel.  "
                                 "Calcite, dolomite, breunnerite: 2-5 wt% of CI "
                                 "chondrites.  Calcining releases the CO2.  0.44 "
                                 "is calcite's stoichiometric CO2 (0.4397), an "
                                 "end-member scenario for a generic carbonate: "
                                 "ideal dolomite gives 0.4773, and calcite is "
                                 "only 7% and 4% of the carbonate grains detected "
                                 "on Ryugu and Bennu, dolomite and breunnerite "
                                 "the rest (Mahlke et al. 2026, p. 5; grain "
                                 "counts, not masses).  Contained CO2, before "
                                 "gas recovery.",
    },

    # ══════════════════════════════════════════════════════════════════════
    # THE DETAILED PHASES  (v1.12.0)
    # ══════════════════════════════════════════════════════════════════════
    # Module 1's data contract 1.8.0 (`comp_phases_detailed`) resolves
    # "nickel-iron" and "troilite", which each stood for a family, and names
    # the phosphates and CAI oxides in the residual.  Every row below is
    # priced by what it yields; stoichiometry from standard atomic masses
    # (Fe 55.845, Ni 58.693, S 32.06, Cr 51.996, Ti 47.867, P 30.974,
    # Ca 40.078, C 12.011, O 15.999), shown per row.  Calcium, magnesium,
    # aluminium, sodium, manganese, chlorine and oxygen are NOT priced: they
    # are the light elements whose extraction is deferred, so a phase's yield
    # leaves them unassigned, as olivine's leaves its Mg, Si and O.
    #
    # The three alloys are derived from the nickel-iron row above; see
    # `_unmixed_alloys`.  No market price of their own.
    _new_mineral("kamacite", "alpha-(Fe,Ni)", 7.90, _ALLOY_YIELDS["kamacite"], None,
                 "Low-Ni body-centred Fe-Ni (~6.5 wt% Ni): most of an iron "
                 "meteorite's metal and an H chondrite's.  Derived from the "
                 "IIIAB nickel-iron row; Co-richer, Pt/Pd/Au/Cu-poorer."),
    _new_mineral("taenite", "gamma-(Fe,Ni)", 8.00, _ALLOY_YIELDS["taenite"], None,
                 "High-Ni face-centred Fe-Ni (~30 wt% Ni, with plessite): most "
                 "of an LL chondrite's metal.  Derived from the IIIAB row; "
                 "carries the taenite-loving Pt, Pd, Au and Cu."),
    _new_mineral("tetrataenite", "FeNi (L1_0)", 8.25, _ALLOY_YIELDS["tetrataenite"],
                 None,
                 "Ordered FeNi (~50 wt% Ni) in slowly cooled chondrite metal. "
                 "A rare-earth-free magnet candidate with no market to price, "
                 "so priced by its yields at taenite's trace contents."),
    # (Fe0.97Ni0.03)3C: Fe 162.509, Ni 5.282, C 12.011 of 179.802.  The carbon
    # is not a yield: "carbon" is priced as a mineral, not an element.
    # So it is valued as its Fe and Ni only, its ~6.7 wt% carbon left out: a
    # scenario, not a cohenite netback (General_Research rc-511).
    _new_mineral("cohenite", "(Fe,Ni)3C", 7.40, {"iron": 0.904, "nickel": 0.029},
                 None,
                 "Iron carbide with ~3 wt% Ni, in iron meteorites (IAB, IIAB) "
                 "and some chondrite metal.  Steel-like; yields Fe and Ni."),
    # Fe7S8: Fe 390.915, S 256.48 of 647.395.
    _new_mineral("pyrrhotite", "Fe7S8", 4.61, {"iron": 0.604, "sulfur": 0.396},
                 None,
                 "The Fe(1-x)S sulfide of CI, CM and Tagish Lake, where "
                 "troilite is the ordinary chondrites'.  Yields Fe and S at "
                 "ideal Fe7S8, a simplified valuation profile with no nickel: "
                 "measured grains carry 1.0-1.5 wt% Ni in Orgueil, Ivuna and "
                 "Ryugu (Harrison et al. 2025, Table 2), 1.63 +/- 1.32 in "
                 "Tagish Lake (Holt & Herd 2022) and 0.63-1.48 in Bennu "
                 "(Righter et al. 2026, Table 4).  Phase chemistry, not a "
                 "saleable yield."),
    # (Fe4.5Ni4.5)S8: Fe 251.303, Ni 264.119, S 256.48 of 771.902.
    _new_mineral("pentlandite", "(Fe,Ni)9S8", 4.80,
                 {"iron": 0.326, "nickel": 0.342, "sulfur": 0.332}, None,
                 "The nickel sulfide: where a CI or CK chondrite's nickel is, "
                 "rather than in metal.  The terrestrial Ni ore mineral.  "
                 "Yields are the idealised equimolar Fe-Ni formula, which "
                 "has no cobalt, so Co is not credited: measured grains carry "
                 "1.35-2.00 wt% Co and 31-35 wt% Ni in Orgueil and Ivuna and "
                 "34.2 Ni, 1.88 Co in a Ryugu grain (Harrison et al. 2025, "
                 "Table 2), and 28.2-36.4 wt% Ni in Tagish Lake (Holt & Herd "
                 "2022).  A Co credit needs a recovery or payable basis."),
    # (Mg0.6Fe0.3Mn0.1)S: Mg 14.583, Fe 16.754, Mn 5.494, S 32.06 of 68.891.
    _new_mineral("niningerite", "(Mg,Fe,Mn)S", 3.50,
                 {"iron": 0.243, "sulfur": 0.465}, None,
                 "Mg-rich monosulfide of the EH enstatite chondrites, ~2 wt%. "
                 "Its Mg and Mn are not priced.  The composition is a "
                 "nominal scenario: four EH3 grains in PCA 91461 measure "
                 "38.2-39.0 wt% Fe and 41.8-42.9 wt% S, totals 95.5-97.2 "
                 "(Sikdar & Rai 2021, Table 3), one meteorite."),
    # CaS: Ca 40.078, S 32.06 of 72.138.
    _new_mineral("oldhamite", "CaS", 2.58, {"sulfur": 0.444}, None,
                 "Calcium sulfide of enstatite chondrites and aubrites, formed "
                 "only in very reducing conditions.  Its Ca is not priced."),
    # FeCr2S4: Fe 55.845, Cr 103.992, S 128.24 of 288.077.
    _new_mineral("daubreelite", "FeCr2S4", 3.81,
                 {"chromium": 0.361, "iron": 0.194, "sulfur": 0.445}, None,
                 "Fe-Cr sulfide of enstatite chondrites and aubrites, and "
                 "lamellae in iron-meteorite troilite: chromium as a sulfide.  "
                 "Yields are ideal FeCr2S4, a gross contained-element proxy; "
                 "a saleable grade needs its own recovery.  Six EH3 spots in "
                 "PCA 91461 hold 35.4-36.6 wt% Cr, around the ideal 36.1, "
                 "with 0.65-1.39 wt% Mn the formula lacks (Sikdar & Rai "
                 "2021, Table 3)."),
    # Ca9NaMg(PO4)7: P 216.818 of 1072.787.
    _new_mineral("merrillite", "Ca9NaMg(PO4)7", 3.10, {"phosphorus": 0.202}, 0.10,
                 "The anhydrous Ca phosphate of ordinary chondrites, ~0.4 "
                 "wt%.  Priced as it is at a phosphate-rock proxy: U.S. "
                 "marketable (beneficiated) phosphate rock, f.o.b. mine, "
                 "$100/t for 2024e (USGS MCS 2025; MCS 2026 revises 2024 to "
                 "$96 and gives $100 for 2025e).  A meteorite phase is not "
                 "shown to qualify as that product: no concentrate grade, "
                 "chloride, recovery or cost is documented.  Taken apart, it "
                 "yields 0.202 kg P/kg, the ideal formula's contained P; L "
                 "chondrite merrillite averages 45.5-45.8 wt% P2O5, 19.9-20.0 "
                 "wt% P (Lewis & Jones 2016, Table 4)."),
    # Ca5(PO4)3Cl: P 92.922 of 520.75.
    _new_mineral("chlorapatite", "Ca5(PO4)3Cl", 3.17, {"phosphorus": 0.178}, 0.10,
                 "The Cl-apatite of ordinary chondrites, ~0.2 wt%.  Priced at "
                 "the phosphate-rock proxy, as merrillite is, though L "
                 "chondrite apatite averages 5.2 wt% Cl where a historical "
                 "phosphoric-acid feed allows 0.05 (Lewis & Jones 2016; "
                 "Indian Bureau of Mines 2017, p. 1-10).  Taken apart, it "
                 "yields 0.178 kg P/kg, the ideal formula's contained P; L "
                 "chondrite apatite averages 40.5-41.0 wt% P2O5, 17.7-17.9 "
                 "wt% P (Lewis & Jones 2016, Table 3)."),
    # CaTiO3: Ti 47.867 of 135.942.
    _new_mineral("perovskite", "CaTiO3", 4.00, {"titanium": 0.352}, None,
                 "A CAI oxide in CV/CO chondrites (K, L types).  Titanium as "
                 "ilmenite gives it; its Ca is not priced."),
    _new_mineral("hibonite", "CaAl12O19", 3.84, {}, 0.05,
                 "A refractory CAI oxide in CV/CO chondrites.  Its aluminium is "
                 "a light metal whose extraction is deferred, so it is priced "
                 "as rock, as spinel is.  $0.05/kg is a bulk-rock sensitivity, "
                 "not a hibonite quote: generic U.S. crushed stone averaged "
                 "$18.50/t in 2025e (USGS MCS 2026).  A refractory sale (the "
                 "synthetic calcium-hexaluminate aggregates are ~90% CaAl12O19, "
                 "Schnabel et al. 2011) "
                 "would need a product specification and a liberated, pure, "
                 "recovered mass; meteoritic hibonite sits in ~50 um "
                 "multiphase inclusions (Zhang et al. 2020)."),

    # ══════════════════════════════════════════════════════════════════════
    # RARE-MINERAL PHASES  (v1.1.3, added for PGM-rich inclusions)
    # ══════════════════════════════════════════════════════════════════════
    # These minerals are NOT referenced by Module 1's TAXONOMY_COMPOSITION
    # (which uses "nickel-iron" as the bulk metal carrier).  They are
    # available as targets for user-supplied per-asteroid composition
    # overrides or future spectral-identification work.  Each is a real
    # PGM-bearing phase documented in iron meteorites, chondrites, or
    # ureilites; see references in each row's `notes`.

    {   # ── Sperrylite ────────────────────────────────────────────────────
        # Pt arsenide, the dominant terrestrial Pt ore (Sudbury, Stillwater).
        # Documented in chondritic and iron-meteorite matrix as tiny grains.
        # Atomic masses: Pt 195.08, As 74.92 → Pt mass-fraction = 0.566.
        "name":                  "sperrylite",
        "kind":                  "mineral",
        "formula":               "PtAs2",
        "density_gcm3":          10.6,
        "yields": {"platinum": 0.566},
        "ref_price_usd_per_kg":  None,
        "ref_price_date":        None,
        "notes":                 "Pt arsenide (Pt 56.6 wt%) — dominant terrestrial "
                                 "Pt ore.  Documented in some iron meteorites and "
                                 "in Sudbury impact-melt-class material.  Arsenic "
                                 "is toxic but recoverable; ignored in valuation.",
    },
    {   # ── Laurite ──────────────────────────────────────────────────────
        # Ru sulfide.  Atomic masses: Ru 101.07, S 32.07 → Ru mass-fraction = 0.612.
        # May contain trace Os, Ir as substitutions in real samples.
        "name":                  "laurite",
        "kind":                  "mineral",
        "formula":               "RuS2",
        "density_gcm3":          6.99,
        "yields": {"ruthenium": 0.612, "iridium": 1e-3, "osmium": 1e-3},
        "ref_price_usd_per_kg":  None,
        "ref_price_date":        None,
        "notes":                 "Ru sulfide (Ru 61.2 wt%) with trace Ir / Os "
                                 "substitution.  Found in PGM-bearing chromites "
                                 "and rare iron-meteorite phases.",
    },
    {   # ── Awaruite (PGM-enriched Ni-Fe alloy) ──────────────────────────
        # Naturally-occurring Ni-rich Fe-Ni alloy, distinct from the bulk
        # kamacite/taenite of iron meteorites.  Atomic masses: Ni 58.69 ×3
        # + Fe 55.85 → Ni mass-fraction = 0.759, Fe = 0.241.
        # In terrestrial ophiolites (Josephine, Mojave) awaruite hosts
        # PGMs at 10-100× chondritic, used here as a PGM-enriched analog
        # for asteroid-mining targets that show specific spectral indicators.
        # The PGM yields are a scenario, ~5x the nickel-iron baseline, and do
        # not say whether the PGMs sit in the Ni3Fe host or in inclusions.
        # Kutyrev et al. 2023 measured no significant PGE in Kamchatka
        # awaruite (Galmoenan up to 3 ppm Pd), the PGMs sitting in separate
        # inclusions (General_Research rc-513).
        "name":                  "awaruite",
        "kind":                  "mineral",
        "formula":               "Ni3Fe",
        "density_gcm3":          8.10,
        "yields": {
            "nickel":    0.759,
            "iron":      0.241,
            # PGMs concentrated ~5× the nickel-iron baseline yields
            "platinum":  7.5e-5,    # 75 ppm
            "palladium": 5.0e-5,    # 50 ppm
            "iridium":   2.0e-5,    # 20 ppm
            "ruthenium": 1.5e-5,    # 15 ppm
            "osmium":    1.0e-5,    # 10 ppm
            "rhodium":   7.5e-6,    # 7.5 ppm
            "gold":      5.0e-6,    # 5 ppm
        },
        "ref_price_usd_per_kg":  None,
        "ref_price_date":        None,
        "notes":                 "Ni-rich Fe-Ni alloy (Ni 75.9 wt%, Fe 24.1 wt%) with "
                                 "concentrated PGMs (5× nickel-iron baseline).  "
                                 "Terrestrial analog: Josephine / Mojave ophiolites.  "
                                 "Documented in some ureilites and rare meteoritic "
                                 "phases.  Use as a high-grade target where spectral "
                                 "data suggests PGM enrichment beyond bulk Fe-Ni.",
    },
    {   # ── Native PGM ───────────────────────────────────────────────────
        # Generic native platinum-group alloy (Pt-dominant with Pd / Ir /
        # Os / Ru / Rh).  Composition midpoint of placer-class native
        # platinum compositions; iridosmine end-members would be higher Ir/Os.
        # Documented in ureilites and rare iron-meteorite nuggets.
        # The vector is a scenario with no stated population or averaging;
        # placer grains vary by site (Cabri, Harris & Weiser 1996: 211 Liard
        # River grains in four groups) (General_Research rc-512).
        "name":                  "native-pgm",
        "kind":                  "mineral",
        "formula":               "(Pt,Pd,Ir,Os,Ru,Rh)",
        "density_gcm3":          18.0,            # midpoint of Pt(21.5) and Pd(12)
        "yields": {
            "platinum":  0.70,
            "palladium": 0.15,
            "iridium":   0.08,
            "osmium":    0.05,
            "ruthenium": 0.01,
            "rhodium":   0.01,
        },
        "ref_price_usd_per_kg":  None,
        "ref_price_date":        None,
        "notes":                 "Mixed native PGM alloy (Pt 70 wt%, Pd 15, Ir 8, "
                                 "Os 5, Ru 1, Rh 1).  Implied value ≈ $55k/kg — "
                                 "by far the richest mineral phase in the catalog.  "
                                 "Extremely rare; documented as nuggets in some "
                                 "ureilites, rare iron meteorites, and Os-Ir-Ru "
                                 "alloys.  Reserved for high-confidence per-asteroid "
                                 "override use cases.",
    },
    {   # ── Olivine ──────────────────────────────────────────────────────
        "name":                  "olivine",
        "kind":                  "mineral",
        "formula":               "(Mg,Fe)2SiO4",
        # 3.32 is a representative Mg-rich olivine, not the end-members'
        # midpoint: Lee 2003, Table 4, gives forsterite 3.222 and fayalite
        # 4.380 g/cm3 at STP, whose midpoint is 3.801 (General_Research
        # rc-948).  No sample or composition is recorded behind 3.32.
        "density_gcm3":          3.32,           # representative Mg-rich olivine
        "yields": {"iron": 0.10},                # assumption; ideal Fo90 is 0.0760
        "ref_price_usd_per_kg":  0.05,           # industrial olivine sand
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Mg-Fe silicate; bulk industrial use only.  Its "
                                 "0.10 kg Fe/kg is a modelling assumption with no "
                                 "recorded calibration, not Fo90: ideal "
                                 "Mg1.8Fe0.2SiO4 holds 0.0760 (IUPAC 2021 atomic "
                                 "weights), and Itokawa's olivine, Fa28.4 "
                                 "(Nakamura et al. 2014, Table 1), about 0.20.  "
                                 "Contained iron, before any recovery.  "
                                 "Density 3.32 is a representative Mg-rich "
                                 "olivine, with no recorded sample (forsterite "
                                 "3.222, fayalite 4.380 g/cm3 at STP, Lee 2003).",
    },
    {   # ── Pyroxene ─────────────────────────────────────────────────────
        "name":                  "pyroxene",
        "kind":                  "mineral",
        "formula":               "(Mg,Fe,Ca)2Si2O6",
        "density_gcm3":          3.40,
        "yields": {"iron": 0.07},
        "ref_price_usd_per_kg":  0.05,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Mg-Fe-Ca chain silicate; the high-Ca pyroxene.  "
                                 "0.07 kg Fe/kg is a scenario shared with "
                                 "orthopyroxene, not calibrated to either: "
                                 "Itokawa's high-Ca pyroxene averages 5.52 wt% "
                                 "FeO, 4.29 wt% Fe (Nakamura et al. 2014, Table "
                                 "1).  Contained iron, before any recovery.",
    },
    {   # ── Orthopyroxene ────────────────────────────────────────────────
        "name":                  "orthopyroxene",
        "kind":                  "mineral",
        "formula":               "(Mg,Fe)2Si2O6",
        "density_gcm3":          3.30,
        "yields": {"iron": 0.07},
        "ref_price_usd_per_kg":  0.05,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Mg-Fe end of the pyroxene series; the low-Ca "
                                 "pyroxene.  0.07 kg Fe/kg is a scenario shared "
                                 "with pyroxene, not calibrated to either: "
                                 "Itokawa's low-Ca pyroxene averages 15.10 wt% "
                                 "FeO, 11.74 wt% Fe (Nakamura et al. 2014, Table "
                                 "1).  Contained iron, before any recovery.",
    },
    {   # ── Enstatite ────────────────────────────────────────────────────
        "name":                  "enstatite",
        "kind":                  "mineral",
        "formula":               "MgSiO3",
        "density_gcm3":          3.20,
        "yields": {},                              # Mg/Si silicate, no traded yield
        "ref_price_usd_per_kg":  0.05,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Mg-pyroxene end-member; E-chondrite analogue.",
    },
    {   # ── Plagioclase ──────────────────────────────────────────────────
        "name":                  "plagioclase",
        "kind":                  "mineral",
        "formula":               "(Na,Ca)(Al,Si)4O8",
        "density_gcm3":          2.69,
        "yields": {},
        "ref_price_usd_per_kg":  0.10,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Feldspar group; basaltic-crust marker.  Priced "
                                 "as feldspar, whose marketable production "
                                 "averaged $110/t in 2025e (USGS MCS 2026), with "
                                 "no grade, recovery or product qualification "
                                 "documented: an industrial soda feldspar is "
                                 "~10.5 wt% Na2O at a set grind (Sibelco PGW13N), "
                                 "where eucrite plagioclase is calcic, An91-96 "
                                 "(Dhaliwal et al. 2023).  Its annual market is "
                                 "the unlimited sentinel; world feldspar output "
                                 "was 31.0 Mt in 2025e.",
    },
    # Spinel, phyllosilicates and generic oxides: no row cites a price, grade,
    # date or delivery basis, and they are three different products.  Their
    # $/kg are scenario anchors (General_Research rc-510).
    {   # ── Spinel ───────────────────────────────────────────────────────
        "name":                  "spinel",
        "kind":                  "mineral",
        "formula":               "MgAl2O4",
        "density_gcm3":          3.64,
        "yields": {},
        "ref_price_usd_per_kg":  0.50,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Mg-Al oxide; high-T refractory.",
    },
    {   # ── Phyllosilicates ──────────────────────────────────────────────
        "name":                  "phyllosilicates",
        "kind":                  "mineral",
        "formula":               "(varies)",
        "density_gcm3":          2.60,
        # v1.11.0: NO WATER YIELD.  It read {"water": 0.10}, the CM2 bound
        # water, and nothing had ever read it.  Module 1's catalog carries a
        # hydrated class's water in its ICE fraction, and every class with
        # phyllosilicates has one, so pricing the clay's water as well counts
        # the same kilogram twice the moment a consumer walks the phases.
        "yields": {},
        "ref_price_usd_per_kg":  0.05,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Hydrated clays, priced as dehydrated rock: their "
                                 "bound water is the catalog's ice fraction.",
    },
    {   # ── Oxides (generic) ─────────────────────────────────────────────
        "name":                  "oxides",
        "kind":                  "mineral",
        "formula":               "(varies)",
        "density_gcm3":          4.00,
        "yields": {"iron": 0.50},
        "ref_price_usd_per_kg":  0.10,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Generic metal-oxide bulk.",
    },
    {   # ── Silicates (generic) ──────────────────────────────────────────
        "name":                  "silicates",
        "kind":                  "mineral",
        "formula":               "(varies)",
        "density_gcm3":          2.80,
        "yields": {},
        "ref_price_usd_per_kg":  0.05,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Catch-all rock-forming silicate bulk.",
    },
    # Carbon and organics are scenario prices.  Carbon's 0.20 names carbon
    # black but no grade or quote; USGS's amorphous-graphite import value,
    # $0.64/kg (MCS 2025, p. 83), and Platts' N330 carbon black, ~$1.83/kg
    # ex-works US Gulf (May 2025), are other products (rc-508).  Organics'
    # 0.50 names no product or market at all (rc-509).
    # What each phase IS (General_Research rc-930): AsteroidCatalog's
    # `organics` is SOLUBLE organic matter (0.012 kg/kg of a B-type) and its
    # `carbon` the insoluble macromolecular and graphitic carbon (0.028).
    # Bennu's soluble organics are many compounds (Glavin, Dworkin et al.
    # 2025), and a polymeric particle was unchanged by water (Sandford,
    # Gainsforth et al. 2025); neither maps to a commercial product, so the
    # "kerogen-like" sale of soluble feed is a scenario with no conversion.
    # A graphite sale would be a qualified product, not generic carbon: NMG's
    # conditional 13,000 t/yr of anode material for Panasonic (99.97% C,
    # 360-370 mAh/g benchmark) and 30,000 t/yr of concentrate under a
    # separate arrangement (NMG Q1 and Q3 2026 filings) (rc-1087).
    {   # ── Carbon (amorphous / graphitic) ───────────────────────────────
        "name":                  "carbon",
        "kind":                  "mineral",
        "formula":               "C",
        "density_gcm3":          2.10,
        "yields": {},
        "ref_price_usd_per_kg":  0.20,           # bulk industrial carbon black
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "Amorphous / graphitic carbon (not gem diamond): "
                                 "the insoluble macromolecular and graphitic "
                                 "carbon of AsteroidCatalog's `carbon` phase, at "
                                 "a scenario price with no graphite grade.",
    },
    {   # ── Organics ─────────────────────────────────────────────────────
        "name":                  "organics",
        "kind":                  "mineral",
        "formula":               "(varies)",
        "density_gcm3":          1.20,
        "yields": {},
        "ref_price_usd_per_kg":  0.50,
        "ref_price_date":        _REF_PRICE_DATE,
        "notes":                 "AsteroidCatalog's `organics` phase is SOLUBLE "
                                 "organic matter; it is valued here as a "
                                 "kerogen-like product, a scenario with no "
                                 "stated conversion, recoverable mass or market.  "
                                 "The 1.0e12 kg/yr market is a scenario too.",
    },
]

# data contract 1.26.0: the pure ends of the rock families, from `rock.MEMBERS`,
# each at its family's price because it is sold as its family.
_FAMILY_ROW = {r["name"]: r for r in MINERAL_REFERENCE}
MINERAL_REFERENCE.extend(
    dict(_new_mineral(m.name, m.formula, m.density_gcm3, {},
                      _FAMILY_ROW[m.family]["ref_price_usd_per_kg"],
                      "One pure end of the %s, sold as %s." % (m.family, m.family)),
         ref_price_date=_FAMILY_ROW[m.family]["ref_price_date"])
    for m in _rock.MEMBERS)
del _FAMILY_ROW

# ─── EVERY COMMODITY MUST BE CLASSIFIED  (v1.7.1) ────────────────────────────
# `annual_market_kg` reads the demand class through
# `_COMMODITY_CLASS.get(name, "shielding")`, and an unrecognised name therefore
# gets 15% of a destination's whole import budget without anyone deciding that.
# Three PGM ore minerals had been doing exactly that since v1.7.0; inertly,
# because their in-space utility is 0 at every destination so the class is
# never read, which is precisely why nobody noticed.  CLAUDE.md's own lesson
# from the RTG branch applies: **an unreachable branch is not a verified
# branch**, and the settlement-catalyst market that would make it reachable is
# recorded there as considered-and-rejected rather than impossible.
#
# Asserted rather than commented, for the same reason the share table above is:
# the failure this replaces was a silent default, and a default that is only
# correct by accident is the quiet-wrong-answer shape this project keeps
# finding.  Adding a commodity now fails loudly at import until it is placed.
_UNCLASSIFIED = sorted(
    {_rock.sold_as(r["name"]) for r in MINERAL_REFERENCE} - set(_COMMODITY_CLASS)
)
assert not _UNCLASSIFIED, (
    "every MINERAL_REFERENCE commodity needs a _COMMODITY_CLASS entry, or it "
    f"silently takes the 'shielding' share of every in-space import budget: "
    f"{_UNCLASSIFIED}"
)


# ─────────────────────────────────────────────────────────────────────────────
# METAL QUOTES  (live from yfinance, or recorded)
# ─────────────────────────────────────────────────────────────────────────────
# Yahoo Finance front-month futures.  One row per element with a
# `yfinance_ticker`; everything else is omitted and falls through to the
# metals.dev / reference table sources.
#
# Live and recorded quotes take ONE conversion, `metal_prices_from_quotes`, so
# a table built from a snapshot is the table those closes would have given
# live.  The fetch itself is spacecost's `quotes.fetch_closes`, the same loop
# for fuel and for metals: five days of history, the last non-blank close.

def _usable_close(value) -> Optional[float]:
    """`value` as a price if it is a finite number above zero, else None.

    The rule spacecost's `row_problems` holds a recorded snapshot to, applied
    to the live paths too: before 0.8.8 a live quote of 0 priced gold at
    $0/kg, a negative one priced platinum below zero, and "NaN" left the
    reference price standing under a live source's label.  A quote that fails
    is skipped, so the reference row prices that metal and the build says so.
    """
    try:
        close = float(value)
    except (TypeError, ValueError):
        return None
    return close if math.isfinite(close) and close > 0 else None


def metal_tickers() -> Dict[str, str]:
    """Ticker -> quote unit, for every reference row yfinance prices."""
    return {e["yfinance_ticker"]: e["yfinance_unit"] for e in MINERAL_REFERENCE
            if e.get("yfinance_ticker")}


def metal_prices_from_quotes(quotes: Dict[str, "_quotes.Quote"]) -> pd.DataFrame:
    """The live-price frame from closes, however they were obtained."""
    rows = []
    for entry in MINERAL_REFERENCE:
        ticker = entry.get("yfinance_ticker")
        if not ticker:
            continue
        q = quotes.get(ticker)
        if q is None:
            continue
        unit = entry.get("yfinance_unit")
        if q.unit != unit:
            say(f"     WARN  {entry['name']:11s} ({ticker}) - quoted per "
                f"{q.unit!r}, converted per {unit!r}; skipped")
            continue

        last_close = _usable_close(q.close)
        last_date  = q.close_date
        if last_close is None:
            say(f"     WARN  {entry['name']:11s} ({ticker}) - close {q.close!r} "
                f"is not a price; skipped")
            continue

        if unit == "troy_oz":
            price_kg = _per_troy_oz_to_per_kg(last_close)
        elif unit == "lb":
            price_kg = _per_lb_to_per_kg(last_close)
        elif unit == "tonne":
            price_kg = _per_tonne_to_per_kg(last_close)
        else:
            say(f"     WARN  {entry['name']:11s} ({ticker}) - unknown unit {unit!r}")
            continue

        rows.append({
            "name":              entry["name"],
            "live_price_usd_per_kg": price_kg,
            "live_price_date":   last_date,
            "live_price_source": f"{q.source}:{ticker}",
        })
        say(f"     OK  {entry['name']:11s} ({ticker}) "
              f"= {last_close:>10,.2f} USD/{unit:7s} "
              f"-> {price_kg:>12,.2f} USD/kg  [{last_date}]")

    if not rows:
        say("     WARN  no usable metal quotes")
        return pd.DataFrame()

    return pd.DataFrame(rows)


def fetch_yfinance(config: MineralValueConfig) -> pd.DataFrame:
    """
    Live commodity prices from Yahoo Finance.

    For each entry in MINERAL_REFERENCE with a non-null `yfinance_ticker`,
    download the most recent close price and normalise to USD/kg using the
    entry's `yfinance_unit`.  Returns an empty DataFrame if yfinance fails
    entirely; individual tickers that fail are logged but don't abort.
    """
    say("\n  yfinance  (Yahoo Finance) - fetching live futures ...")
    rows, failed = _quotes.fetch_closes(metal_tickers())
    for problem in failed:
        say(f"     FAIL  {problem}")
    return metal_prices_from_quotes(_quotes.closes_by_ticker(rows))


def load_metal_snapshot(name: str) -> List["_quotes.Quote"]:
    """A recorded metal snapshot, refused if it lacks a ticker a row needs."""
    rows = _quotes.load_snapshot(name, QUOTES_DIR)
    bad = _quotes.missing(rows, metal_tickers())
    if bad:
        raise ValueError(f"snapshot {name}: " + "; ".join(bad))
    return rows


def snapshot_metal_prices(config: MineralValueConfig) -> pd.DataFrame:
    """The same frame as `fetch_yfinance`, from `config.quote_snapshot`."""
    say(f"\n  Recorded metal quotes - snapshot {config.quote_snapshot} ...")
    rows = load_metal_snapshot(config.quote_snapshot)
    return metal_prices_from_quotes(_quotes.closes_by_ticker(rows))


# ─────────────────────────────────────────────────────────────────────────────
# METALS.DEV FETCHER  (optional, secondary)
# ─────────────────────────────────────────────────────────────────────────────
# Free tier of metals.dev returns gold/silver/platinum/palladium + the base
# LME metals in a single JSON call.  Quotes in USD per troy ounce; we
# convert to USD/kg here.  Only runs when the user has supplied a real key.

def _metals_dev_quote_date(payload: dict) -> Optional[str]:
    """The UTC day metals.dev collected a payload's metal quotes, or None.

    `timestamps.metal` is what the latest endpoint sends and a root `timestamp`
    is the single-reading form; `date` and `timestamp_iso` are the older names,
    still accepted.  `timestamps.currency` dates the exchange rates, not the
    metals, so it is never read, and neither is the clock: the day a quote was
    fetched is the build's `catalog_date`, and a payload that cannot say when
    its quotes were collected leaves `live_price_date` blank.
    """
    stamps = payload.get("timestamps")
    metal = stamps.get("metal") if isinstance(stamps, dict) else None
    for raw in (metal, payload.get("timestamp"),
                payload.get("date"), payload.get("timestamp_iso")):
        if isinstance(raw, str):
            when = pd.to_datetime(raw, utc=True, errors="coerce")
            if pd.notna(when):
                return when.strftime("%Y-%m-%d")
    return None


def fetch_metals_dev(config: MineralValueConfig) -> pd.DataFrame:
    """
    Live metal prices from metals.dev (https://metals.dev).

    Skipped silently if the user hasn't replaced the DEMO key with a real
    one; the demo endpoint is too rate-limited to be useful for a pipeline.
    Returns an empty DataFrame on any HTTP / parse failure.
    """
    if config.metals_api_key == "DEMO" or not config.metals_api_key:
        say("\n  metals.dev - skipped (no API key set; edit MineralValueConfig.metals_api_key)")
        return pd.DataFrame()

    say("\n  metals.dev - fetching live LME / spot prices ...")

    try:
        import requests
        r = requests.get(
            config.metals_api_url,
            params={
                "api_key":  config.metals_api_key,
                "currency": "USD",
                "unit":     "toz",
            },
            timeout=config.request_timeout,
        )
        r.raise_for_status()
        payload = r.json()
    except Exception as exc:
        say(f"     FAIL  metals.dev failed: {type(exc).__name__}: {exc}")
        return pd.DataFrame()

    quotes = payload.get("metals") or payload.get("rates") or {}
    if not quotes:
        say("     WARN  metals.dev returned no `metals` payload")
        return pd.DataFrame()

    date = _metals_dev_quote_date(payload)
    if date is None:
        say("     WARN  metals.dev sent no metal timestamp; quote dates left blank")

    rows = []
    for entry in MINERAL_REFERENCE:
        key = entry.get("metals_dev_key")
        if not key or key not in quotes:
            continue

        usd_per_toz = _usable_close(quotes[key])
        if usd_per_toz is None:
            say(f"     WARN  {entry['name']:11s} (metals.dev:{key}) - quote "
                f"{quotes[key]!r} is not a price; skipped")
            continue
        price_kg = _per_troy_oz_to_per_kg(usd_per_toz)

        rows.append({
            "name":              entry["name"],
            "live_price_usd_per_kg": price_kg,
            "live_price_date":   date,
            "live_price_source": f"metals.dev:{key}",
        })
        say(f"     OK  {entry['name']:11s} = {usd_per_toz:>10,.2f} USD/troy_oz "
              f"-> {price_kg:>12,.2f} USD/kg")

    return pd.DataFrame(rows)


# ─────────────────────────────────────────────────────────────────────────────
# REFERENCE-TABLE FETCHER  (always-on fallback)
# ─────────────────────────────────────────────────────────────────────────────
# Materialises MINERAL_REFERENCE into a DataFrame.  Doesn't hit the network,
# so it always succeeds; downstream merge uses it to fill the gaps left by
# the live sources.

# WHAT `ref_price_source` SAYS, row by row (data contract 1.22.0).  Until
# then every row carried "USGS/LME/mineralogy reference", which read as a quote
# for rows that have none (General_Research rc-455, rc-456, rc-589 to rc-595,
# rc-621 to rc-623).  Now:
#   * a row with no reference price says so.  Such a phase has no market of
#     its own here, and is unpriced on the Earth route by design: where it has
#     value at all it is its yields' sum (spacemission's cargo.py) at
#     refined-element prices, with no payable fraction, treatment or refining
#     charge, a gross contained-element proxy and not an ore or concentrate
#     quote.  That covers the Fe-Ni alloys, magnetite, chromite, ilmenite,
#     troilite, schreibersite, the sulfides and the rare PGM phases;
#   * the five bulk silicates' $0.05/kg is an engineering placeholder with no
#     matched product, grade, delivery point or date (the olivine row's
#     "industrial olivine sand" names a product, not a quote);
#   * a row in `_SOURCE_BY_ROW` (data contract 1.23.1) says what its figure
#     is: the series and observation year it was read from, or that it is a
#     scenario, proxy or sensitivity with no quote behind it (General_Research
#     rc-887, rc-909, rc-914, rc-921, rc-1001, rc-1005);
#   * every other row keeps the series label, and its own `notes` name the
#     figure.
_SOURCE_SERIES = "USGS/LME/mineralogy reference"
_PHOSPHATE_ROCK_PROXY = ("proxy: USGS MCS 2025 marketable phosphate rock, "
                         "U.S. f.o.b. mine, 2024e; no phase-specific quote")
_SOURCE_BY_ROW: Dict[str, str] = {
    "gallium":        ("USGS MCS 2025 Gallium p. 74: U.S. imports of 99.999% "
                       "and 99.99999% gallium, 2024e average unit value"),
    "ammonia":        ("Green Markets U.S. Gulf Coast FOB annual average, "
                       "2024, via USGS MCS 2025 Nitrogen"),
    "phosphorus":     ("scenario: rounded elemental P4 price; its trade "
                       "source is not recorded"),
    "carbon dioxide": "scenario: no market or date is recorded behind it",
    "merrillite":     _PHOSPHATE_ROCK_PROXY,
    "chlorapatite":   _PHOSPHATE_ROCK_PROXY,
    "hibonite":       "bulk-rock sensitivity: no hibonite quote",
    "carbonates":     ("aggregate scenario: USGS MCS 2026 all U.S. crushed "
                       "stone, 2025e, rounded"),
    # data contract 1.24.0: the MCS 2026 re-pins name their series
    "sulfur":         ("USGS MCS 2026 Sulfur: U.S. average unit value, "
                       "f.o.b. mine and/or plant, 2025e"),
    "chromium":       ("USGS MCS 2026 Chromium: U.S. chromium metal, gross "
                       "weight, annual price (Argus), 2025e"),
    "titanium":       ("USGS MCS 2026 Titanium: U.S. sponge imports, landed "
                       "duty-paid unit value, 2025e"),
    "germanium":      ("USGS MCS 2026 Germanium: European price, metal of "
                       "minimum 99.999%, annual average, 2025e"),
    "rhenium":        ("USGS MCS 2026 Rhenium: metal pellets, 99.99%, annual "
                       "price, 2025e"),
    "molybdenum":     ("USGS MCS 2026 Molybdenum: U.S. molybdic oxide, 57% "
                       "Mo, per kg contained Mo (Argus), 2025e"),
    **{e.name: e.source for e in _rock.LIGHT},
}
_SOURCE_NONE = ("no direct quote: unpriced on the Earth route; any value is "
                "its yields at refined-element prices, a gross "
                "contained-element proxy")
_SOURCE_PLACEHOLDER = ("engineering placeholder: no matched product, grade, "
                       "delivery point or date")
_PLACEHOLDER_PRICE_ROWS = frozenset({"olivine", "pyroxene", "orthopyroxene",
                                     "enstatite", "silicates"})


def _reference_source(name: str, ref_price) -> str:
    """The `ref_price_source` a reference row carries; see the block above."""
    name = _rock.sold_as(name)
    if ref_price is None:
        return _SOURCE_NONE
    if name in _PLACEHOLDER_PRICE_ROWS:
        return _SOURCE_PLACEHOLDER
    return _SOURCE_BY_ROW.get(name, _SOURCE_SERIES)


# Every labelled row is a priced reference row, or its label would never be
# read.  Asserted at import, as the commodity classes are.
_UNREAD_SOURCES = sorted(
    set(_SOURCE_BY_ROW) - {str(r["name"]) for r in MINERAL_REFERENCE
                           if r.get("ref_price_usd_per_kg") is not None})
assert not _UNREAD_SOURCES, (
    f"_SOURCE_BY_ROW names rows with no reference price: {_UNREAD_SOURCES}")


def fetch_reference_table(config: MineralValueConfig) -> pd.DataFrame:
    """Static USGS / LME / mineralogy reference data, always available."""
    say("\n  Reference table - loading curated prices + densities ...")

    # Every row here carries its TERRESTRIAL price.  The in-space repricing is
    # applied once, uniformly, after the merge; see apply_delivery_destination,
    # because it has to override live quotes too (platinum's LME price is
    # not what platinum is worth at a cislunar depot).
    rows = []
    for entry in MINERAL_REFERENCE:
        is_water   = entry["name"] == "water"
        ref_price  = (_EARTH_SURFACE_WATER_USD_PER_KG if is_water
                      else entry.get("ref_price_usd_per_kg"))
        value_basis = "terrestrial market price"
        notes      = entry.get("notes", "")
        products   = _rock.products(entry)
        rows.append({
            "name":                 entry["name"],
            "kind":                 entry["kind"],
            "formula":              entry["formula"],
            "density_gcm3":         entry["density_gcm3"],
            "ref_price_usd_per_kg":     ref_price,
            "ref_price_date":       entry.get("ref_price_date"),
            "ref_price_source":     _reference_source(entry["name"], ref_price),
            "value_basis":          value_basis,
            "notes":                notes,
            "yields_json":          json.dumps(entry.get("yields", {})),
            # data contract 1.26.0.  What the row is made of, element by element;
            # the commodity it is bought as; and what a kilogram gives when it is
            # taken apart, with what that takes.  Blank where there is no answer.
            "sold_as":              _rock.sold_as(entry["name"]),
            "elements_json":        json.dumps(_rock.elements(entry)),
            "rock_products_json":   json.dumps(products),
            "rock_plant_kwh_per_kg": _rock.PLANT_KWH_PER_KG if products else None,
            "rock_plant_kg_per_yr_per_kg": (_rock.PLANT_KG_PER_YR_PER_KG
                                            if products else None),
        })

    df = pd.DataFrame(rows)
    say(f"     OK  {len(df)} reference rows loaded")
    return df


def apply_delivery_destination(
    catalog: pd.DataFrame, config: MineralValueConfig,
) -> pd.DataFrame:
    """Reprice the whole catalog for the configured delivery destination.

    At `earth_surface` this is a no-op: every commodity keeps the terrestrial
    price the sources supplied.

    At an in-space destination every commodity is revalued to the better of
    its two fates, used in space, or shipped down to the terrestrial market.
    See in_space_price_usd_per_kg for the rule.  Two consequences worth being
    explicit about, because they are the whole point of the field:

      • Bulk material becomes enormously more valuable.  Iron is worth $0.32/kg
        on Earth and ~$1,558/kg in LEO, because a kilogram of structural metal
        already in orbit is a kilogram nobody has to launch.
      • Precious metals lose their in-space premium but keep their value.
        Nobody in orbit wants platinum, so it is priced by shipping it down:
        terrestrial price less the downleg.  ~$29,700/kg in LEO against
        $55,087 on the ground (the metals-2026-10-07 close), a real
        discount, not a wipeout.

    Applied after merge_sources so it overrides live quotes as well as
    reference ones.
    """
    dest_key = str(config.delivery_destination or "").strip().lower()
    dest     = value_for_destination(dest_key)
    if dest["usd_per_kg"] <= 0.0:
        say(f"\n  Delivery destination '{dest_key}' - terrestrial prices stand.")
        return catalog

    downleg = downleg_cost_usd_per_kg(dest_key)
    say(f"\n   Repricing for delivery to '{dest_key}' ...")
    say(f"     Launch cost avoided : ${dest['usd_per_kg']:,.0f}/kg  ({dest['basis']})")
    say(f"     Downleg to surface  : ${downleg:,.0f}/kg  "
          f"(capsule + TPS + recovery, per kg delivered)")

    catalog = catalog.copy()
    new_price, new_basis, routes = [], [], []
    for name, terrestrial in zip(catalog["name"], catalog["price_usd_per_kg"]):
        t = None if pd.isna(terrestrial) else float(terrestrial)
        result = in_space_price_usd_per_kg(str(name), dest_key, t)
        if result is None:
            new_price.append(terrestrial)
            new_basis.append("terrestrial market price")
            routes.append("terrestrial")
            continue
        price, route = result
        utility = in_space_utility(str(name), dest_key)
        new_price.append(price)
        routes.append(route)
        new_basis.append(
            f"terrestrial + {utility:.2f} x launch cost avoided"
            if route == "used in space" else "terrestrial price less downleg"
        )

    catalog["terrestrial_price_usd_per_kg"] = catalog["price_usd_per_kg"]
    catalog["in_space_utility"] = [
        in_space_utility(str(n), dest_key) for n in catalog["name"]
    ]
    catalog["downleg_cost_usd_per_kg"] = downleg
    catalog["in_space_processing_usd_per_kg"] = [
        in_space_processing_cost_usd_per_kg(str(n)) for n in catalog["name"]
    ]
    # v1.11.0: what a refinery FLOWN on the mission would need, so Stage 4 can
    # charge the energy through the rocket equation instead of taking the
    # deduction above out of the price: the energy per kg of this row's raw
    # feedstock, and the price before that deduction.  Written ahead of the
    # Stage 4 release that reads them, so Stage 2 is re-fetched once, not
    # twice.
    catalog["refining_kwh_per_kg"] = [
        float(IN_SPACE_PROCESSING_KWH_PER_KG.get(_rock.sold_as(n), 0.0))
        for n in catalog["name"]
    ]
    # v1.12.1: a row whose net in-space value is NEGATIVE but still beats the
    # downleg is floored at 0.0 above, and adding the processing cost back to
    # that floor gave the processing cost, not the gross: phosphorus at leo
    # read 248.67 where terrestrial + 0.10 x launch cost avoided is 244.40.
    # A flown refinery values the hold at this column, so the floored rows
    # take the gross itself.  Every other row is written exactly as before
    # (net + processing), so no unfloored price moves by even a ULP.
    gross_in_space = [
        (0.0 if pd.isna(t) else float(t))
        + in_space_utility(str(n), dest_key) * dest["usd_per_kg"]
        for n, t in zip(catalog["name"], catalog["price_usd_per_kg"])
    ]
    catalog["price_before_processing_usd_per_kg"] = [
        (g if float(p) <= 0.0 else float(p) + float(c))
        if (r == "used in space" and pd.notna(p)) else p
        for p, c, r, g in zip(new_price, catalog["in_space_processing_usd_per_kg"],
                              routes, gross_in_space)
    ]
    catalog["value_route"]     = routes
    catalog["price_usd_per_kg"] = new_price
    catalog["value_basis"]      = new_basis
    catalog["price_basis"]      = "derived-in-space"

    from . import local_supply as _local            # it reads this module's tables
    if config.local_supply not in _local.BASES:
        raise ValueError("local_supply is one of %s, not %r"
                         % (", ".join(_local.BASES), config.local_supply))
    if config.local_supply != "off":
        before  = catalog["price_usd_per_kg"]
        catalog = _local.limit_prices(catalog, dest_key, config.local_supply)
        if dest_key in _local.LOCAL:
            say(f"     Local supply        : {int((catalog['price_usd_per_kg'] < before).sum())}"
                f" prices limited to what a {config.local_supply} base would pay to make it")

    n_use  = int(catalog["value_route"].eq("used in space").sum())
    n_ship = int(catalog["value_route"].eq("shipped to Earth").sum())
    n_zero = int((pd.to_numeric(catalog["price_usd_per_kg"], errors="coerce") == 0).sum())
    say(f"     OK  {n_use} sold in space, {n_ship} shipped down "
          f"({n_zero} worth less than the freight)")
    return catalog


# ─────────────────────────────────────────────────────────────────────────────
# MERGE
# ─────────────────────────────────────────────────────────────────────────────
def merge_sources(
    reference: pd.DataFrame,
    live_frames: List[pd.DataFrame],
) -> pd.DataFrame:
    """
    Stitch the reference table together with live-price frames.

    The reference table is the spine (one row per mineral/element).  Each
    live-price frame contributes a `live_price_usd_per_kg` column; the first
    live source to provide a quote for a given material wins, and the
    reference fallback fills anything still missing.
    """
    say("\n  Merging sources ...")

    catalog = reference.copy()
    catalog["live_price_usd_per_kg"] = pd.NA
    catalog["live_price_date"]   = pd.NA
    catalog["live_price_source"] = pd.NA

    for live in live_frames:
        if live is None or live.empty:
            continue
        for _, row in live.iterrows():
            mask = catalog["name"] == row["name"]
            if not mask.any():
                continue
            # Only fill if not already filled by an earlier (higher-priority) source
            empty = catalog.loc[mask, "live_price_usd_per_kg"].isna()
            if empty.any():
                idx = catalog.index[mask & catalog["live_price_usd_per_kg"].isna()]
                catalog.loc[idx, "live_price_usd_per_kg"] = row["live_price_usd_per_kg"]
                catalog.loc[idx, "live_price_date"]   = row["live_price_date"]
                catalog.loc[idx, "live_price_source"] = row["live_price_source"]

    # Resolve the final `price_usd_per_kg`: live where available, else reference.
    live = pd.to_numeric(catalog["live_price_usd_per_kg"], errors="coerce")
    ref  = pd.to_numeric(catalog["ref_price_usd_per_kg"],  errors="coerce")
    catalog["price_usd_per_kg"] = live.fillna(ref)
    catalog["price_basis"] = np.where(
        live.notna(), "live",
        np.where(ref.notna(), "reference", "unpriced"),
    )

    n_live = int((catalog["price_basis"] == "live").sum())
    n_ref  = int((catalog["price_basis"] == "reference").sum())
    n_unp  = int((catalog["price_basis"] == "unpriced").sum())
    say(f"     Live prices  : {n_live:>3} entries")
    say(f"     Reference    : {n_ref:>3} entries")
    say(f"     Unpriced     : {n_unp:>3} entries")

    return catalog


# ─────────────────────────────────────────────────────────────────────────────
# VALIDATION
# ─────────────────────────────────────────────────────────────────────────────
def validate(catalog: pd.DataFrame) -> pd.DataFrame:
    """Light sanity checks, print warnings, never drop rows."""
    say("\n  Validating catalog ...")

    # ── Unit normalisation guard ─────────────────────────────────────────────
    # Every numeric price column MUST be USD per kilogram.  This block both
    # documents and enforces that invariant: any forgotten conversion (e.g.
    # leaving a value in USD/oz) shows up as an out-of-band magnitude here.
    # Bounds: 0.001 USD/kg (cheap bulk gravel) up to 1e7 USD/kg (well above
    # rhodium); anything outside is almost certainly a unit-conversion bug.
    #
    # An exact 0.0 in price_usd_per_kg on a "shipped to Earth" row is NOT a
    # unit bug: it is the freight floor, a commodity worth less than the
    # downleg that carries it home, and destination pricing has already
    # counted those rows ("N worth less than the freight").  Until 2026-09-24
    # this band flagged them on every run as "possible unit-conversion bug",
    # six rows at cislunar, beside an "OK" line saying the opposite.  A check
    # that cries wolf on every run trains its reader to skip the one run it
    # is right, so the floor is named here and the band keeps its teeth.
    PRICE_COLS = ["price_usd_per_kg", "live_price_usd_per_kg", "ref_price_usd_per_kg"]
    unit_ok = True
    for col in PRICE_COLS:
        if col not in catalog.columns:
            continue
        vals = pd.to_numeric(catalog[col], errors="coerce")
        out_of_band = vals.notna() & ((vals < 1e-3) | (vals > 1e7))
        if col == "price_usd_per_kg" and "value_route" in catalog.columns:
            freight_floor = vals.eq(0.0) & catalog["value_route"].eq("shipped to Earth")
            out_of_band &= ~freight_floor
        suspicious = catalog[out_of_band]
        if not suspicious.empty:
            unit_ok = False
            say(f"     WARN  {len(suspicious)} rows in {col} outside USD/kg sanity band "
                  f"[0.001, 1e7] - possible unit-conversion bug:")
            for _, r in suspicious.iterrows():
                say(f"          {r['name']}: {r[col]}")
    if unit_ok:
        say(f"     OK  Unit check: all price columns are USD/kg "
              f"(checked {', '.join(c for c in PRICE_COLS if c in catalog.columns)})")

    # Density should be positive and physically plausible (< 25 g/cm³, the
    # densest stable elements top out around osmium / iridium at ~22.6).
    bad_density = catalog[
        (catalog["density_gcm3"].isna())
        | (catalog["density_gcm3"] <= 0)
        | (catalog["density_gcm3"] > 25)
    ]
    if not bad_density.empty:
        say(f"     WARN  {len(bad_density)} rows with implausible density:")
        for _, r in bad_density.iterrows():
            say(f"          {r['name']}: {r['density_gcm3']} g/cm^3")

    # Every mineral should reference at least one known element via `yields`
    # (otherwise Module 3 can't value it).  Bulk silicates legitimately have
    # no yield, that's a warning, not an error.
    known_elements = set(catalog.loc[catalog["kind"] == "element", "name"])
    for _, r in catalog[catalog["kind"] == "mineral"].iterrows():
        try:
            ymap = json.loads(r["yields_json"] or "{}")
        except json.JSONDecodeError:
            say(f"     FAIL  {r['name']}: malformed yields_json")
            continue
        unknown = set(ymap) - known_elements
        if unknown:
            say(f"     WARN  {r['name']}: yields reference unknown elements {sorted(unknown)}")

    say("     OK  Validation complete")
    return catalog


# ─────────────────────────────────────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────────────────────────────────────
def build_mineral_value_catalog(
    config: MineralValueConfig = CONFIG,
) -> pd.DataFrame:
    """
    Build one destination's mineral-value table and write it:
      1. Quotes: a recorded snapshot, or live (yfinance, optionally metals.dev)
      2. Load the curated reference table
      3. Merge; quotes win, reference fills gaps
      4. Reprice for the destination, validate
      5. Sort, tag, export
    """
    t0 = datetime.now()

    say("=" * 65)
    say("    SPACEVALUE - MINERAL VALUE TABLE")
    say(f"      {t0.strftime('%Y-%m-%d %H:%M:%S')}  |  v{config.pipeline_version}")
    say("=" * 65)

    # ── Step 1, Quotes (in priority order) ──────────────────────────────────
    if config.use_yfinance and config.quote_snapshot:
        raise ValueError(
            "use_yfinance and quote_snapshot are both set: choose live quotes "
            "or the recorded snapshot %r, not both" % config.quote_snapshot)
    if config.quote_snapshot:
        live_frames = [snapshot_metal_prices(config)]
        if config.use_metals_api and config.metals_api_key not in ("", "DEMO"):
            say("\n  metals.dev - skipped: a recorded build reads only "
                "recorded quotes")
        # A recorded build carries the day its quotes were recorded, so two
        # builds from one snapshot are the same bytes whatever day they run.
        catalog_date = _quotes.recorded_date(
            load_metal_snapshot(config.quote_snapshot))
    else:
        live_frames = [
            fetch_yfinance(config)    if config.use_yfinance    else pd.DataFrame(),
            fetch_metals_dev(config)  if config.use_metals_api  else pd.DataFrame(),
        ]
        catalog_date = t0.strftime("%Y-%m-%d")

    # ── Step 2, Reference spine ─────────────────────────────────────────────
    reference = (
        fetch_reference_table(config)
        if config.use_reference_table else pd.DataFrame()
    )
    if reference.empty:
        say("\nFAIL  Pipeline aborted - reference table disabled and no live data spine")
        return pd.DataFrame()

    # ── Step 3, Merge ───────────────────────────────────────────────────────
    catalog = merge_sources(reference, live_frames)

    # ── Step 3b; Reprice for the delivery destination ───────────────────────
    # Must follow the merge: at an in-space destination this overrides live
    # quotes too, since a terrestrial spot price is not what a commodity is
    # worth at a depot.
    catalog = apply_delivery_destination(catalog, config)

    # ── Step 4, Validate ────────────────────────────────────────────────────
    catalog = validate(catalog)

    # ── Step 5, Metadata + sort ─────────────────────────────────────────────
    # How much of each commodity the market can absorb per year; a mission
    # model uses it to cap sales rather than selling any quantity at spot.
    # v1.7.0: routed; a commodity sold by flying it down saturates the
    # TERRESTRIAL market, not the destination's import budget.
    _routes = (catalog["value_route"] if "value_route" in catalog.columns
               else [None] * len(catalog))
    catalog["annual_market_kg"] = [
        annual_market_kg(str(n), config.delivery_destination,
                         None if pd.isna(r) else str(r))
        for n, r in zip(catalog["name"], _routes)
    ]
    catalog["market_id"] = [
        market_id(str(n), config.delivery_destination,
                  None if pd.isna(r) else str(r))
        for n, r in zip(catalog["name"], _routes)
    ]

    catalog["catalog_date"]         = catalog_date
    catalog["pipeline_version"]     = config.pipeline_version
    # Stamped into every row: the water price, and therefore the whole
    # downstream ranking, is meaningless without knowing which destination
    # it was priced for.
    catalog["delivery_destination"] = config.delivery_destination

    catalog = catalog.sort_values(
        ["kind", "price_usd_per_kg"], ascending=[True, False]
    ).reset_index(drop=True)

    # ── Step 6, Save ────────────────────────────────────────────────────────
    out_dir = config.resolved_output_dir()
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, config.catalog_filename)
    # lineterminator is pinned because pandas defaults it to os.linesep,
    # which makes a catalog written on Linux differ from the same catalog
    # written on Windows in every line, for no model reason.  CRLF is the
    # existing Windows output, so pinning it changes nothing here.
    catalog.to_csv(out_path, index=False, lineterminator="\r\n")
    say(f"\n       Catalog saved -> {out_path}")

    # ── Summary ──────────────────────────────────────────────────────────────
    elapsed = (datetime.now() - t0).total_seconds()
    # A live-source outage does not fail this stage: every price falls back to
    # its reference row and the run still COMPLETES, so the per-ticker FAIL
    # lines far above were the only sign.  Count the live quotes here, in the
    # banner people read, from `live_price_source` (set by the merge and never
    # rewritten, where `price_basis` is repriced per destination).
    n_live = (int(catalog["live_price_source"].notna().sum())
              if "live_price_source" in catalog.columns else 0)
    live_on = bool(config.use_yfinance or (
        config.use_metals_api and config.metals_api_key not in ("", "DEMO")))
    say("\n" + "=" * 65)
    say("  OK  MINERAL VALUE CATALOG COMPLETE")
    say(f"      Entries  : {len(catalog):,}")
    say(f"      Quoted   : {n_live:,} from "
        + (f"snapshot {config.quote_snapshot}" if config.quote_snapshot
           else "today's markets") + ", the rest reference rows")
    say(f"      Columns  : {len(catalog.columns)}")
    say(f"      Elapsed  : {elapsed:.1f}s")
    if live_on and n_live == 0:
        say("  WARN  a live price source was on and quoted NOTHING: every price")
        say("        is a reference row.  Read the FAIL/WARN lines above before")
        say("        quoting a level from this catalog.")
    say("=" * 65)

    return catalog


# ─────────────────────────────────────────────────────────────────────────────
# QUERY UTILITIES
# ─────────────────────────────────────────────────────────────────────────────
def lookup_mineral(catalog: pd.DataFrame, name: str) -> pd.DataFrame:
    """Case-insensitive substring match against the `name` column.

    regex=False; a query like "nickel-iron (alloy)" would otherwise be read
    as a regex pattern rather than the literal substring the docstring
    promises, and an unbalanced bracket would raise re.PatternError.
    """
    q = name.strip().lower()
    return catalog[
        catalog["name"].str.lower().str.contains(q, na=False, regex=False)
    ].copy()


def value_per_kg(catalog: pd.DataFrame, mineral: str) -> Optional[float]:
    """Resolve the final USD/kg price for a single mineral by name."""
    row = catalog[catalog["name"] == mineral]
    if row.empty:
        return None
    val = row["price_usd_per_kg"].iloc[0]
    return float(val) if pd.notna(val) else None


def mineral_to_element_value(
    catalog: pd.DataFrame, mineral: str,
) -> Optional[float]:
    """
    For a MINERAL, compute its implied USD/kg from its elemental yields.
    Returns None if the mineral isn't in the catalog or has no yields.

    This values refined metal sold at refined prices: every yield is paid in
    full, with no payable fraction, treatment charge or refining charge.  That
    overstates what a miner receives for concentrate; registered PGE offtake
    terms pay about 90% of the PGE and 85% of the Ni and Cu, less those charges
    (Cowen, Agnello & Petit 2012).
    """
    row = catalog[catalog["name"] == mineral]
    if row.empty:
        return None
    try:
        yields = json.loads(row["yields_json"].iloc[0] or "{}")
    except json.JSONDecodeError:
        return None
    if not yields:
        return None

    total = 0.0
    for element, fraction in yields.items():
        elem_price = value_per_kg(catalog, element)
        if elem_price is None:
            continue
        total += float(fraction) * elem_price
    return total if total > 0 else None
