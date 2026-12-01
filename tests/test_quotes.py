# -*- coding: utf-8 -*-
"""The recorded metal quotes, and a table priced from them.

The snapshot code is spacecost's (`spacecost.quotes`), tested there.  What is
tested here is this package's use of it: the committed metal snapshots match
their checksums, the seed is the five closes economicspace's tables recorded,
a recorded build is the build those closes would have made live, and a build
that asks for both live and recorded quotes is refused.
"""

import dataclasses
import sys
import types

import pandas as pd
import pytest

from spacecost import quotes
from spacevalue import catalog

SEED = "metals-2026-10-07"


def test_every_committed_metal_snapshot_matches_its_checksum():
    assert quotes.check_snapshots(catalog.QUOTES_DIR) == []


def test_every_snapshot_quotes_every_ticker_a_row_reads():
    for name in quotes.list_snapshots(catalog.QUOTES_DIR):
        rows = quotes.load_snapshot(name, catalog.QUOTES_DIR)
        assert quotes.missing(rows, catalog.metal_tickers()) == [], name


def test_the_tickers_are_the_five_comex_and_nymex_metals():
    assert catalog.metal_tickers() == {
        "GC=F": "troy_oz", "SI=F": "troy_oz", "PL=F": "troy_oz",
        "PA=F": "troy_oz", "HG=F": "lb"}


def test_the_seed_holds_the_closes_economicspace_recorded():
    rows = quotes.closes_by_ticker(quotes.load_snapshot(SEED, catalog.QUOTES_DIR))
    assert {t: q.close for t, q in rows.items()} == {
        "GC=F": 4175.2998046875, "PL=F": 1713.4000244140625, "PA=F": 1212.5,
        "HG=F": 6.6479997634887695, "SI=F": 61.2599983215332}


class _Ticker(object):
    def __init__(self, symbol):
        self.symbol = symbol

    def history(self, period=None, auto_adjust=None):
        q = quotes.closes_by_ticker(
            quotes.load_snapshot(SEED, catalog.QUOTES_DIR))[self.symbol]
        return pd.DataFrame({"Close": [q.close]},
                            index=pd.to_datetime([q.close_date]))


def test_a_recorded_build_is_the_live_build_of_the_same_closes(monkeypatch):
    module = types.ModuleType("yfinance")
    module.Ticker = _Ticker
    monkeypatch.setitem(sys.modules, "yfinance", module)
    live = catalog.fetch_yfinance(dataclasses.replace(catalog.CONFIG,
                                                      use_yfinance=True))
    recorded = catalog.snapshot_metal_prices(
        dataclasses.replace(catalog.CONFIG, quote_snapshot=SEED))
    pd.testing.assert_frame_equal(live, recorded, check_exact=True)


def test_live_and_recorded_together_are_refused(tmp_path):
    cfg = dataclasses.replace(catalog.CONFIG, use_yfinance=True,
                              quote_snapshot=SEED, output_dir=str(tmp_path))
    with pytest.raises(ValueError, match="not both"):
        catalog.build_mineral_value_catalog(cfg)


def test_a_snapshot_missing_a_metal_is_refused(tmp_path, monkeypatch):
    rows = [q for q in quotes.load_snapshot(SEED, catalog.QUOTES_DIR)
            if q.ticker != "PA=F"]
    quotes.write_snapshot("metals-2026-10-08", rows, str(tmp_path))
    monkeypatch.setattr(catalog, "QUOTES_DIR", str(tmp_path))
    with pytest.raises(ValueError, match="no PA=F quote"):
        catalog.load_metal_snapshot("metals-2026-10-08")


def test_metals_dev_is_not_consulted_in_a_recorded_build(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(catalog, "fetch_metals_dev",
                        lambda c: called.append(c) or pd.DataFrame())
    cfg = dataclasses.replace(catalog.CONFIG, quote_snapshot=SEED,
                              metals_api_key="a-real-key",
                              output_dir=str(tmp_path))
    catalog.build_mineral_value_catalog(cfg)
    assert called == []


def test_the_default_build_needs_no_network(tmp_path, monkeypatch):
    """Off by default: nothing reaches yfinance unless asked."""
    monkeypatch.setitem(sys.modules, "yfinance", None)    # import would fail
    cfg = dataclasses.replace(catalog.CONFIG, output_dir=str(tmp_path),
                              use_metals_api=False)
    t = catalog.build_mineral_value_catalog(cfg)
    assert t["live_price_source"].isna().all()


def test_a_standalone_build_names_what_to_cite(tmp_path, monkeypatch):
    """`spacevalue build` leaves a manifest beside its CSV (rc-776)."""
    import json
    import os
    import spacevalue
    from spacevalue.cli import main
    monkeypatch.setitem(sys.modules, "yfinance", None)
    assert main(["build", "cislunar", "--quotes", "metals-2026-10-07",
                 "-o", str(tmp_path), "-q"]) == 0
    names = os.listdir(str(tmp_path))
    man = [n for n in names if n.endswith(".manifest.json")]
    assert len(man) == 1, names
    m = json.load(open(os.path.join(str(tmp_path), man[0]), encoding="utf-8"))
    assert m["package_version"] == spacevalue.__version__
    assert m["release_tag"] is None and m["quote_snapshot"] == "metals-2026-10-07"
    assert m["delivery_destination"] == "cislunar"
    assert m["file"]["name"] in names and len(m["file"]["sha256"]) == 64


def test_a_build_manifest_counts_the_quoted_rows(tmp_path, monkeypatch):
    import json
    import os
    from spacevalue.cli import main
    monkeypatch.setitem(sys.modules, "yfinance", None)
    assert main(["build", "leo", "--quotes", "metals-2026-10-07",
                 "-o", str(tmp_path), "-q"]) == 0
    man = [n for n in os.listdir(str(tmp_path)) if n.endswith(".manifest.json")]
    m = json.load(open(os.path.join(str(tmp_path), man[0]), encoding="utf-8"))
    assert m["quoted_rows"] == len(catalog.metal_tickers())


@pytest.mark.parametrize("command", ["build", "show"])
def test_live_that_quotes_nothing_fails_the_command(tmp_path, monkeypatch,
                                                     capsys, command):
    """Until 0.8.8, `build --live -q` with no quote to be had exited 0, said
    nothing, and wrote `"live_quotes": true` over reference prices only."""
    import json
    import os
    from spacevalue.cli import main
    monkeypatch.setitem(sys.modules, "yfinance", None)    # not installed
    argv = [command, "leo", "--live"]
    argv += ["-o", str(tmp_path), "-q"] if command == "build" else ["-n", "1"]
    assert main(argv) == 1
    assert "quoted nothing" in capsys.readouterr().err
    if command == "build":
        man = [n for n in os.listdir(str(tmp_path)) if n.endswith(".manifest.json")]
        m = json.load(open(os.path.join(str(tmp_path), man[0]), encoding="utf-8"))
        assert m["live_quotes"] is True and m["quoted_rows"] == 0


@pytest.mark.parametrize("argv", [["show", "leo", "--live", "-n", "1"],
                                  ["build", "leo", "--live", "-q"]])
def test_live_that_quotes_passes_the_command(tmp_path, monkeypatch, argv):
    """`show -n 1` prints one row, usually not a quoted one; the quotes still
    counted."""
    from spacevalue.cli import main
    rows = [quotes.Quote(t, "yfinance", 100.0, u, "2026-10-06", "2026-10-07", "")
            for t, u in catalog.metal_tickers().items()]
    monkeypatch.setattr(catalog._quotes, "fetch_closes",
                        lambda tickers, **kw: (list(rows), []))
    if argv[0] == "build":
        argv = argv + ["-o", str(tmp_path)]
    assert main(argv) == 0


def test_record_refuses_outside_a_checkout(monkeypatch, capsys):
    """An installed copy's quotes/ is in site-packages: a snapshot written
    there is never committed, and a release is built only from committed ones."""
    from spacevalue import cli
    called = []
    monkeypatch.setattr(cli, "_source_state", lambda: ("", None))
    monkeypatch.setattr(cli._quotes, "record_snapshot",
                        lambda *a, **k: called.append(a) or "x")
    assert cli.main(["quotes", "record"]) == 1
    assert called == [], "nothing is fetched or written"
    assert "checkout" in capsys.readouterr().err


def test_record_runs_in_a_checkout(monkeypatch, capsys):
    from spacevalue import cli
    called = []
    monkeypatch.setattr(cli, "_source_state", lambda: ("abc", False))
    monkeypatch.setattr(cli._quotes, "record_snapshot",
                        lambda *a, **k: called.append(a) or "path/metals-x.csv")
    assert cli.main(["quotes", "record"]) == 0
    assert len(called) == 1 and "path/metals-x.csv" in capsys.readouterr().out
