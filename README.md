# spacevalue

What a kilogram of asteroid material is worth, and where it is sold. For each
of eight places you could deliver it, a table of every mineral and element an
asteroid composition can name, with its density, what it yields when refined,
and its price there.

The place matters more than the material. Platinum sells for tens of
thousands of dollars a kilogram on Earth, but nobody at a fuel depot in lunar
orbit wants it, so there it is worth only what it fetches flown home, less the
trip. Water is worth a tenth of a cent on Earth and thousands of dollars in
orbit, because every kilogram already up there is a kilogram nobody has to
launch.

```bash
pip install "spacevalue[freight] @ git+https://github.com/loggger101/spacevalue@v0.12.0"
```

`[freight]` brings [spacecost](https://github.com/loggger101/spacecost), which
the prices cannot do without. Leave it out only where another requirement
already installs one: any release of it will do that costs a delivery the same,
and one that does not is refused on import.

```python
import spacevalue

cfg = spacevalue.MineralValueConfig(delivery_destination="cislunar",
                                    quote_snapshot="metals-2026-10-07")
table = spacevalue.build_mineral_value_catalog(cfg)   # also writes the CSV
table[["name", "price_usd_per_kg", "value_route"]].head()
```

```bash
spacevalue show cislunar --quotes metals-2026-10-07 -n 10
spacevalue build leo --quotes metals-2026-10-07 -o out/
spacevalue release --quotes metals-2026-10-07 -o dist/   # all eight + manifest
spacevalue quotes list
```

Or skip the code and download a table. Every
[release](https://github.com/loggger101/spacevalue/releases) tagged
`prices-YYYY-MM-DD` carries all eight as CSVs, which pandas reads straight
from the release:

```python
import pandas as pd

url = ("https://github.com/loggger101/spacevalue/releases/download/"
       "prices-2026-12-02c/mineral_value_catalog.cislunar.csv")
table = pd.read_csv(url)
```

## Contents

- [The eight destinations](#the-eight-destinations)
- [How a price is made](#how-a-price-is-made)
- [What a row holds](#what-a-row-holds)
- [Prices come from recorded quotes](#prices-come-from-recorded-quotes)
- [Price releases](#price-releases)
- [Two version numbers](#two-version-numbers)
- [The judgement in it](#the-judgement-in-it)
- [Layout](#layout)
- [Where it came from](#where-it-came-from)
- [Citations and licence](#citations-and-licence)

## The eight destinations

What one kilogram already at each place saves its buyer, which is the launch
it replaces. These are derived, not typed: [spacecost](https://github.com/loggger101/spacecost)
flies a kilogram from LEO through each destination's chain of burns, on the
cheapest LEO price a buyer can book, and adds the stages the chain throws away.

| destination | launch cost avoided, $/kg | what gets you there from LEO |
|---|---:|---|
| `earth_surface` | 0 | nothing: it is sold at its terrestrial price |
| `leo` | 2,555 | the launch itself |
| `gto` | 5,168 | 2,455 m/s |
| `geo` | 8,462 | 4,291 m/s |
| `cislunar` | 7,236 | 3,600 m/s to a lunar-vicinity depot (NRHO) |
| `lunar_surface` | 48,227 | 6,100 m/s, all of it propulsive |
| `mars_orbit` | 9,154 | 4,500 m/s to a 1-sol staging orbit |
| `mars_surface` | 140,732 | 3,600 m/s, then entry and landing |

The two surface figures are lower bounds. They price industrial-scale
transport with no development cost and no cadence limit. Real lunar delivery
today costs far more: a commercial lander charges on the order of $1M/kg.
`tests/test_docs.py` holds this table to the code. The burns one by one, and why
each place is priced as it is, are in [PRICING.md](PRICING.md).

## How a price is made

At Earth's surface a commodity is worth its market price. Anywhere else it is
worth the better of two fates:

- **used there**: its Earth price plus the launch cost it avoids, the launch
  cost scaled by how good a substitute it is for the same mass launched from
  Earth (its *in-space utility*, 0 to 1), less what it costs to process on
  site; or
- **shipped home**: its Earth price, less the cost of the trip down.

On the Moon and Mars it is worth no more than a new base there would pay to make
its own (`local_supply`).

Every row says which fate won (`value_route`) and, at a depot, how much of it
the market there can absorb in a year (`annual_market_kg`). A commodity flown
home is bounded by world production; one sold at a depot by that depot's
import budget, split across commodity classes.

A mineral is priced through what it yields when refined: nickel-iron through
its iron, nickel, cobalt, platinum-group and trace metals, troilite through
its iron and sulfur. The yields are in `yields_json` on every row.

[PRICING.md](PRICING.md) shows what this gives for eight commodities at every
destination, and explains the results that look wrong and are not.

## What a row holds

One row per mineral or element in the reference table, and the same columns
at every destination in space. The ones you will read most:

| column | what it holds |
|---|---|
| `price_usd_per_kg` | the price at this destination |
| `value_route` | `used in space` or `shipped to Earth`, whichever paid more |
| `terrestrial_price_usd_per_kg` | the Earth price it started from |
| `in_space_utility` | how good a substitute it is for launched mass, 0 to 1 |
| `local_supply_usd_per_kg` | what a kilogram would cost a base there to make, the most it pays; blank where it cannot |
| `downleg_cost_usd_per_kg` | the trip home, taken off when it is shipped there |
| `in_space_processing_usd_per_kg` | the on-site processing, taken off when it is used there |
| `annual_market_kg` | how many kilograms a year that market can take |
| `price_basis` | at Earth's surface `live` (a futures close), `reference` or `unpriced`; elsewhere `derived-in-space` |
| `ref_price_date` | the date of the reference figure behind the row |
| `catalog_date` | the day the metal quotes were recorded |
| `yields_json` | for a mineral, kilograms of each element per kilogram refined |
| `sold_as` | the commodity it is bought as: "olivine (Mg)" is sold as olivine |
| `elements_json` | for a row with a formula, everything it is made of, by mass |
| `rock_products_json`, `rock_plant_kwh_per_kg`, `rock_plant_kg_per_yr_per_kg` | for rock, the elements a kilogram gives when it is taken apart, and what that takes |
| `notes` | where the row's number comes from |

`pipeline_version` and `delivery_destination` are stamped on every row, so a
table that has lost its filename still says what it is.

Nothing is repriced at `earth_surface`, so its table has no in-space
columns: `terrestrial_price_usd_per_kg`, `in_space_utility`,
`downleg_cost_usd_per_kg`, `in_space_processing_usd_per_kg`,
`refining_kwh_per_kg`, `price_before_processing_usd_per_kg`, `value_route` and
`local_supply_usd_per_kg` are absent there, and `price_usd_per_kg` is the Earth price.

What a mission's whole hold of ore is worth is worked out from one of these
tables by [spacemission](https://github.com/loggger101/spacemission)'s
`cargo.py`, which was here from 0.2.0 to 0.10.1.

## Prices come from recorded quotes

Five metals have a traded future: gold, silver, platinum, palladium and copper.
Everything else is priced from a reference row stamped with the date it was
last reviewed (USGS, LME, LBMA, the World Bank, Johnson Matthey, Umicore, SMM).

Live quotes make a table that is right on the day and impossible to rebuild the
day after. So the closes are recorded once and committed as a snapshot in
`spacevalue/quotes/`, and a build that names one gives the same bytes on every
run, on any day, offline:

```bash
spacevalue quotes record     # last finished close of each future
spacevalue quotes check      # every snapshot against SHA256SUMS
```

Record in a clone (`pip install -e ".[freight]"`), and commit the new file: `record`
writes into the package's own `quotes/` folder, and refuses to when that
folder is not a git checkout, since a snapshot left in site-packages is never
committed and a release is built only from committed ones.

A snapshot holds the close as the exchange quoted it (per troy ounce, per
pound), written so it reads back as the same float. It is never edited:
`SHA256SUMS` records each file, and a changed byte fails the check. A newer
price is a new file. The table's `catalog_date` is the day the quotes were
recorded, not the day you built it.

`metals-2026-10-07` was made differently. Nobody recorded those closes at the
time; economicspace's tables of that date kept only the converted $/kg. Each of the five converts back to exactly one close that
reproduces it bit for bit, so that is what the snapshot holds, and its `note`
column says where it came from.

Live prices are still there, opt-in, for anyone who wants today's and accepts
that it cannot be repeated: `use_yfinance=True` or `spacevalue build --live`,
with the extra `pip install "spacevalue[freight,live] @ git+https://github.com/loggger101/spacevalue@v0.12.0"`.
Asking for live and recorded quotes at once is refused.

The snapshot code is [spacecost's](https://github.com/loggger101/spacecost)
(`spacecost.quotes`), which records its fuel quotes the same way.

## Price releases

A release is the eight tables built from one snapshot, one more with the seven in
space together (`solar_system`), and a `manifest.json` naming the tag, the data contract, the snapshot and its quotes, and every
file's size and sha256. It is built only from a recorded snapshot, so anyone
holding this package at the same tag can rebuild it and get the same bytes.

```bash
spacevalue install prices-2026-12-02c cislunar -o out/
```

downloads one and puts a destination's table in `out/`, once every byte of every
table has matched the manifest. The release is kept there, so another
destination needs no network.

The publish workflow builds it on Windows, runs `spacevalue check-release`,
and uploads nothing unless the gate passes. The gate checks:

- every destination has a table, no table names anything else, and every
  byte matches the manifest
- the solar system's table is the seven hubs' to the byte
- the manifest's quotes are the snapshot's, record for record (ticker, source,
  close, unit and close date, each once), and its date is the snapshot's
- every table is CRLF, has one row per reference entry, and carries one data
  contract, one date and its own destination
- a blank price appears only on a row marked `unpriced`
- every quoted metal appears once, with its quote's source and date and the
  price its close implies, and carries the price the destination rule gives
  that terrestrial price

A release is never overwritten. economicspace installs one as its Stage 2, the
same way it installs a published asteroid catalog as its Stage 1: it pins a
tag, refuses a data contract it was not written against, and checks every byte
before anything on disk changes.

The tables are committed in `tests/data/` as written on Windows, and the test
suite rebuilds them byte for byte on Windows, Linux and macOS. It needs Python
3.12 or later, for a concrete reason: 3.12 made `sum()` over floats
compensated, two alloy yields (the iron in taenite and tetrataenite) are sums,
and on 3.11 they come out one bit different.

## Two version numbers

- **The data contract**, `MineralValueConfig.pipeline_version`, currently
  `1.26.0`. Stamped into every row. It moves when a change moves any number a
  build produces, and its history is economicspace's Stage 2 changelog up to
  1.16.0 and [CHANGELOG.md](CHANGELOG.md) from there.
- **The package**, `spacevalue.__version__`. It moves for anything else.

The rule runs one way. A changed number means a new contract, and a new
contract does not mean a number changed.

## The judgement in it

The launch cost avoided is derived from the rocket equation and a real launch
price. The **in-space utility factors** are engineering judgement: no market
exists yet to calibrate them against. They are the softest input in the
package, kept in one table (`IN_SPACE_UTILITY`) so they can be read and argued
with as a set. Per-destination overrides only ever lower a factor, because a
base that can dig something up locally will not pay to import it; Mars orbit
takes the base profile on purpose, since the Martian crust is 4,100 m/s of
ascent away.

The demand ceilings at a depot are sourced where a source exists (the GEO
ceiling counts the active geostationary satellites) and are estimates
elsewhere, with the published lunar propellant forecasts recorded beside the
cislunar and lunar ones as anchors rather than used as values. A commodity
with no in-space market is not worthless at a depot: it is worth its Earth
price less the trip home.

## Layout

```
spacevalue/
    catalog.py      the reference table, the destinations, utility, demand,
                    and the build
    local_supply.py what a base on the Moon or Mars could make for itself
    release.py      a release: every destination, the manifest, the gate
    install.py      a published release, downloaded, checked and installed
    cli.py          `spacevalue`
    quotes/         the metal snapshots and SHA256SUMS, shipped in the wheel
tests/
    data/           the seed release's eight tables, and the history they hold
```

## Where it came from

This was Stage 2 of [economicspace](https://github.com/loggger101/economicspace),
an asteroid-mining profitability pipeline, as `modules/mineral_value.py`. Its
git history came with it. The split changed no number: built from
`metals-2026-10-07`, all eight destinations equal economicspace's last Stage 2
(data contract 1.16.0) fed the same closes, and the seven destinations it had
frozen at 1.15.0 match those files byte for byte apart from the stamp.

On the way out it stopped installing packages, printing, and making a
directory when imported; live quotes are off by default; output goes to
`./spacevalue_data` or `$SPACEVALUE_OUTPUT_DIR`; and a build can name a
recorded snapshot.

## Citations and licence

MIT; see [LICENSE](LICENSE). Every source behind every row is in
[CITATIONS.md](CITATIONS.md), and a row's own `notes` field is the authority
for its number. Johnson Matthey reserves its price data, so the two rows that
use it quote the figure and the report, and nothing here copies it.
