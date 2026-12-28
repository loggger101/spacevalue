# How the prices come out

What the eight price tables say, and why. The [README](README.md) has the rule
that makes a price and the columns a table holds; this is the reasoning behind
each destination, what a kilogram sells for there, and how to read figures that
look wrong and are not. `tests/test_docs.py` derives every number here again,
at the quotes recorded in `metals-2026-12-02`. Gold and platinum carry a
futures close, so they move when the quotes do; the other prices are reference
rows.

- [The freight a kilogram avoids](#the-freight-a-kilogram-avoids)
- [The two fates of a kilogram](#the-two-fates-of-a-kilogram)
- [What it sells for](#what-it-sells-for)
- [Utility is per destination](#utility-is-per-destination)
- [How much a market takes](#how-much-a-market-takes)

## The freight a kilogram avoids

A kilogram already in space is worth the launch it saves. That is derived, not
looked up: it starts from $2,555/kg to LEO, the cheapest price a buyer can book
today, and flies the kilogram outward on real stages.
[spacecost](https://github.com/loggger101/spacecost#getting-a-kilogram-there-and-getting-one-back)
has the chains, and says why each stage is worked out separately.

| destination | launch cost avoided, $/kg | of it stages thrown away | kg in LEO per kg | the burns |
|---|---:|---:|---:|---|
| `leo` | 2,555 | 0 | 1.00 | none: the launch itself |
| `gto` | 5,168 | 414 | 1.86 | 2,455 m/s at perigee, no plane change |
| `geo` | 8,462 | 937 | 2.95 | 2,455 m/s to GTO, then 1,836 m/s to circularise and remove 28.5 degrees |
| `cislunar` | 7,236 | 742 | 2.54 | 3,600 m/s to a near-rectilinear halo orbit |
| `lunar_surface` | 48,227 | 34,738 | 5.28 | 4,050 m/s by tug, then 2,050 m/s by lander |
| `mars_orbit` | 9,154 | 1,046 | 3.17 | 3,600 m/s, then 900 m/s into a 1-sol orbit |
| `mars_surface` | 140,732 | 119,085 | 8.47 | 3,600 m/s, then entry and landing, which 30% of the entry mass survives |

**The two surface figures are lower bounds.** They cover propellant, launching
every stage, and building the stages that are thrown away: 72% of the lunar
price and 85% of the Mars one, against 8 to 11% in orbit. They leave out
development, programme overhead and any limit on launch rate. Commercial lunar
landers today charge about $1M/kg at a scale of 100 kg. Read these as what
delivery could cost at industrial scale, not what it costs now.

What each place is, where that matters to the price:

- **`gto`** is a depot in a standard 28.5 degree transfer orbit. It tops up
  satellites bound for GEO before their apogee burn, so it serves GEO's
  customers one burn earlier and takes GEO's utility profile by reference. Its
  market is different: the apogee propellant of a year's launches to GTO, where
  GEO's is station-keeping for the satellites already there.
- **`geo`** is a servicing depot, and the only destination here with a paying
  customer today: MEV-1 and MEV-2 have docked with commercial satellites and
  held them on station. A depot there refuels and repairs, so volatiles keep
  most of their value and structural metals lose most of theirs. Water is worth
  $6,567/kg at `geo` against $7,033 at `cislunar`, and iron $1,039 against
  $4,835.
- **`mars_orbit`** is the 250 by 33,793 km orbit in which NASA's DRA 5.0 parks
  a Mars vehicle. Nothing is landed, and the crust is 4,100 m/s of ascent away,
  so a depot there competes with freight from Earth and not with Martian ice.

## The two fates of a kilogram

A kilogram at a depot takes the better of two, and `value_route` says which:

- **Used there.** Its Earth price *plus* the launch it avoids times its in-space
  utility, less the cost of refining it on site. The launch is on top of the
  material, not instead of it.
- **Shipped home.** Its Earth price *minus* the trip down: capsule, heat
  shield, recovery and the burn that leaves the depot. That is $25,370/kg from
  LEO, $27,161 from cislunar, $43,531 from the Moon and $92,052 from Mars.

The second one puts an honest number on platinum. Nobody in orbit wants it, but
it is still platinum, so it is priced by flying it home.

## What it sells for

In dollars per kilogram:

| commodity | on Earth | `leo` | `gto` | `geo` | `cislunar` | `lunar_surface` | `mars_orbit` | `mars_surface` | route |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| water | 0.001 | 2,352 | 3,932 | 6,567 | 7,033 | 4,845 | 8,951 | 6,509 | used in space |
| iron | 0.32 | 1,558 | 545 | 1,039 | 4,835 | 12,724 | 6,178 | 18,416 | used in space |
| nickel | 15.44 | 1,574 | 560 | 1,054 | 4,851 | 33,544 | 6,193 | 98,298 | used in space |
| platinum | 41,629 | 16,259 | 16,797 | 7,894 | 14,467 | 0 | 11,806 | 0 | shipped to Earth |
| gold | 116,633 | 91,263 | 91,802 | 82,898 | 89,472 | 73,103 | 86,810 | 24,581 | shipped to Earth |
| rhodium | 302,217 | 276,847 | 277,385 | 268,482 | 275,056 | 258,686 | 272,394 | 210,165 | shipped to Earth |
| olivine | 0.05 | 433 | 52 | 217 | 1,603 | 447 | 2,082 | 624 | used in space |
| carbon | 0.20 | 810 | 46 | 211 | 2,683 | 19,079 | 3,450 | 2,603 | used in space |

Four things in it are worth reading twice:

- **Cislunar is worse than LEO for anything shipped home.** It is further from
  the customer, and the trip down sets the price.
- **Platinum is worth exactly nothing on Mars and on the Moon.** Flying it home
  costs more than it sells for, and nobody there buys it. That is the answer,
  not a bug. The Moon is close to the line, so a dearer quote turns it positive.
  Gold and rhodium sell for more than either trip and keep what is left.
- **Water sells for 10% of its freight on the Moon and 5% on Mars.** Both have
  ice, and a base pays no more for water than its own plant would cost it (see
  "What a base could make itself").
- **Olivine is worth less on the Moon than at a cislunar depot,** even though
  the surface costs over six times as much to reach. Shipping rock to a body
  made of rock is not a business.

## Utility is per destination

Freight says what Earth would pay to put a kilogram somewhere. It does not say
whether anyone there wants it, and that depends on what the place can supply
for itself. The factors are **engineering judgement**, the softest input here,
and they sit in one table for that reason.

- **LEO, cislunar and Mars orbit** supply nothing. The only substitute for
  asteroid material is the same material launched from Earth, so they take the
  base profile: water 1.00, the structural metals 0.70, silicates 0.25, carbon
  0.40, organics 0.20.
- **The lunar surface** is silicate regolith with 5 to 15 wt% FeO, some
  ilmenite, and ice at the poles. That takes water to 0.60 (the ice is at about
  40 K with no sunlight to work by), iron to 0.45 and silicates to 0.03. Carbon
  keeps its base factor: the solar wind leaves it at about 100 ppm, which is not
  a resource.
- **The Martian surface** has ground ice metres thick at mid-latitudes, hydrated
  regolith, an atmosphere of 95% CO2 and an oxidised crust. That takes water to
  0.25, iron to 0.40, and carbon and silicates to 0.02.
- **GEO and GTO** are discounted for the opposite reason: not local supply, but
  missing demand. Nobody launches a kilogram of copper to geostationary orbit,
  so asteroid copper replaces nothing there. That takes water to 0.80 and the
  metals to 0.15.
- **Nickel, cobalt and copper keep their base factor on both surfaces.** No
  concentrated ore of any of them is known on either body, and they are what
  motors, batteries and wiring are made of.

**Prices still rise with distance.** Freight to Mars is 55 times LEO's, and
water there sells for 3 times what it does in LEO. What a place can supply
itself makes its prices rise more slowly than the freight.

**Every override runs downward.** Raising a factor is how a table like this
becomes a way to manufacture a profit. A market at the two surfaces for
platinum-group catalysts was considered and rejected for a related reason: a
row here has one price and one market depth, so gold would have been routed
into a catalyst market of a few kilograms a year at the full price.

## What a base could make itself

The factors above say that a place with its own iron wants less of anybody
else's. They do not say what its own iron costs, and at the freight to Mars a
factor of 0.40 still left asteroid iron at $56,063 a kilogram. Nobody pays that
while making it on the spot is cheaper. So on the two surfaces a price is also
limited by what a kilogram would cost the base to make, before processing:

    plant kg / (its output a year x 15 years) x (its price + landing it) + energy

with the plant's power from a reactor, because a surface plant runs through the
night. `local_supply_usd_per_kg` holds the limit, blank where the place cannot
make the commodity. For a **new** base, which has to buy and land the plant
first, it is $5,048 on the Moon and $6,712 on Mars for water, $12,955 and $18,647
for iron, and $653 and $831 for rock.

- **Nickel, cobalt and copper have no limit**, since neither place has an ore
  of them, and nor does anything with carbon in it on the Moon.
- **The plants are published designs and none has flown**: a NASA study of a
  water plant for Mars, a molten-regolith design for the Moon's metal, and this
  pipeline's own digger for rock. `spacevalue.local_supply` names each.
- **It leans on a base being new.** One that has its plant already, and pays for
  energy and spares only, makes water on Mars for $2,014. `local_supply =
  "running"` prices for that base, and `"off"` for none, as before data contract
  1.26.0.

## What rock comes to

Most of an asteroid is rock, and the largest part of rock is oxygen. AsteroidCatalog names
every mineral in a class, down to the pure ends of each family, and the table
has a row for each: "olivine (Mg)" and "olivine (Fe)" are sold as olivine, at its
price, because they are one crystal and nothing separates them. What each has of
its own is its elements (`elements_json`), worked out from its formula.

A mineral can also be sold as the elements in it. Melting rock and passing a
current through it drives the oxygen off and leaves the metal. It has been shown
in the laboratory and never flown. `rock_products_json` is what a kilogram gives
at a yield of 96%, and the plant that does it is the one a base on the Moon would
use: 7.2 kg of product a year for each kilogram of plant, and 56 kWh for each
kilogram of product. In dollars per kilogram, before that plant is paid for:

| from rock | on Earth | `leo` | `gto` | `geo` | `cislunar` | `lunar_surface` | `mars_orbit` | `mars_surface` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| oxygen | 0.15 | 1,533 | 517 | 846 | 4,342 | 4,823 | 5,493 | 2,815 |
| magnesium | 2.30 | 1,791 | 778 | 1,272 | 5,068 | 12,955 | 6,410 | 18,647 |
| aluminium | 3.67 | 1,792 | 779 | 1,273 | 5,069 | 12,955 | 6,412 | 18,647 |
| silicon | 2.50 | 769 | 261 | 426 | 2,173 | 4,825 | 2,749 | 14,076 |
| manganese | 2.68 | 1,791 | 778 | 1,272 | 5,068 | 12,955 | 6,411 | 18,647 |
| calcium | 4.00 | 260 | 262 | 427 | 728 | 2,415 | 919 | 7,041 |
| sodium | 3.00 | 258 | 261 | 426 | 727 | 4,826 | 918 | 7,040 |
| potassium | 10.00 | 266 | 268 | 433 | 734 | 4,833 | 925 | 7,047 |

The plant and its power come to $3,111 for each kilogram of product here, so at a
cislunar depot a kilogram of oxygen clears $1,231 where a kilogram of plain rock
clears $1,603. Taking rock apart pays only where the market for rock is already
full, or where a mission can use its plant harder than this. A mission model that
flies the plant decides that for each asteroid.

The oxygen is priced below water because it is kept cold and is no use without a
fuel, which still comes from Earth. On Mars it is worth almost nothing: MOXIE has
made it from the air. Every price and factor for these elements is in
`spacevalue/rock.py`, and the ones with no quote behind them say so.

## How much a market takes

A depot imports a limited mass in a year, and the kinds of cargo share it:
propellant 0.55, structural 0.25, shielding 0.15, chemical 0.05. Until the
split, a Mars base that imports 20 t a year absorbed that much water, and the
same again of platinum, and of olivine.

`annual_market_kg` follows the route. A commodity flown home fills the Earth
market, not the depot's budget: the world mines 170 t of platinum a year and
the LEO depot's whole budget is 500 t.
