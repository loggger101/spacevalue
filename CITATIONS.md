# Citations

Where each source behind this package's numbers came from, and what it asks of
anyone who uses them. The authority for a value is the row that carries it, in
`spacevalue/catalog.py`, whose `notes` say which source and which figure; this
file is the list of sources, not a second copy of the values.

The "mineral_value x.y.z" and "master vX.Y.Z" tags say which economicspace
release added a source, because this package was that project's Stage 2 until
its data contract 1.16.0 and its history comes with it. The rc- numbers are
revision candidates in [General_Research](https://github.com/loggger101/General_Research),
where the full texts or their key tables are kept.

## Commodity prices

- **yfinance** (Yahoo Finance): live futures for the metals that trade as
  futures contracts.
- **USGS Mineral Commodity Summaries** and **LME reference prices**: the
  curated fallback table for metals yfinance does not expose. Cited per row in
  `spacevalue/catalog.py`.
- **metals.dev**: optional, off by default. The key defaults to `"DEMO"`, which
  skips the fetcher.
- **U.S. Geological Survey, *Mineral Commodity Summaries 2025*** (published
  2025-01-31): the order of the 2024 prices and world production behind the
  rows mineral_value 1.11.0 added (sulfur, chromium, titanium, gallium,
  germanium, rhenium, tungsten, molybdenum, ammonia). Approximate, and dated
  to the publication rather than to a quote. Since data contract 1.24.0 it
  backs only the gallium and ammonia prices; the other figures come from
  MCS 2026, below. Phosphorus and CO2 are scenario
  prices USGS does not carry; their rows say so. Gallium is the Gallium
  chapter's p. 74 and footnote 1 (U.S. imports of 99.999% and 99.99999%
  gallium, 2024e); ammonia is the Nitrogen chapter's pp. 128-129, footnote 3,
  which takes the Gulf Coast FOB annual average from Green Markets; the
  merrillite and chlorapatite price is the Phosphate Rock chapter's U.S.
  marketable product, f.o.b. mine, 2024e, used as a proxy (General_Research
  rc-887, rc-921, rc-1001).
- **U.S. Geological Survey, *Mineral Commodity Summaries 2026***: the iron row
  (No. 1 heavy melting steel scrap composite, 2025 average), the tungsten note
  (Rotterdam APT during 2025) and cobalt's world mine production (mineral_value
  1.12.3 and 1.13.0); the comments beside the carbonates price (crushed stone,
  average unit value 2025e) and iron's world pig-iron production
  (General_Research rc-144, rc-154). Since data contract 1.24.0 (published
  2026-02-06; the full report v1.3), its 2025e figures are the sulfur,
  chromium, titanium, molybdenum, germanium and rhenium reference prices and
  the ammonia, chromium, titanium, tungsten, gallium and rhenium
  world-production ceilings; each row names its chapter and page (rc-528,
  rc-530 to rc-533, rc-541, rc-881, rc-888, rc-891, rc-900, rc-901,
  rc-920). Comparators beside them: USGS *Mineral Industry Surveys*,
  Chromium and Molybdenum, December 2025; Shanghai Metals Market, rhenium
  pellets ex-works China, 2026-11-20 ($5,835.85/kg ex-VAT); and World
  Mining Data 2026 (Austrian Federal Ministry of Finance), Germanium, p. 121,
  150 t for 2024, beside germanium's 140 t scenario (rc-542). Also: molybdenum's world mine
  production, 260,000 t for 2025e (Molybdenum, printed p. 131; rc-869); the
  gallium comparator, the customs value of gallium metal imports under HTS
  8112.92.1000, $439/kg for 2024 and $580/kg for 2025e (p. 82, footnote 2;
  rc-887); ammonia at $450 per short ton for 2025e (pp. 136-137; rc-921);
  and crushed stone at $18.50/t for 2025e beside hibonite (rc-1005).
- **Phosphorus comparators** (General_Research rc-909): Jiangsu Chengxing
  Phosph-Chemical Co., *2024 Annual Report* (2025), p. 10, the 2024 China
  yellow-phosphorus market average of CNY 22,993/t, a Baiinfo figure;
  Federal Reserve Board, *G.5A Foreign Exchange Rates (Annual)*, 6 January
  2025, 2024 average 7.1957 CNY/USD; and UN Comtrade via World Bank WITS,
  U.S. exports to the world under HS 280470, 2024 ($74.24 M for 14.67 M
  kg). None is the source of the $3/kg, which is a rounded scenario.
- **CO2 comparators** (General_Research rc-914): S&P Global Commodity
  Insights, *Yes, CO2 is a Commodity* (March 2025), p. 8, roughly $30-100/t
  for large-volume U.S. bulk purchases; and St. Johns County (Florida), IFB
  2918, purchase and delivery of carbon dioxide, consent packet of 3 November
  2026, pp. 26 and 33 ($0.138/lb delivered, CGA food grade). Different
  markets; the $0.10/kg is a scenario.
- **Indian Bureau of Mines, *Indian Minerals Yearbook 2017: Apatite and Rock
  Phosphate***, p. 1-10, Specifications: a historical phosphoric-acid feed
  limit of at least 32 wt% P2O5 and at most 0.05 wt% chloride, beside the
  chlorapatite proxy (rc-1001).
- **Schnabel, M., et al. (2011)**, *Advantages of Calcium Hexaluminate in a
  Corrosive Environment*, refractories WORLDFORUM 3(4), 87-94 (Almatis), p.
  87: synthetic calcium-hexaluminate aggregates at ~90% CaAl12O19, the
  refractory product hibonite is not shown to qualify as (rc-1005).
- **World Bank, *Commodity Markets (Pink Sheet)* monthly prices**: the nickel
  and copper reference prices, October 2026 averages from the November 2026
  edition (data contract 1.20.0; May 2026 averages from mineral_value 1.13.0).
- **Johnson Matthey base prices**, New York, 2026-11-10: the platinum,
  palladium, rhodium, iridium and ruthenium reference prices (data contract
  1.20.0; iridium and ruthenium were from JM's *PGM Market Report*, May 2026).
  JM's terms reserve its price data, so each row quotes the figure and its
  date, and this repository carries no copy. JM's *PGM Management FAQs*
  say the base prices are for metal in sponge form, are set four times each
  weekday (the US setting at 09:30 Eastern) and may move between settings;
  which setting of 2026-11-10 the five figures are from was not recorded.
  The same FAQ asks for JM's express written consent to reproduce base
  prices; none is recorded here (General_Research rc-672, open).
- **Umicore Precious Metals Management, 10am indicative prices**, 2026-11-10:
  the gold and silver reference prices (data contract 1.20.0). These are
  indications, not fixings.
- **LBMA precious-metal prices**: the gold, silver, platinum and palladium
  reference prices until data contract 1.20.0 (the 2026-05-29 prices). LBMA no
  longer publishes its daily prices openly.
- **Shanghai Metals Market (SMM)**, tungsten APT, CIF Rotterdam, 2026-11-05:
  the tungsten reference price as contained W (data contract 1.20.0).
- **SFA (Oxford) for the International Platinum Group Metals Association,
  *PGM Fact Sheet: Osmium*** (written 19 March 2026; IPA edition May 2026),
  <https://ipa-news.com/assets/pdfs/factsheets/2026-05-ipa-osmium-factsheet.pdf>:
  PDF p. 10, world production "about 500kg-550kg/annum over 2024 and 2025",
  the osmium row of `ANNUAL_WORLD_PRODUCTION_KG` (5.0e2, the low end); and
  the $300–400/oz band beside the osmium reference price (General_Research
  rc-125, rc-664).
- **SteelBenchmarker**, price history, 2026-10-28: an East-of-Mississippi No. 1
  HMS comparator beside the iron row. The value is not taken from it.

The **quote snapshots** in `spacevalue/quotes/` are Yahoo Finance closes of
COMEX and NYMEX front-month futures (GC=F, SI=F, PL=F, PA=F, HG=F), recorded
on the date each file is named for. `metals-2026-10-07` was not recorded at
the time: it holds the closes recovered exactly from economicspace's Stage 2
tables of that date, and its `note` column says so.

A price is a price **on a date**. Every row carries `catalog_date`, the
day its quotes were recorded, and `ref_price_date` for its reference figure;
quote them with it.

## In-space demand

- **McDowell, J., *Space Activities in 2025*** (General Catalog of Artificial
  Space Objects, Rev 1.2), Table 22: the count of active geostationary
  payloads behind the `geo` absorption ceiling (mineral_value 1.13.0).
- **Kornuta et al. 2019**, *Commercial Lunar Propellant Architecture* (REACH
  13:100026), and **Northrop Grumman 2024**, *DARPA LunA-10 Lunar Rail Network
  study*: lunar propellant demand forecasts recorded beside the cislunar and
  lunar-surface ceilings as anchors, not used as values (master v1.45.0).
- **McDowell, *Space Activities in 2025***, Table 14(e) (34 GTO launches);
  **Toson et al. 2016**, IAC-16-C4.6.9 (a ~6 t chemical GEO platform); and
  **Byers 1989**, NASA TM-103174 (apogee propellant 40–50% of GTO mass): the
  `gto` ceiling's arithmetic, an idealised scenario since the three are not
  shown to describe one cohort (General_Research rc-393).
- **Sanders, G. B. & Kleinhenz, J. E. 2024**, NASA JSC presentation, NTRS
  20240002713, p. 3: "100s" of t/yr for human Mars transportation and "10's"
  of t/yr of commodities for initial commercial use, a notional unfunded
  scale beside the `mars_orbit` and `mars_surface` ceilings (rc-391, rc-392).
- **Howard, R. L. 2021**, *A Common Habitat Deep Space Exploration Vehicle for
  Transit and Orbital Operations*, AIAA ASCEND 2021, NASA NTRS 20210021084,
  <https://ntrs.nasa.gov/citations/20210021084>, pp. 4 and 13: 1,404 t/yr of
  LEO propellant transfer, one architecture's modelled capacity beside the
  `leo` ceiling. The 500,000 kg/yr ceiling is a scenario and is not taken
  from it (General_Research rc-788).

## In-space processing energy

Comparators beside `IN_SPACE_PROCESSING_KWH_PER_KG`, whose rows stay
engineering allowances; none has the same feed and product boundary.

- **Vogl, V., Åhman, M. & Nilsson, L. J. 2018**, J. Clean. Prod. 203, 736:
  hydrogen direct reduction, 3.48 kWh/kg liquid steel (iron family, rc-366).
- **Hu, D., Dolganov, A., et al. 2018**, JOM 70, 129: FFC-Cambridge, 21.5
  kWh/kg Ti, ~17 with an inert anode (titanium, rc-389).
- **Liu et al. 2025**, J. Eur. Ceram. Soc. 45, 117047: microwave sintering of
  lunar simulants, 69–98 MJ/kg (silicates, rc-390).
- **Matos, C. T., et al. 2021**, JRC EUR 30704 EN, p. 30: up to 14 kWh/kg of
  elemental P4 (phosphorus, rc-394).
- **McMillan, C., et al. 2016**, NREL/TP-6A50-66763, Appendix N: calcination's
  theoretical minimum 3.18 GJ/t CaO (~0.5 kWh/kg CaCO3) and measured kiln use
  (carbonates, rc-395).
- **Comparators named in 0.6.2's comments** (General_Research rc-434 to
  rc-453): Paz 2023, NTRS 20230005189 (water's boundary); NASA-CR-171982
  (ilmenite reduction to O2); Bleiwas, USGS OFR 2011-1253, Tables 19 and 35
  (chromium electrolysis, phosphate-rock grinding); Li et al. 2014, J. Air
  Waste Manag. Assoc. 64, 95 (sulfur distillation); Gull, Feng & Pasek
  2022, Life 12, 1591 (schreibersite corrosion).

## Mineral composition and densities

- **Densities and formulas**: standard mineralogy references, Klein, C. &
  Hurlbut, C. S., *Manual of Mineralogy*, with Mindat.org and Webmineral.com.
  Bulk physical constants; they do not change between builds. The phase
  densities General_Research checked, and what each source supports
  (General_Research rc-855, rc-856; economicspace's
  `campaign/stage2/PROVENANCE.md` carries the same mapping):
  - Mineral Data Publishing, *Handbook of Mineralogy* (2001-2005), sheets for
    kamacite, cohenite, schreibersite, troilite, graphite and labradorite,
    <https://handbookofmineralogy.org/>: nickel-iron 7.90 is kamacite's
    calculated density (none measured); cohenite 7.40 sits inside its
    measured 7.20-7.65; schreibersite 7.40 inside its calculated 7.12-7.44
    but above its measured 7.0-7.3; carbon 2.10 inside graphite's measured
    2.09-2.23; plagioclase 2.69 inside labradorite's measured 2.68-2.72; and
    troilite FeS at 4.67-4.79 measured, 4.85 calculated.
  - Remo, J. L. (1993), *Asteroid/Meteorite Analogs and Material Properties*,
    in the Near-Earth-Object Interception Workshop proceedings, NASA-TM-108236,
    <https://ntrs.nasa.gov/citations/19930019383>, Table 2, p. 169: selected
    iron-nickel meteorites at 7.29-7.88, a bulk comparator for nickel-iron.
  - Agrawal, P., Carlozzi, A. & Bryson, K. (2016), *Investigation of
    Effective Material Properties of Stony Meteorites*, NASA NTRS 20170001623,
    <https://ntrs.nasa.gov/citations/20170001623>, Table 1, p. 20: 4.61 for
    troilite, the catalog's value, but printed against the formula FeSi, not
    FeS, and below the Handbook's FeS range, so it is not reconciled with the
    FeS row; and 2.62 for albite-composition feldspar.
- **The mineral phases** in each taxonomy class (catalog data contract 1.7.0)
  come from AsteroidCatalog's `asteroid_catalog/mineralogy.py`, which cites a
  meteorite analogue per class (Dunn et al. 2010; King et al. 2015; Howard et
  al. 2015; Alexander et al. 2007; Mittlefehldt 2015; Sunshine et al. 2008;
  Rubin et al. 2019; Hiroi et al. 2001). That repository is the authority for
  them and is not restated here.
- **The platinum-group metals of meteoritic Fe-Ni** in the `nickel-iron`
  yields (Pt 15, Pd 10, Ru 3, Ir 4, Os 2, Rh 1.5 and Au 1 ppm) are
  analyst-selected: no table or sample set gives the split (General_Research
  rc-835). The sources named beside them, and what each supports:
  - Wright, T. L. & Fleischer, M. (1965), *Geochemistry of the platinum
    metals*, U.S. Geological Survey Bulletin 1214-A,
    <https://doi.org/10.3133/b1214A>: siderites average 30 ppm total
    platinum metals (p. A1), with per-element ranges in Table 15 (p. A17).
  - Nichiporuk, W. & Brown, H. (1965), *The distribution of platinum and
    palladium metals in iron meteorites and in the metal phase of ordinary
    chondrites*, J. Geophys. Res. 70, 459-470,
    <https://doi.org/10.1029/JZ070i002p00459>: Pt and Pd in iron
    meteorites, among the data Wright & Fleischer summarise; not read here.
  - Lodders, K. (2003), *Solar System Abundances and Condensation
    Temperatures of the Elements*, ApJ 591, 1220-1247,
    <https://doi.org/10.1086/375492>; and Walker, R. J. (2012), *Evidence for
    homogeneous distribution of osmium in the protosolar nebula*, Earth
    Planet. Sci. Lett. 351-352, 36-44,
    <https://doi.org/10.1016/j.epsl.2012.07.026>: named for average
    chondritic and iron-meteorite compositions; neither is the table
    behind the yields.
  - Kargel, J. S. (1994), *Metalliferous asteroids as potential sources of
    precious metals*, J. Geophys. Res. Planets 99(E10), 21129-21141,
    <https://doi.org/10.1029/94JE02141>: LL-chondrite metal at 50-220 ppm
    precious metals, the comparison beside the S-type's ~48 ppm; a
    comparator, not a yield.
- **The trace metals of meteoritic Fe-Ni** in the `nickel-iron` yields (Cu,
  Ga, Ge, Mo, W, Re) are order-of-magnitude means over the common iron
  meteorite groups: Scott, E. R. D. & Wasson, J. T. (1975), *Classification
  and properties of iron meteorites*, Rev. Geophys. Space Phys. 13, 527.
  They are a nominal scenario, not a computed statistic. The class-matched
  comparators (General_Research rc-877):
  - Chabot, N. L. & Zhang, B. (2022), *A revised trapped melt model for iron
    meteorites applied to the IIIAB group*, Meteorit. Planet. Sci. 57(2),
    200-227, <https://doi.org/10.1111/maps.13740>, Table 1: over 243 IIIAB
    sample rows, medians Cu 159, Ga 19.8, Ge 37.9-41.0 and W 0.88 ppm; Re,
    with 72 upper limits, a median of 0.126-0.135 and a mean of 0.384-0.395
    ppm. No Mo column.
  - Hidaka, Y., Shirai, N., Yamaguchi, A. & Ebihara, M. (2019),
    *Siderophile element characteristics of acapulcoite-lodranites and
    winonaites*, Meteorit. Planet. Sci. 54(5), 1153-1166,
    <https://doi.org/10.1111/maps.13273>, Table 2: Cape York (IIIAB) Mo
    7.66 +/- 0.35 ppm, one meteorite, beside the 7 ppm.
- **Ideal formulas and measured grains.** The detailed phases' yields are
  ideal-formula contained elements; these measured compositions are feed
  sensitivities beside them, none adopted as a grade:
  - Righter, K., Gorce, J., Le, L., et al. (2026), *Mineralogy, mineral
    chemistry, and redox equilibria in ten aggregate particles from asteroid
    Bennu*, Meteorit. Planet. Sci. 61, 1905-1927,
    <https://doi.org/10.1111/maps.70182>, Table 3: returned-sample magnetite,
    chromite and ilmenite assays (rc-1096 to rc-1098).
  - Sikdar, J. & Rai, V. K. (2021), *Mg isotope variations in microphases of
    unequilibrated enstatite chondrites*, Meteorit. Planet. Sci.,
    <https://doi.org/10.1111/maps.13722>, Table 3: niningerite, daubreelite
    and troilite in EH3 PCA 91461 (rc-1042 to rc-1044).
  - Harrison, King, Jones, et al. (2025), *Iron and copper sulfides in
    asteroid Ryugu: comparison to CI and CY chondrites*, Meteorit. Planet.
    Sci. 60, 506-528, <https://doi.org/10.1111/maps.14312>, Table 2; and
    Holt, M. C. & Herd, C. D. K. (2022), *Fe-Ni sulfides in Tagish Lake*,
    Meteorit. Planet. Sci. 57(6), 1267-1287,
    <https://doi.org/10.1111/maps.13819>: pentlandite Ni and Co (rc-989).
  - Henderson, F. B. III (1965), *Mineralogy of sulfide nodules in some
    iron meteorites*, NASA contractor report, NTRS 19660006157,
    <https://ntrs.nasa.gov/citations/19660006157>; and Miler, M. & Gosar, M.
    (2011), *Mineral and chemical composition of the new iron meteorite
    Javorje from Slovenia*, Meteorit. Planet. Sci. 46, 1939-1946,
    <https://doi.org/10.1111/j.1945-5100.2011.01291.x>, Table 1:
    schreibersite Ni (rc-1021).
  - Lewis & Jones (2016), *Phosphate and feldspar mineralogy
    of equilibrated L chondrites*, Meteorit. Planet. Sci. 51, 1886-1913,
    <https://doi.org/10.1111/maps.12719>, Tables 3 and 4: apatite and
    merrillite P2O5 and apatite Cl (rc-1001, rc-1041).
  - Zhang, et al. (2020), *Petrology and oxygen isotopic compositions of
    calcium-aluminum-rich inclusions in primitive CO3.0-3.1 chondrites*,
    Meteorit. Planet. Sci., <https://doi.org/10.1111/maps.13473>, Fig. 3(e,
    f): hibonite in a ~50 um multiphase inclusion (rc-1005).
  - Nakamura, T., et al. (2014), *Mineral chemistry of MUSES-C Regio from
    Itokawa dust particles*, Meteorit. Planet. Sci. 49(2), 215-227,
    <https://doi.org/10.1111/maps.12247>, Table 1, p. 219: Itokawa olivine
    Fa28.4 and pyroxene FeO, beside the olivine and pyroxene iron yields
    (rc-947, rc-949); with the atomic weights of Prohaska, T., et al.
    (2022), *Standard atomic weights of the elements 2021 (IUPAC Technical
    Report)*, Pure Appl. Chem. 94(5), 573-600,
    <https://doi.org/10.1515/pac-2019-0603>, Table 1.
  - Mahlke, M., et al. (2026), *Carbonates in Ryugu and Bennu with
    MicrOmega*, Planet. Sci. J. 7(5), 114,
    <https://doi.org/10.3847/PSJ/ae6643>, p. 5: carbonate grain counts by
    species, beside the carbonates' calcite CO2 (rc-950).
  - Harrison et al. 2025, Holt & Herd 2022 and Righter et al. 2026 (above)
    also give the pyrrhotite Ni beside its ideal Fe7S8 (rc-988).
- **Lee, C.-T. A. (2003)**, *Compositional variation of density and seismic
  velocities in natural peridotites at STP conditions*, J. Geophys. Res.
  108(B9), 2441, <https://doi.org/10.1029/2003JB002413>, Table 4: forsterite
  3.222 and fayalite 4.380 g/cm3, beside olivine's 3.32, a representative
  Mg-rich olivine (rc-948).
- **Volatile densities.** CO2's 1.56 and NH3's 0.82 kg/L are solid densities
  whose source and temperature are not recorded (rc-975, open). Liquid
  comparators: Span, R. & Wagner, W. (1996), *A New Equation of State for
  Carbon Dioxide*, J. Phys. Chem. Ref. Data 25, 1509-1596,
  <https://doi.org/10.1063/1.555991>, Table 34 (0.80467 kg/L saturated at
  290 K); and Macatangay, A. (2009), *Ammonia Release on ISS*, JSC-18073,
  NTRS 20090015899, <https://ntrs.nasa.gov/citations/20090015899>, p. 3
  (272 kg of NH3 in 394 L per cooling loop).

## Water as propellant

- **Sekine, H., Ataka, Y., Moriai, I., et al. (2024)**, *On-orbit Performance
  Evaluation of AQUARIUS: a Water Resistojet Propulsion System*, Trans.
  JSASS 67(5), 274-284,
  <https://www.jstage.jst.go.jp/article/tjsass/67/5/67_T-23-55/_article/-char/en>,
  Table 3, p. 282: water used directly as resistojet propellant.
- **NASA, Pathfinder Technology Demonstrator (PTD-1, HYDROS-C)**,
  <https://www.nasa.gov/smallspacecraft/pathfinder-technology-demonstrator/>:
  water electrolysed to H2 and O2 and the gases burnt. The two routes the
  water utility comment distinguishes (General_Research rc-864).

## Concentrate terms

- **Cowen, Agnello & Petit (2012)**, *Evaluation of net smelter returns in
  the South African PGE industry by application of base metal concentrate
  commercial treatment terms*, SAIMM Platinum 2012 conference proceedings,
  pp. 577-592, <https://saimm.co.za/Conferences/Pt2012/577-592_Cowen.pdf>,
  Table IV, p. 585: payability of about 90% for the PGE and 85% for Ni and
  Cu, less treatment and refining charges. Cited in
  `implied_element_value()`'s caveat that refined-metal prices overstate
  concentrate receipts; terrestrial concentrate terms, not an offtake
  contract for meteorite phases, and no value uses them (General_Research
  rc-849).

## Facts the comments state

Cited in code comments beside a value they explain; none reaches a value.

- **NASA NSSDCA, *Mars Fact Sheet***,
  <https://nssdc.gsfc.nasa.gov/planetary/factsheet/marsfact.html>: the CO2 and
  N2 fractions and surface pressure behind `mars_surface`'s utility comments in
  `spacevalue/catalog.py` (General_Research rc-165).
- **Comparators beside `IN_SPACE_UTILITY`, every factor an engineering
  scenario** (rc-424 to rc-483). Each is scoped to the claim its comment
  makes; none establishes a utility fraction, a throughput, a demand or a
  cost. Full references since 0.7.2 (General_Research rc-787, rc-796, rc-800
  to rc-803):
  - Structural metals: **Roberts, Ledbetter, Jones, Courtright & Blanchard
    2023**, *NASA Technology Maturation Plan for In-space Manufacturing of
    Metals*, 34th Annual Solid Freeform Fabrication Symposium, NTRS
    20230012701, <https://ntrs.nasa.gov/citations/20230012701>; and
    **Mulvaney, Arney et al. 2026**, *In-Space Servicing, Assembly, and
    Manufacturing (ISAM) State of Play 2026 Edition*, NASA Langley, NTRS
    20260008638, <https://ntrs.nasa.gov/citations/20260008638>, p. 266
    (PGM07, ESA's MELT first-metal-printer ISS demonstration and its
    four-print comparison). Manufacturing maturity only.
  - Silicates as shielding: **Kim, Wilson, Thibeault, Nealy, Badavi & Kiefer
    1994**, *Performance Study of Galactic Cosmic Ray Shield Materials*, NASA
    TP-3473, NTRS 19950010497, <https://ntrs.nasa.gov/citations/19950010497>,
    Fig. 15: the relative GCR cell-transformation metric of water and dry
    regolith at 10–30 g/cm². Shielding context; the 0.25 factor also carries
    feedstock and market judgement.
  - Organics: **Lewis, J. S. 1992**, *Asteroid resources*, in *Space
    Resources, Volume 3: Materials*, NASA SP-509, pp. 59–78, NTRS
    19930007691, <https://ntrs.nasa.gov/citations/19930007691>, PDF p. 6
    (up to 6% organic matter: an asteroid inventory, not a demand); and
    **Morren, Hay, Haag & Sovey 1987**, *Preliminary performance
    characterizations of an engineering model multipropellant resistojet for
    space station application*, NASA TM-100113 / AIAA 87-2120, NTRS
    19870014388, <https://ntrs.nasa.gov/citations/19870014388>, PDF p. 2
    (methane among the station's resistojet fluids; also the CO2 entry).
  - Ammonia and nitrogen: **Deininger, Chopra, Pivirotto, Goodfellow &
    Barnett 1990**, *The 30-kW Ammonia Arcjet Technology Final Report*, JPL
    Publication 90-4, NTRS 19900015874,
    <https://ntrs.nasa.gov/citations/19900015874>, p. 41 (below 800 s);
    **Hardy & Curran 1987**, *Low Power dc Arcjet Operation With
    Hydrogen/Nitrogen/Ammonia Mixtures*, NASA TM-89876 / AIAA 87-1948, NTRS
    19870013371, <https://ntrs.nasa.gov/citations/19870013371>, pp. 9 and 25;
    and **Masangkay, Sweterlitsch & Frahlman 2026**, *Supplying Nitrogen on
    Future Missions to the Moon and Mars*, ICES-2026-238, NTRS 20260003060,
    <https://ntrs.nasa.gov/citations/20260003060>, Table 4 (9–4,620 kg of
    nitrogen a mission, by destination).
  - CO2 and carbon: **Franco, Devor, Snyder, Petersen & Hintze 2019**,
    *Study of Sabatier Catalyst Performance for a Mars ISRU Propellant
    Production Plant*, ICES-2019-077, NTRS 20190027280,
    <https://ntrs.nasa.gov/citations/20190027280>, p. 2 (the Sabatier feed;
    not where its CO2 comes from); **Moses & Bushnell 2016**, *Frontier
    In-Situ Resource Utilization for Enabling Sustained Human Presence on
    Mars*, NASA/TM-2016-219182, NTRS 20160005963,
    <https://ntrs.nasa.gov/citations/20160005963>, sec. 3.1.2, printed p. 6
    (Mars plastics from CO2 and H2, not asteroid carbon); and **Lewis 2016**,
    *In-Space Production of Storable Propellants*, NIAC Phase I Final Report
    for NNX15AL85G, NTRS 20190001542,
    <https://ntrs.nasa.gov/citations/20190001542>, pp. 30 and 33 (352 t of CO2
    per 1,000 t of propellant; it does not take the CO2 from carbonates).
  - Phosphorus: **Wade 1989**, *Nutritional models for a Controlled
    Ecological Life Support System (CELSS): Linear mathematical modeling*,
    NASA CR-4229, NTRS 19890011244,
    <https://ntrs.nasa.gov/citations/19890011244>, p. 60; and **Zeitlin,
    Wheeler & Lunn 2015**, *Plant Biomass Leaching for Nutrient Recovery in
    Closed Loop Systems Project*, KSC Center Innovation Fund, NTRS
    20160006646, <https://ntrs.nasa.gov/citations/20160006646>, pp. 3 and 5
    (a 60% recovery target, not an achieved fraction).
  - Sulfur: **Abney, Nalette, Knox et al. 2026**, *An Evaluation of
    Technology to Mitigate Freon R-218, Carbon Disulfide, and Carbonyl
    Sulfide Contamination to Support Sabatier Integrated Operations*,
    ICES-2026-601, NTRS 20260003516,
    <https://ntrs.nasa.gov/citations/20260003516>, PDF p. 2 ("sulfur and
    silicon were the most detrimental poisons" of ISS's flight catalyst); and
    **Grugel 2008**, *Sulfur "Concrete" for Lunar Applications—Environmental
    Considerations*, NASA/TM-2008-215250, NTRS 20080022947,
    <https://ntrs.nasa.gov/citations/20080022947>, pp. 1–2 and 33 (concrete
    from recovered lunar troilite sulfur: a post-extraction comparator, not
    raw sulfide utility).
- **Beside the world-production ceilings and the water price**, none a new
  value (General_Research rc-523, rc-524, rc-527, rc-529, rc-602): USGS,
  *Mineral Commodity Summaries 2026*, Silver (26,000 t mined, 2025e) and
  Sulfur (83.9 Mt for 2024, 84.0 Mt 2025e, p. 2) chapters; Johnson Matthey,
  *PGM Market Report 2026*, pp. 32-34 (2025 primary supply of iridium,
  rhodium and ruthenium, a different series from the scenario figures);
  Matos et al. 2021, JRC EUR 30704 EN, sec. 7.2, p. 31 (world elemental P4
  900-1,200 kt/yr, precise figure unknown); and Metropolitan Utilities
  District (Omaha), *Schedule W-3*, effective 2 Jan 2026 (an industrial
  water tariff beside the earth-surface water scenario).
- **Beside the precious- and base-metal ceilings**, which take world mine
  output as a scale proxy (General_Research rc-1030, rc-1032, rc-1050 to
  rc-1054), the 2025 flows they are not, and the exchange delivery terms
  that apply only to physical settlement:
  - World Platinum Investment Council, *Platinum Quarterly Q3 2026* (Metals
    Focus, 18 November 2026), Table 7; and London Platinum and Palladium
    Market, *Good Delivery Rules*, section 2.2.
  - Johnson Matthey, *PGM Market Report* (May 2026), p. 30 (palladium).
  - World Gold Council, *Gold Demand Trends Full Year 2025*, Table 1; and
    CME Group, COMEX Rulebook Chapter 113 (Rule 113101).
  - The Silver Institute and Metals Focus, *World Silver Survey 2026*,
    Appendix 1; and COMEX Rulebook Chapter 112 (Rule 112101).
  - Cobalt Institute and Benchmark Mineral Intelligence, *Cobalt Market
    Report 2025* (May 2026), Fig. 7; and the LME cobalt physical contract
    specifications.
  - International Copper Study Group, forecast press release, 23 April 2026,
    p. 2; and COMEX Rulebook Chapter 111 (Rule 111101).
  - International Nickel Study Group, press release, 13 October 2026; and
    the LME nickel contract specifications and approved brands.
- **Uses beside the volatile rows and utilities** (General_Research rc-976,
  rc-978, rc-979, rc-1100), none a utility fraction or a demand:
  - Shaw, R., Pugmire, T. K. & Callens, R. A. (1969), *Ammonia Resistojet
    Station Keeping Subsystem Aboard Applications Technology Satellite (ATS)
    IV*, AIAA 69-296, NTRS 19690043223,
    <https://ntrs.nasa.gov/citations/19690043223>, author abstract: 825 h
    and 35% of a 3 lb ammonia load, in a decaying elliptical orbit, not the
    geosynchronous orbit it was designed for.
  - NASA, *NASA-STD-3001 Volume 2 Revision F*, sections 6.2.1.1 (V2 6002, a
    cabin diluent of at least 30%, nitrogen assumed) and 6.2.1.3 (V2 6004,
    one-hour average CO2 at most 3 mmHg); and NASA, *Orion Crew Systems*,
    <https://www.nasa.gov/reference/crew-systems/> (oxygen and nitrogen for
    pressure control, CO2 removed): why CO2 is process feed, not cabin gas.
  - Trainer, M. G., et al. (2019), *Seasonal Variations in Atmospheric
    Composition as Measured in Gale Crater, Mars*, J. Geophys. Res. Planets
    124(11), 3000-3024, <https://doi.org/10.1029/2019JE006175>, Table 3:
    CO2 0.951 +/- 0.003 and N2 0.0259, Gale annual means, at Gale's 846 Pa.
  - NASA Kennedy Space Center (2016), *Kennedy Space Center's 2016 Annual
    Report*, NTRS 20160011122, <https://ntrs.nasa.gov/citations/20160011122>,
    Mars Atmospheric Processing Module: MARCO POLO's freezers met 88 g/h of
    CO2 at 50 psia over four 7-hour integrated tests.
  - Belvin, W. K., et al. (2006), *Structural Concepts and Materials for
    Lunar Exploration Habitats*, AIAA 2006-7338, NTRS 20060047775,
    <https://ntrs.nasa.gov/citations/20060047775>, p. 10: aluminium alloy in
    the Apollo LM's structure and ESAS pressure-shell sizing.
- **The carbon-dioxide ceiling** (General_Research rc-526): IEA, *Putting CO2
  to Use* (2019), executive summary, p. 3, about 230 Mt of CO2 used a year,
  after IHS Markit (2018), the total-use figure the ceiling takes; and S&P
  Global Commodity Insights, *Yes, CO2 is a Commodity* (March 2025), p. 7,
  270 Mt of 2024 demand and merchant sales of about 30 Mt a year, the
  narrower boundary the ceiling does not use.
- **Beside the demand shares and prices**: Kornuta et al. 2019 and LunA-10
  (rc-432); USGS MCS 2025 amorphous graphite and Platts N330 carbon black
  (rc-508); Cabri, Harris & Weiser 1996 (native PGM, rc-512); Kutyrev et
  al. 2023, Lithosphere 2023(1):126 (awaruite, rc-513); IMF WP 2024/077 and
  Banque de France Eco Notepad 419 (elasticity, rc-507).

## Delivery-route figures in the destination notes

The `notes` column's route sentences interpolate spacecost's delivery
chains; these are the studies the sentences name (General_Research rc-769
to rc-771). The delta-v rows themselves are spacecost's, cited there.

- **NASA, *Human Exploration of Mars Design Reference Architecture 5.0***,
  NASA/SP-2009-566 (2009), printed p. 22: the 250 x 33,793 km 1-sol staging
  orbit. The 2,100 m/s 200-km comparator beside it is a two-body calculation
  (spacecost's low-Mars-orbit TEI row), not a DRA figure.
- **Edquist et al. 2022**, Table 3 (PDF p. 14): the entry masses behind the 28.5% (MSL) and 30.5% (Perseverance)
  entry-to-rover ratios, with the rover masses from JPL's MSL fact sheet and
  NASA's Mars 2020 flight-mechanics paper (spacecost `delivery.py`). Since
  spacecost 0.23.0 that ratio is the whole landing, powered descent included
  (General_Research rc-981).
- **Dwyer Cianciolo et al. 2020**, *Human Mars Entry, Descent, and Landing
  Architecture Study: Phase 3 Summary*, NTRS 20200002905, Table 5 (p. 10):
  the heat shield and structure shares of the mass a Mars landing discards,
  which spacecost 0.23.0 prices at their own rates (rc-982).
- **NASA-CR-195527**, Table 2.1 (3,140 m/s TLI from a 185 km orbit), and
  **Benson, Asher & Reese 2025**, NTRS 20250000718, slide 5 (400-450 m/s TLI
  to NRHO): the two halves of the cislunar sum, from different missions.
- **NASA SP-4029**, *Apollo by the Numbers*: the TLI, lunar-orbit insertion
  and LM powered-descent figures of the lunar-surface route.

## Software

- **spacecost** (MIT, the same author): the delivery chains, the launch price
  and the quote-snapshot code. Pinned to a tagged release in `pyproject.toml`.
- **numpy** and **pandas** (BSD-3-Clause). **yfinance** (Apache-2.0) and
  **requests** (Apache-2.0) only for live quotes.

## Citing this package

Cite the release you used, by its tag (`prices-YYYY-MM-DD` for the tables,
`vX.Y.Z` for the code), and the data contract stamped in its rows. A table
from `spacevalue build` is not a release: its `<table>.manifest.json` gives
the package version, data contract, quote snapshot and source commit to cite
instead (General_Research rc-776). If its `source_dirty` is true, the table
came from uncommitted code and the commit alone does not rebuild it.
