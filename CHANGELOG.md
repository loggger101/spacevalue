# Changelog

Two numbers, and they mean different things:

    pipeline_version        the DATA contract, stamped into every row
    spacevalue.__version__  the PACKAGE release

A change that moves any number a build produces moves the data contract. A
new contract is not evidence that a number moved.

## Data contracts

### 1.26.0 - 2027-01-01

**On the Moon and Mars nothing sells for more than a new base there would pay to
make it.** `local_supply` (`"new"`, `"running"` or `"off"`) sets the limit, and
`local_supply_usd_per_kg` holds it on every in-space row, blank where the place
cannot make the commodity and in orbit. Prices move at `lunar_surface` and
`mars_surface` only, all down: at the `metals-2026-12-02` quotes, water on Mars
from $34,980/kg to $6,509 and on the Moon from $28,733 to $4,845, iron from
$56,063 to $18,416 and from $21,472 to $12,724. Nickel, cobalt, copper and the
precious metals have no local source and keep their prices, and so does anything
with carbon in it on the Moon. The rule is in [PRICING.md](PRICING.md), the plants
in `spacevalue/local_supply.py`. `"off"` gives 1.25.0's prices to the bit.

**Every mineral AsteroidCatalog 0.22.0 names has a row, and every row its
elements.** 59 rows become 88: the pure ends of the rock families (olivine, the
pyroxenes, feldspar, clay, the carbonates, silica and glass), each sold as its
family, and eight elements rock is made of, oxygen, magnesium, aluminium, silicon,
manganese, calcium, sodium and potassium. No row that was there moves by a bit.
New columns, on every row:

| column | what it is |
|---|---|
| `sold_as` | the commodity it is bought as: a pure end's family, itself otherwise |
| `elements_json` | what it is made of, by mass; empty for a family, whose ends differ |
| `rock_products_json` | what a kilogram of rock gives taken apart; empty for anything else |
| `rock_plant_kwh_per_kg`, `rock_plant_kg_per_yr_per_kg` | what that takes, for each kilogram of product |

The plant is the one `local_supply` prices a Moon base's metal by, so the two
cannot disagree. Oxygen, silicon and the alkalis carry scenario prices, and every
usefulness factor is a judgement: `spacevalue/rock.py` has them and why.

**A release has a table for the whole solar system** (`solar_system`): the seven
places in space, one after another, to the byte. It is what spacemission 0.7.0 reads
to fly to all of them in one run. `INSTALLABLE` is every name `install_release` takes.

### 1.25.0 - 2026-12-03

**The ammonia ceiling counts NH3, and the scenarios say what no buyer has
said.** One number moves:

- **Ammonia's Earth market, 1.6e11 → 1.945e11 kg/yr.** The row prices and
  caps kilograms of NH3, but the ceiling was USGS's nitrogen content; it is
  now converted at 17.0305/14.007 (rc-902). It moves `annual_market_kg` at
  Earth surface only; in space ammonia sells into the propellant share.
- **Carbonates** are dated to the MCS 2026 figure they cite (2026-02-06, was
  2025-01-31) and labelled an aggregate scenario in `ref_price_source` and
  `notes` (rc-1024).
- **`notes`** on plagioclase (grade, product and the unlimited ceiling,
  rc-1015), carbon and organics (what AsteroidCatalog's phases are, and that
  their sale is a scenario, rc-930).

Comments only, no output: a block after the class shares, "the allocations
are not orders", gives for each in-space destination what the record shows
of use, product and offers and what a buyer case would need, every
allocation and utility kept as a scenario (rc-977, rc-980, rc-1010, rc-1027
to rc-1040, rc-1048, rc-1062 to rc-1077, rc-1079 to rc-1082, rc-1085,
rc-1088 to rc-1092, rc-1099, rc-1101 to rc-1104); the Earth ceilings' 1e15
and 1e12 rows called sentinels (rc-824, rc-929), chromium's cap called ore,
not metal (rc-892), iron's pig-iron cap a substitution scenario (rc-941);
the trace metals' saleable products (rc-1055 to rc-1059), the titanium,
chromite and magnetite routes (rc-1060, rc-1086, rc-1093), graphite (rc-1087);
the taenite/kamacite ratios beside Gilmour & Herd (rc-433), Xe kamacite's
Ni (rc-1045), the 500 t LEO row (rc-381); and in `cargo.py` the recovery
scalar (rc-971) and the PGM-enrichment scope (rc-994), neither moving a
float. CITATIONS.md lists the comparators, and records that the
`metals-2026-10-07` snapshot's source and date are inherited labels
(rc-702, open).

In the re-recorded `tests/data/prices-2026-10-07/` fixtures:
`annual_market_kg` for ammonia at Earth surface; carbonates'
`ref_price_date` and `ref_price_source`; `notes` for carbon, carbonates,
organics and plagioclase; and the stamp. No price moves.

### 1.24.0 - 2026-12-03

**Six reference prices and six world-production ceilings move to USGS
Mineral Commodity Summaries 2026's 2025e figures**, the latest annual
estimate and the basis the precious- and base-metal ceilings already use
(General_Research rc-528, rc-530 to rc-533, rc-541, rc-881, rc-888, rc-891,
rc-900, rc-901, rc-920).

| row | was $/kg | now $/kg | series (MCS 2026, 2025e) |
|---|---:|---:|---|
| chromium | 11.00 | 13.01 | U.S. chromium metal, gross weight, $5.90/lb (p. 66) |
| titanium | 13.00 | 12.00 | U.S. sponge imports, landed duty-paid (pp. 196-197) |
| sulfur | 0.10 | 0.18 | U.S. f.o.b. mine and/or plant, $180/t (p. 182) |
| molybdenum | 44.00 | 51.00 | U.S. 57% Mo oxide, per kg contained Mo (pp. 130-131) |
| germanium | 2,500 | 4,100 | European, min. 99.999% metal (p. 88) |
| rhenium | 1,500 | 2,600 | 99.99% metal pellets (p. 156) |

Their `ref_price_date` is MCS 2026's publication, 2026-02-06, and
`ref_price_source` names each series. Chromium is no longer called
aluminothermic, which no source said.

| ceiling | was | now (2025e) |
|---|---:|---:|
| ammonia | 150 Mt N | 160 Mt N, plant production (p. 136) |
| chromium | 47 Mt | 51 Mt chromite ore, gross weight (p. 66) |
| titanium | 320,000 t | 370,000 t sponge (p. 197) |
| tungsten | 81,000 t | 85,000 t W content (p. 201) |
| gallium | 760 t | 900 t primary low-purity (p. 83) |
| rhenium | 62 t | 81 t mined, primary only (p. 157) |

Germanium's 140 t stays: no USGS edition publishes a world total, and its
note now calls it a scenario beside World Mining Data 2026's 150 t for 2024
(rc-542). Ammonia's price stays at its 2024 Green Markets figure (rc-921).

In the re-recorded `tests/data/prices-2026-10-07/` fixtures, the six priced
rows move `ref_price_usd_per_kg`, `ref_price_date`, `ref_price_source`,
`notes` and `terrestrial_price_usd_per_kg` everywhere. `price_usd_per_kg`
moves at Earth surface for all six, and in space for the three used there,
by exactly the terrestrial change (chromium +$2.01, sulfur +$0.08, titanium
-$1.00; at most 0.16% of the price, sulfur at LEO, and about 0.001% at
Mars surface). Germanium, rhenium
and molybdenum ship home at $0 in space either way. `annual_market_kg` moves
at Earth surface for all six ceilings and in space for the three shipped
home (gallium, rhenium, tungsten). In Earth's price order rhenium passes
silver and chromium passes titanium. A consumer valuing chromite, ilmenite,
daubreelite or the sulfides by their yields sees the element moves.

### 1.23.1 - 2026-12-03

**Rows whose figure was a scenario, a proxy or an ideal formula now say so,
beside a cited comparator. No number moves.** From General_Research's
citation candidates:

- **`ref_price_source` names the figure** on seven rows instead of the
  generic series label: gallium (USGS MCS 2025's high-purity import series,
  2024e), ammonia (Green Markets Gulf Coast FOB, 2024), phosphorus and CO2
  (scenarios with no recorded trade source), merrillite and chlorapatite
  (a phosphate-rock proxy) and hibonite (a bulk-rock sensitivity) (rc-887,
  rc-909, rc-914, rc-921, rc-1001, rc-1005).
- **`notes`** on 16 rows: those seven, with their comparators (China's 2024
  yellow-phosphorus average, the S&P and St. Johns County CO2 prices, MCS
  2026's gallium customs series and 2025e ammonia); CO2 as process feed,
  not cabin gas (rc-978); the CO2 and NH3 densities as solids of unrecorded
  source, material volume rather than a tank's (rc-975); olivine's 3.32 as a
  representative Mg-rich olivine, not the end-members' midpoint (rc-948);
  magnetite, chromite and ilmenite as ideal formulas beside the returned
  Bennu assays (rc-1096 to rc-1098); troilite, niningerite and daubreelite
  beside EH3 grain assays (rc-1042 to rc-1044); pentlandite's equimolar
  Fe-Ni formula and why it carries no cobalt (rc-989); schreibersite's
  Fe2NiP as a grade scenario (rc-1021); the two phosphates' P yields as
  ideal contained P beside L-chondrite means (rc-1041).
- **`notes`** on five more rows: olivine's 0.10 kg Fe/kg as a modelling
  assumption, not Fo90, whose ideal formula holds 0.0760 (rc-947); the
  0.07 shared by pyroxene and orthopyroxene as a scenario beside Itokawa's
  high- and low-Ca pyroxene (rc-949); carbonates' 0.44 as calcite's CO2, an
  end-member scenario beside Ryugu's and Bennu's dolomite-rich grain counts
  (rc-950); and pyrrhotite's ideal Fe7S8 as a profile with no nickel beside
  measured grains (rc-988).

Comments only, no output: molybdenum's world-production ceiling cites MCS
2026's 2025e figure (rc-869); the nickel-iron trace metals are a nominal
scenario beside Chabot & Zhang's IIIAB statistics and Hidaka et al.'s Cape
York Mo (rc-877); GEO ammonia's 0.40 beside the ATS-4 resistojet flight
(rc-976); Mars surface CO2 as Gale's measured 95.1%, distinct from the
636 Pa mean-radius reference, beside the MARCO POLO collection test
(rc-979); lunar aluminium as deferred (rc-1100); and the precious- and
base-metal world-production ceilings as mine-output scale proxies, beside
2025 supply, recycling and demand and the exchange delivery terms (rc-1030,
rc-1032, rc-1050 to rc-1054).

In the re-recorded `tests/data/prices-2026-10-07/` fixtures only
`ref_price_source` (7 rows), `notes` (21 rows) and the stamp move; every
price, yield and value column is identical to 1.23.0.

### 1.23.0 - 2026-12-03

**spacecost v0.19.0 → v0.23.0, and Mars surface prices fall about a quarter.**
Nothing in this repository's tables changed. Two spacecost changes reach the
delivered prices:

- **Mars surface $186,307 → $140,732/kg** (spacecost 0.23.0). The 0.30
  entry-to-rover fraction already discards the descent stage, so the
  separate 800 m/s landing burn after it is gone (General_Research rc-981),
  and the entry system the landing throws away is priced as heat shield,
  structure and the rest, each at its own rate, instead of all at the heat
  shield rate (rc-982). The route is now 3,600 m/s, then entry and landing.
- **LOX $0.37 → $0.327/kg** (spacecost 0.21.0) makes the tug's fuel cheaper,
  so every other in-space destination falls by under 0.001%: GTO
  $5,168.41, GEO $8,461.96, cislunar $7,236.49 (was $7,236.54, so the
  README's rounded figure is now 7,236), lunar surface $48,226.76, Mars
  orbit $9,154.07. LEO and the downlegs do not move.

In the re-recorded `tests/data/prices-2026-10-07/` fixtures two columns move,
`price_usd_per_kg` and `price_before_processing_usd_per_kg`, on the 43 rows
used in space, plus the stamp. At Mars surface those rows fall 24.5% to
26.2% (median 24.8%); at the other in-space destinations by 3e-6 to 1.1e-4 of
their price. Rows shipped home, Earth surface and LEO do not move. At Mars
surface gold, shipped home at $42,186.78, now sits above ammonia
($55,689.56 → $42,017.13) and water ($46,373.72 → $34,980.03) in the
table's price order. The `mars_surface` destination note now says powered
descent is inside the entry fraction and how the entry system is priced.
The cislunar witness in `test_cargo_market_class.py` follows the shielding
prices: $28,054,272 → $28,054,048 pooled, $32,062,025 → $32,061,769 per name.

### 1.22.1 - 2026-11-19

**The destination notes name their sources. No number moves.** The `notes`
route sentences cite the studies behind each figure: the cislunar sum as a
cross-study benchmark (NASA-CR-195527, Benson et al. 2025), the lunar route's
Apollo figures (NASA SP-4029), DRA 5.0's page for the 1-sol orbit with the
200-km comparator called a two-body calculation, and the Mars entry fraction's
MSL and Perseverance ratios (General_Research rc-769 to rc-771). The 28.5 deg
GTO plane is called a reference scenario (rc-604), and the nickel-iron row's
analogue is called analyst-selected (rc-815).

In the re-recorded `tests/data/prices-2026-10-07/` fixtures only `notes` and
the stamp move; every price, yield and value column is identical to 1.22.0.

### 1.22.0 - 2026-11-18

**`ref_price_source` says what each reference price is. No number moves.**
Until now every reference row carried "USGS/LME/mineralogy reference", which
read as a quote for rows that have none (General_Research rc-455, rc-456,
rc-589 to rc-595, rc-621 to rc-623). Now a row with no reference price says
it has no direct quote and is unpriced on the Earth route by design, any
value being its yields at refined-element prices, a gross contained-element
proxy (20 rows: the Fe-Ni alloys, magnetite, chromite, ilmenite, troilite,
schreibersite, the sulfides and the rare PGM phases). The five bulk silicates'
$0.05/kg is labelled an engineering placeholder. Every other row keeps the
series label.

In the `tests/data/prices-2026-10-07/` fixtures, which are re-recorded, only
`ref_price_source` (those 25 rows) and the stamp move; every price, yield and
value column is identical to 1.21.0.

### 1.21.0 - 2026-11-12

**spacecost v0.14.0 → v0.17.1, and the delivery chains move.** Nothing in this
repository's tables changed. The delivery and downleg prices come from spacecost,
and two of its 0.16.0 changes reach them:

- **LOX $0.20 → $0.37/kg** (spacecost rc-185). The tug's fuel costs more, so
  the delivered price of every in-space destination rises: cislunar $7,236.54
  to $7,237 (rounded), lunar surface to $48,227, Mars surface to $186,307. LEO,
  GTO, GEO and Mars orbit round the same.
- **A recovery is one charge per batch** (spacecost rc-254), so every downleg
  falls: 0.02% to GTO, 0.16% LEO, 0.57% cislunar, 1.1% Mars orbit, 1.7% GEO,
  2.7% lunar surface and 4.5% Mars surface.

In the `tests/data/prices-2026-10-07/` fixtures, which are re-recorded, three
columns move: `price_usd_per_kg`, `price_before_processing_usd_per_kg` and
`downleg_cost_usd_per_kg`. Earth surface does not move. Rows used in space
rise by a median of 5e-6 (Mars surface) to 7e-4 (LEO) of their price. Rows
shipped home rise by as much as the downleg fell: up to 12% at GEO, lunar and
Mars surface, where the downleg is large beside the price. At Mars orbit water
and palladium swap places in the table's price order.
The cislunar witness in `test_cargo_market_class.py` follows the shielding
prices: $28,053,387 → $28,054,272 pooled, $32,061,014 → $32,062,025 per name.

### 1.20.0 - 2026-11-10

**The stale static prices are re-reviewed on one date** (General_Research rc-302
to rc-308, rc-313, rc-324, rc-325). Each row now uses the latest figure of a
public series, dated by the new `_REF_PRICE_AUDIT_DATE`, 2026-11-10. Cobalt,
osmium and the bulk rows were not re-reviewed and keep 2026-05-29.

| row | was $/kg | now $/kg | source now |
|---|---:|---:|---|
| nickel | 18.806 | 15.436 | World Bank Pink Sheet, Oct 2026 average |
| copper | 13.543 | 14.508 | World Bank Pink Sheet, Oct 2026 average |
| gold | 145,506 | 130,335.9 | Umicore 10am indication, $4,053.90/oz |
| silver | 2,436.5 | 1,675.1 | Umicore 10am indication, $52.10/oz |
| platinum | 61,472.2 | 50,219.5 | Johnson Matthey base, $1,562/oz |
| palladium | 43,853.6 | 33,629.7 | Johnson Matthey base, $1,046/oz |
| rhodium | 320,000 | 302,217 | Johnson Matthey base, $9,400/oz |
| iridium | 257,206 | 324,722.5 | Johnson Matthey base, $10,100/oz |
| ruthenium | 56,263.8 | 61,086.4 | Johnson Matthey base, $1,900/oz |
| tungsten | 45 | 353.10 | SMM APT, Rotterdam, 2026-11-05, midpoint $2,800/mtu, as contained W |
| iron | 0.319 | 0.319 | kept: USGS 2025 annual is still the latest national figure |

Johnson Matthey and Umicore figures are for 2026-11-10 (Johnson Matthey's in New
York). Gold, silver, platinum and palladium were LBMA prices, but LBMA's daily
prices are no longer public. Umicore's figures are indications, not fixings.
Tungsten keeps its old method, APT per contained kilogram of W, which is not a
refined-metal price.

**In the recorded build, only rows without a quote move.** The
`tests/data/prices-2026-10-07/` fixtures are re-recorded. Gold, silver,
platinum, palladium and copper keep their 2026-09-29 closes, so only their
`ref_price_usd_per_kg` column moved. Iridium, rhodium, ruthenium, nickel and
tungsten are priced off the reference column, so their prices moved at every
destination. Iridium rose 26%, ruthenium 9%, rhodium fell 6% and nickel 18%. On
Earth, tungsten went from $45 to $353.10. Rows priced by their yields did not
move.

### 1.19.0 - 2026-11-04

**One in-space demand class is one market** (rc-261). No price, ceiling or demand
total moves. Every table gains `market_id`, naming the allowance each row spends:
`in-space shielding`, `in-space structural`, `in-space chemical` or
`in-space propellant` for a commodity sold at an in-space destination, and the
commodity's own name for one shipped to Earth or sold at `earth_surface`, whose
world markets stay separate. At cislunar, 59 rows are 20 markets.

`annual_market_kg` gives every row of a class the class's whole share of one
import budget, and each row spent its own copy. 20 t of olivine and pyroxene sold
at full price into a 15 t/yr shielding market, $32.06M; on one allowance at the
default surplus fraction it is 15 t full and 5 t discounted, $28.05M. The
`tests/data/prices-2026-10-07/` fixtures are re-recorded with the column and the
stamp; only those two moved. An already published release is unchanged, reads as
it did, and keeps a market per name; the next `prices-*` release carries this.

### 1.18.0 - 2026-11-04

**A price release moves, and no quoted price does.** Built from the same closes,
the five quoted metals and every price derived from them are unchanged. What
moves is this, from General_Research's candidates, and the eight fixtures in
`tests/data/prices-2026-10-07/` were re-recorded with it. An already published
release is unchanged; the next `prices-*` release carries all of it.

- **Market depth** (`annual_market_kg`, shipped-to-Earth ceilings): osmium 1,000
  to 500 kg/yr (rc-125; the IPA/SFA factsheet, about 500-550 kg/yr over 2024-25),
  gold 3.0e6 to 3.3e6 (rc-147), nickel 3.6e9 to 3.9e9 (rc-148), palladium 2.1e5
  to 1.9e5 (rc-149), platinum 1.8e5 to 1.7e5 (rc-150), copper 2.2e10 to 2.3e10
  (rc-151), each USGS MCS 2026 mine production; chromium 4.4e10 to 4.7e10
  (rc-152) and titanium 3.0e8 to 3.2e8 (rc-153), MCS 2025.
- **Reference prices**: gold 150,000 to 145,506 USD/kg (rc-142) and palladium
  48,000 to 43,853.6 (rc-141), the LBMA prices on the table's own reference date,
  2026-05-29. Both are quoted metals, so a snapshot build does not price from
  them; they are what a build with no quote falls back on.
- **Notes and metadata**: the cited notes of osmium (rc-126), cobalt (rc-143),
  plagioclase (rc-145) and iron (rc-146), pyroxene's formula to
  `(Mg,Fe,Ca)2Si2O6` (rc-242), and the coplanar GTO burn in GEO's destination
  note to 1,477 m/s, so the launch site's latitude costs 359, not 358 (rc-177;
  a comparison, not a term in the price).
- **`live_price_date` on a live metals.dev build** (rc-267): the provider's
  `timestamps.metal` as a UTC day, then a root `timestamp`, then the older `date`
  and `timestamp_iso`. The fetch day was stamped on a quote that did not say
  otherwise, and `timestamps.currency` is never read. A payload with none of
  these leaves the date blank and says so; `catalog_date` stays the build's.

### 1.17.0 - 2026-10-26

**No number moved.** Built from the same closes, every table is the one data
contract 1.16.0 wrote, apart from the stamp. What changed is where prices can
come from and what a table's date means:

- `quote_snapshot` prices the metals from a recorded snapshot in
  `spacevalue/quotes/`, and a table built from one is dated by the day its
  quotes were recorded (`catalog_date`), not the day it was built.
- `use_yfinance` defaults to False: a build with no snapshot prices the five
  quoted metals at their reference rows and touches no network.
- metals.dev is not consulted in a recorded build, even with a key.

1.16.0 and every contract before it are economicspace's: its versions.md,
"Stage 2 changelog", is the record, and this repository's git history is the
code.

## Package releases

### 0.12.0 - 2027-01-01

Data contract **1.26.0**, above. New: `spacevalue.local_supply`, and
`MineralValueConfig.local_supply`. New too: `spacevalue.rock`. The fixtures are re-recorded: the two surfaces'
prices and their basis where the limit moves them (no route changes), the new
columns and rows, and the stamp. `prices-2026-12-02d` is the first release built with
this one: the same `metals-2026-12-02` closes as `prices-2026-12-02c`, nine tables, and
the limit and the new rows in them.

### 0.11.0 - 2026-12-25

The contract stays **1.25.0** and every fixture reproduces unchanged:
`prices-2026-12-02c` is still the price release.

**A published release installs from here.** `install_release`, or `spacevalue
install <tag> <destination> -o <folder>`, downloads it, holds every byte to the
manifest and puts one table where a run reads it; until then nothing it replaces
is touched. This was economicspace's Stage 2, and it leaves the same nine files
and the same record behind, byte for byte. New here: a manifest that names a file
outside the release's own folder is refused.

**spacecost is held by what a delivery costs, not by its version.** Three
releases (0.8.7, 0.9.2, 0.10.1) existed only to name a newer spacecost that
moved no price here. `catalog._FREIGHT_USD_PER_KG` has the costs these prices are
written at, and a spacecost that gives others is refused at import. It is an
extra now, `spacevalue[freight]`: a plain requirement would look on PyPI, where it
is not.

**Why a kilogram is worth what it is** is [PRICING.md](PRICING.md), from
spacemission's MODEL.md. `tests/test_docs.py` derives every number in it.

**Breaking:**

- `spacevalue.cargo`, its Rust (`spacevalue_cargo_rs`) and its tests are gone.
  They are in spacemission 0.2.0, and compute what they did.
- `pip install spacevalue` without `[freight]` brings no spacecost.
- The `live` extra no longer names requests, which the package needs itself.
- `import spacevalue` loads the catalog again: loading it on first use was for
  the runs that wanted `cargo` alone.

### 0.10.1 - 2026-12-25

0.10.0 on the spacecost everything else here is pinned to, and the package the
price release `prices-2026-12-02c` is built from. The contract stays **1.25.0**
and every fixture reproduces unchanged.

- spacecost `v0.23.0` to `v0.24.0`, as 0.9.2 below did on its branch: xenon's
  tank, which no price here reads. 0.10.0 names `v0.23.0` exactly, so it cannot
  be installed beside a consumer that pins `v0.24.0`.
- `prices-2026-12-02c` is priced from the same `metals-2026-12-02` closes as
  `prices-2026-12-02b`, so what differs between the two is the contracts from
  1.23.1 to 1.25.0. In space no price moves by more than 0.16% (sulfur at LEO).
  All eight tables are the same bytes built on pandas 3.0.5 and on 3.1.2.
- `cargo.py` is 0.9.2's but for comments, and the Rust beside it is the same.
- The consumer contract lists what spacemission and spacesheet read since they
  left economicspace, and the comments that named its files name theirs.
- samebytes v0.6.0 in the test extra and in CI's `hooks` job.

### 0.9.2 - 2026-12-21

Pin only, on the `v0.9.x` branch: spacecost `v0.23.0` to `v0.24.0`. That
release gives xenon the tank Dawn flew, which no price here reads, so the data
contract stays **1.23.0**, every fixture reproduces unchanged, and
`prices-2026-12-02b` is still this package's price release. It exists because
the dependency names an exact tag: a consumer pinning spacecost `v0.24.0`
beside spacevalue `v0.9.0` could not be installed in one resolve. Cut from
`v0.9.0` and not from `main`, whose 0.10.0 moves prices. There is no 0.9.1:
two commits on `main` carry that number in their titles and were never tagged.

### 0.10.0 - 2026-12-03

Data contracts **1.23.1**, **1.24.0** and **1.25.0**, above; 0.9.1 was
never tagged and is folded in here. 1.25.0 converts the ammonia ceiling to
NH3 mass and labels the in-space allocations and Earth product routes as
scenarios beside their comparators. 1.24.0 moves six reference prices and six
world-production ceilings to USGS MCS 2026's 2025e figures, with the
fixtures re-recorded; `_MCS_2026_DATE` dates those price rows. 1.23.1 moved
no number: notes, `ref_price_source` labels, comments and CITATIONS.md from
33 General_Research candidates and part of two more (rc-672, rc-975). `_SOURCE_BY_ROW` holds the row-specific source labels, asserted at
import to name only priced rows, and `tests/test_tables.py` checks each
labelled row carries its own. CITATIONS.md adds the comparators' full
references and records what Johnson Matthey's FAQ says of its base prices
(sponge form, four settings a weekday, reuse by written consent; rc-672,
still open). The README pins `v0.10.0` and its download example names
`prices-2026-12-02b`, the latest published release (contract 1.23.0);
economicspace sees these numbers once a `prices-*` release is built from
this tag.

### 0.9.0 - 2026-12-03

Data contract **1.23.0**, above: spacecost is pinned at `v0.23.0`, was
`v0.19.0`, and its Mars surface chain moves every price used in space at Mars
surface; the other in-space destinations move by under 0.001%. The fixtures,
the README's delivered prices and the cargo witness are re-recorded with it,
and the README pins `v0.9.0`. The only code change is the `mars_surface` destination note,
which read the landing burn spacecost no longer has. economicspace sees this
once it repins this tag and a `prices-*` release built from it.

### 0.8.10 - 2026-12-02

A new quote snapshot, `metals-2026-12-02`, recorded with `spacevalue quotes
record` from the 2026-12-01 closes: gold $3,627.70/oz (was $4,007.90 on
2026-10-23), silver $42.80, platinum $1,294.80, palladium $882.80, copper
$5.504/lb. It is the source of `prices-2026-12-02`, the first price release
whose manifest names its source commit (0.8.8). Built here from it, all eight
tables pass `check-release`. The README pins `v0.8.10` and points its
download example at `prices-2026-12-02`. Data contract unchanged at 1.22.1;
the model moves no value, and the fixtures and older snapshots are untouched.

### 0.8.9 - 2026-12-01

`spacevalue quotes record` refuses, exit 1, unless the package runs from a
git checkout of itself. It writes into the package's own `quotes/` folder,
which for an installed copy is site-packages: there it fetched the closes,
wrote the snapshot and its SHA256SUMS line, printed "wrote ..." and exited
0, and the file was never committed, though a release is built only from a
committed snapshot. The README says to record in a clone. A dry run of
"publish prices" on main confirmed 0.8.8's provenance step: the manifest
built there names main's head commit, clean. Data contract unchanged at
1.22.1; no value moves.

### 0.8.8 - 2026-12-01

A manifest's `source_commit` names the commit that built it. Every release
through `prices-2026-11-20` says `""` there: the publish workflow installed
the package as a wheel, so the build ran from site-packages, outside any
checkout. The workflow now installs it editable, and a new step fails the
run unless the manifest names `$GITHUB_SHA` with a clean tree. A commit is
recorded only when the checkout's top level holds the package, so a copy
installed in another project's `.venv` no longer reports that project's
HEAD. Both manifests (`release` and `build`) gain `source_dirty`: true when
tracked files differ from the commit, null when there is no checkout. The
published releases keep their manifests; `package_version` (0.7.0 and 0.8.7,
both tagged) is what traces them.

A live quote that is not a finite price above zero is skipped with a WARN,
the rule spacecost already holds a recorded snapshot to. Before, a metals.dev
payload of gold `0` priced gold at $0/kg, platinum `-5` priced it below zero,
and silver `"NaN"` left the reference price under a `metals.dev:silver`
label, all with the run ending "COMPLETE"; a yfinance close took the same
path. The reference row now prices that metal. No snapshot can hold such a
close, so no table built from one moves.

`check-release` also fails a table for a destination the package does not
price; it checked only that none was missing. The README no longer says
every destination has the same columns: `earth_surface` has none of the seven
in-space ones (`value_route` among them), and a test now holds the list.
`apply_delivery_destination`'s platinum example is the seed build's figures.

`spacevalue build --live` and `show --live` exit 1, with a FAIL line on
stderr, when no live quote came back; the table is still written. Before, a
machine without yfinance got exit 0 and, under `-q`, no word at all, and the
build manifest said `"live_quotes": true` over reference prices only. That
manifest now also carries `quoted_rows`, the rows a quote priced: what came
back, beside what was asked. The library is unchanged: a pipeline stage
still carries on with reference prices and says so in its banner. The
README's install lines pin `v0.8.7`; they named `v0.5.0`, data contract
1.19.0.
Data contract unchanged at 1.22.1; no value moves. Rebuilt from
`metals-2026-10-07`, all eight tables equal `prices-2026-11-20` byte for byte.

### 0.8.7 - 2026-11-20

spacecost repinned from `v0.17.1` to `v0.19.0` (its data contract 1.28.0:
bottled-gas densities, excavation and handling energy, notes). Data contract
unchanged at 1.22.1; no value moves. Rebuilt from `metals-2026-10-07`, all
eight tables match `prices-2026-11-12` in every price, yield and value
column: none of the rows that moved feeds a delivery chain. Only
`ref_price_source`, `notes` and the contract stamp differ, as 1.22.0 and
1.22.1 already said.

### 0.8.6 - 2026-11-19

`spacevalue build` now writes `<table>.manifest.json` beside the CSV: package
version, data contract, catalog date, destination, quote snapshot (or live),
source commit and the CSV's sha256, with `release_tag` null because a
standalone build is not a release (General_Research rc-776). `release` is
unchanged. Data contract unchanged at 1.22.1; no value moves.

### 0.8.5 - 2026-11-19

Comments and CITATIONS.md only; data contract unchanged at 1.22.1. The
carbon-dioxide Earth market ceiling, 230 Mt/yr, is total CO2 use (IEA 2019),
not merchant sales (about 30 Mt/yr, S&P Global 2025), and is no longer
labelled merchant; the owner chose the total-use boundary (General_Research
rc-526). No value moves.

### 0.8.4 - 2026-11-19

Comments and CITATIONS.md only; data contract unchanged at 1.22.1. CITATIONS.md
maps the phase densities to the Handbook of Mineralogy sheets, Remo 1993 and
Agrawal et al. 2016, with Agrawal's troilite printed as FeSi and left
unreconciled (General_Research rc-855, rc-856). The water utility comment no
longer calls electrolysis the only processing step: it names the hydrolox and
resistojet routes, with AQUARIUS and HYDROS-C cited (rc-864). No value moves.

### 0.8.3 - 2026-11-19

Comments only; data contract unchanged at 1.22.1. The four water utility
factors are called scenarios with no destination-matched derivation, and their
linear effect on water's price is stated (General_Research rc-823); the
silicates' composite 0.25 is called a scenario whose non-shielding part no
source quantifies (rc-296). No price, yield or value moves.

### 0.8.2 - 2026-11-19

Comments and CITATIONS.md only; data contract unchanged at 1.22.1. The
nickel-iron PGM split is called analyst-selected, with Wright & Fleischer's
30 ppm siderite total located (p. A1, Table 15) and each named source's
scope stated (General_Research rc-835); Cowen, Agnello & Petit (2012), cited
in `implied_element_value()`, gains a full entry (rc-849). No price, yield
or value moves.

### 0.8.1 - 2026-11-19

Data contract **1.22.0 → 1.22.1**: destination and nickel-iron `notes` only
(see the contract entry above), CITATIONS.md gains the route studies, and
`rust/README.md` calls its speed row an informal timing (General_Research
rc-765). No price, yield or value moves.

### 0.8.0 - 2026-11-18

Data contract **1.21.0 → 1.22.0**: the reference rows' `ref_price_source`
column is now set per row (see the contract entry above), and the fixtures
are re-recorded for that column and the stamp. No price, yield or value
moves. Nothing reaches economicspace until a `prices-*` release is built on
it and Stage 2 repins.

### 0.7.3 - 2026-11-18

Data contract 1.21.0, unchanged, and **no number moves**: comments in
`catalog.py`, CITATIONS.md and `__version__`; `catalog.py` parses to the same
AST. Applies General_Research rc-523, rc-524, rc-527, rc-529 and rc-602, which
ask what each world-production ceiling and the earth-surface water price
stand on.

- Silver's 26,000 t is USGS MCS 2026's 2025e mine output (rc-523).
- Iridium, rhodium and ruthenium have no recorded edition and MCS does not
  report them singly: rounded scenarios, beside Johnson Matthey's 2025
  primary supply (rc-524).
- Sulfur's 83 Mt is not the group's MCS 2025 figure (85 Mt); it sits about
  1% under MCS 2026's 83.9 and 84.0 Mt and is kept (rc-527).
- Elemental phosphorus's 1 Mt is a scenario inside JRC's 900-1,200 kt/yr
  estimate (rc-529).
- The earth-surface water price is a scenario; Omaha MUD's industrial tariff,
  $0.000694/kg at the marginal rate, is one comparator (rc-602).

### 0.7.2 - 2026-11-18

Data contract 1.21.0, unchanged, and **no number moves**: CITATIONS.md, one
comment in `catalog.py` and `__version__`. `catalog.py` parses to the same AST.
Applies General_Research rc-664, rc-787, rc-788, rc-796 and rc-800 to rc-803,
which ask for the full reference behind sources the code already cites.

- The grouped "Comparators beside `IN_SPACE_UTILITY`" paragraph becomes one
  entry per source, with title, authors, report number, NTRS identifier, link
  and the page each comment uses: Roberts et al. 2023 and the ISAM State of
  Play 2026 (p. 266), Kim et al.'s TP-3473 (Fig. 15), Lewis 1992 and Morren et
  al. 1987, the ammonia arcjet and habitat-nitrogen reports, Franco et al.
  2019, Moses & Bushnell 2016, Lewis 2016, Wade 1989, Zeitlin et al. 2015,
  Abney et al. 2026 and Grugel 2008. Each is scoped to the claim beside it.
- Abney et al.'s sulfur-poison statement is on PDF p. 2, not p. 4 as the
  sulfur comment said (rc-802).
- The osmium production row's IPA/SFA factsheet (rc-664) and Howard 2021's
  DSEV comparator beside the `leo` ceiling (rc-788) are listed.

### 0.7.1 - 2026-11-17

Data contract 1.21.0, unchanged, and **no number moves**: nothing under
`spacevalue/` changed except `__version__`. This adds `rust/`, a Rust copy of
`cargo.py`'s knapsack (`optimal_payload_mix`, `_hold_refining`,
`_capped_sale_value`) for economicspace's `es_core` to link, and an optional
binding of it, `spacevalue_cargo_rs`. `spacevalue` never imports either.

- `rust/cargo_core` (plain Rust) is the port; `rust/cargo_py` (PyO3) binds
  it. The binding is a separate package, installed from this tag with
  `pip install "spacevalue_cargo_rs @ git+https://github.com/loggger101/spacevalue@v0.7.1#subdirectory=rust/cargo_py"`
  (it needs a Rust toolchain). It is not a `spacevalue` extra, which would
  make every install of the package need one.
- `tests/test_cargo_rust.py` holds the binding to the Python bit for bit
  (the golden replay, and fuzzed calls with exceptions compared); it skips
  without the binding unless `SPACEVALUE_REQUIRE_RUST=1`.
- CI's new `rust` job, on the three hosts and Python 3.13 and 3.14: the
  planted build (`planted_knapsack_defect`) failing all six Rust tests, the
  good binding installed as a consumer installs it, and the whole suite with
  it. A knapsack change made only in `cargo.py` now fails here. There is no
  `cargo test` step: `cargo_core` has no Rust tests, only the comparison with
  `cargo.py` through the binding.

### 0.7.0 - 2026-11-12

Data contract **1.21.0**, above: spacecost is pinned at `v0.17.1`, was
`v0.14.0`, and its delivery chains move every in-space price and every downleg.
The fixtures, the README's delivered prices and the cargo witness are
re-recorded with it. No code here changed. economicspace sees this once it
repins this tag and a `prices-*` release built from it.

### 0.6.2 - 2026-11-12

Data contract 1.20.0, unchanged: comments, one `cargo.py` docstring and this
file only, and **no number moves**. `catalog.py` parses to an identical AST,
and `cargo.py` differs only in that docstring. Thirty-three General_Research
citation candidates. Each asked for the basis of a judgement value. None found
a like-for-like source, so each comment now says the value is a scenario and
names the nearest comparator.

- **In-space utility** (rc-424 to rc-431, rc-447, rc-450, rc-454, rc-472,
  rc-473, rc-483): structural metals beside NASA's in-space metals maturity
  and ESA MELT; the volatiles and chemicals beside arcjet, habitat-nitrogen,
  Sabatier and CELSS figures; the detailed phases called inherited proxies.
- **Demand shares** (rc-432): no source splits an import budget by class.
- **Processing energy** (rc-434, rc-437 to rc-443, rc-452, rc-453): each row
  an engineering scenario per kg of raw feed, beside its nearest comparator.
- **Energy cost** (rc-482): the 15 years assume full output; cost scales as
  1/availability.
- **Reference rows** (rc-508 to rc-513): carbon, organics, spinel,
  phyllosilicates and oxides prices are scenario anchors; cohenite is valued
  as Fe and Ni only; the native-PGM and awaruite yields are scenarios.
- **`saturation_price_multiplier`** (rc-507): ε is the caller's scenario; no
  PGM demand elasticity is measured.

Not here: rc-455 and rc-456 change the published `ref_price_source` label,
which moves the data contract; rc-433 is a value and rc-484 a new routing
method.

### 0.6.1 - 2026-11-10

Data contract 1.20.0, unchanged: comments and this file only, and **no number
moves**. Three General_Research judgement candidates. Each value stays, and
its comment now names the comparator that questions it.

- **`geo` 44,600 kg/yr** (rc-290): the 613-payload count stays as dated
  (GCAT, Jan 2026). In Nov 2026 the count is 585 or 602 in CelesTrak, by rule,
  and 524 in GCAT, so no catalog-and-rule pair is chosen yet.
- **`leo` 500,000 kg/yr** (rc-381): NASA's DSEV Mars concept annualises to
  1,404 t/yr, one architecture's modelled capacity, not a market.
- **Silicate utility 0.25** (rc-296): a composite of shielding, feedstock and
  market judgement. As shielding alone, regolith is within ~1.2x of water
  (NASA TP-3473 Fig. 15), so the 4:1 gap is not shielding physics.

### 0.6.0 - 2026-11-10

Data contract **1.20.0**, above: the static prices are refreshed, and
economicspace sees none of this until it repins. The release also cites sources
for eight General_Research citation candidates. Those values stay, and each
comment now says what kind of number it is and what it can be compared with.

- **Processing energies.** Iron-family 5.0 kWh/kg sits beside hydrogen DRI's
  3.48 (rc-366), and titanium's 20 beside FFC's measured 17–21.5 (rc-389).
  Silicates' 1.0 is a low-energy scenario: sintering lunar simulants took
  19–27 kWh/kg (rc-390). Phosphorus's 8.0 sits beside the P4 furnace's 14
  (rc-394). Carbonates' ~0.5 kWh/kg is calcination's theoretical minimum, not
  a kiln's measured use (rc-395).
- **Demand ceilings.** `gto` is an idealised scenario, since its three sources
  are not one cohort (rc-393). `mars_orbit` and `mars_surface` cite NASA's
  notional "100s" and "10's" of t/yr as order-of-magnitude anchors, with the
  values unchanged (rc-391, rc-392).

### 0.5.0 - 2026-11-05

Data contract 1.19.0, unchanged: **no number moves**, and `tests/test_cargo_golden.py`
holds. economicspace sees none of this until it repins.

- **`sold_as_is(mineral_df, phases=None)`** (rc-279, the spacevalue half). With
  the refinery flown, `_phase_terms` picks a route on Stage 2's net prices, whose
  fixed deduction stands in for a plant the mission then really pays for, so a
  mission search never sees the other route. This returns a copy of the table
  whose phases sell as they are, for a consumer to evaluate beside the original
  and keep the better mission on its own objective. On the LEO fixture magnetite
  goes from refined to as-is, at a lower price and a lower energy. The original
  table keeps its route. economicspace's search of the two is not built: it needs
  this release pinned, which needs a `prices-*` release at this contract.

### 0.4.0 - 2026-11-04

Data contract 1.19.0, above. economicspace sees none of this until it repins,
and the shared markets need a `prices-*` release at that contract as well.

- **`phase_market_key` reads the table's `market_id`**, through `market_table`,
  which now returns a `MarketTable`: the same dict, with `.ids` beside it. Every
  consumer that already pools on the key pools by class without changing.
- **A pooled allowance goes to the dearer phase first** in `_capped_sale_value`.
  The allowance is settled ahead of the sum, and the sum keeps its order, so a
  sale nothing pools gives the same bits. `optimal_payload_mix` needed no change:
  its walk is already in price order, and its result matched an independent
  linear program on 6,000 random loads with shared allowances, ties and tiers.
- **A body with no named fraction is all residual** (rc-263). The residual floor
  required some named mass, so a wholly Unknown composition was worth 0 while a
  silicate fraction of 1e-12 earned the whole floor. `asteroid_bulk_value_usd_per_kg`,
  `asteroid_phase_table` and `asteroid_best_phase_usd_per_kg` now give it the
  bulk-silicate quote, as one phase carrying the silicates ceiling. A negative
  sum, a malformed row, is unchanged, and a value is not a measurement: Unknown
  stays Unknown, and a body with no mass or density is still declined.

### 0.3.0 - 2026-11-04

Data contract 1.18.0, above. Besides that:

- `spacevalue check-release` holds a release to its snapshot, not just to its
  own checksums. Every quote the manifest declares must match the snapshot in
  all five fields, each once and in any order, where it compared a set of ticker
  and close (rc-276). Every quoted metal must appear once, with its quote's
  source and date and the price its close implies, and carry the price
  `in_space_price_usd_per_kg` gives it, where it counted five non-blank sources
  (rc-277). No frozen snapshot changed.
- `asteroid_refinery`'s composition memo works (rc-243). The loop over phases
  overwrote the composition key with a phase name, so the memo was never filled,
  and a composition `_composition_key` declines reached the write with nothing
  bound. **No float moves**: `tests/test_cargo_golden.py` holds unchanged.
- `mineral_to_element_value` and `_mineral_implied_value` say what they assume:
  refined metal at refined prices, with no payable fraction, treatment or
  refining charge (rc-121). The value is unchanged.

### 0.2.0 - 2026-10-26

economicspace's cargo valuation moves here, and no number moves: no price,
and none of economicspace's results. The data contract stays 1.17.0, since a
price build is untouched.

- `spacevalue.cargo`: what a hold of asteroid ore is worth and how much a
  market takes. The mineral and phase walk, the inseparable phases, the flown
  refinery, the composition memo, the market ceilings and the payload knapsack,
  moved from economicspace's Stage 4 (`modules/calc.py`, calc 1.32.0)
  VERBATIM: the module's body is byte-identical to calc's span, comments
  included, and every definition's AST is unchanged. The market-model names
  and their validator stay in calc, which owns the config they validate.
- `import spacevalue` no longer imports the catalog or spacecost: every public
  name resolves on first use (PEP 562). A Stage 4 worker imports
  `spacevalue.cargo` at spawn, and it imports nothing else from here.
- `tests/test_cargo_golden.py` replays a seeded sample of real calls across
  that seam, recorded in calc 1.32.0 over thirteen cells that reach every
  market model and every phase and refinery path, and demands the same bits.
  A failure there is a change to economicspace's results. On the recording
  host (Windows) every call is held to the bit; macOS's C library rounds `pow`
  differently, and two elasticity-multiplier calls come out one ulp away, so
  off that host the one function that calls `pow` is held to one ulp and
  everything else still to the bit (Linux matches Windows exactly). Its codec ships as
  `spacevalue._cargo_codec`, so economicspace's recorder
  (`campaign/cargo_golden.py`) and this test share one copy.
- The consumer contract names the twenty-five `spacevalue.cargo` names calc
  imports.
- README: a "What a row holds" section naming the columns most readers want,
  held to the fixture's header by `tests/test_docs.py`, and how to read a
  release's CSV with pandas without installing anything.
- pyproject: the Python versions CI runs, an Issues link, and economicspace's
  link no longer labelled "Upstream", since it is the consumer.

### 0.1.0 - 2026-10-26

The first release, split out of economicspace, where this was Stage 2
(`modules/mineral_value.py`). The file's history comes with it.

- `spacevalue.catalog`: the reference table, the eight destinations, in-space
  utility and demand, and `build_mineral_value_catalog`, which writes one
  destination's table.
- `spacevalue.release`: `build_release` writes all eight from one snapshot
  plus `manifest.json`; `check_release` is the gate a release must pass before
  it is published.
- Two metal snapshots: `metals-2026-10-07`, the closes recovered exactly from
  economicspace's tables of that date, and `metals-2026-10-26`, the first
  recorded at the time (the closes of 2026-10-23).
- The command line: `show`, `build`, `release`, `check-release`, and
  `quotes list|check|record`.
- No longer at import: installing packages, printing, creating a directory,
  a global warnings filter, pandas display options.
- Depends on spacecost v0.14.0, which carries the delivery chains, the launch
  price and the snapshot code (`spacecost.quotes`).
- Requires Python 3.12. Before 3.12, `sum()` over floats was not compensated,
  and the iron yields of taenite and tetrataenite, which are sums, came out one
  bit different; CI found it on its 3.9 legs. The tables are the 3.12+ answer,
  which is the one economicspace measured on.
- The proof: built from `metals-2026-10-07`, all eight destinations equal
  economicspace's mineral_value 1.16.0 fed the same closes, and the seven it
  froze at 1.15.0 match those files byte for byte once the stamp is swapped.
  The eight tables are committed in `tests/data/prices-2026-10-07/` and
  rebuilt by the suite.
