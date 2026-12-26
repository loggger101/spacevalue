# -*- coding: utf-8 -*-
"""Command line: `spacevalue` or `python -m spacevalue`.

    spacevalue show cislunar --quotes metals-2026-10-07
                                        one destination's table, printed
    spacevalue build cislunar --quotes metals-2026-10-07 -o out/
                                        write one destination's table
    spacevalue build cislunar --live    the same from today's closes
    spacevalue release --quotes metals-2026-10-07 -o dist/
                                        every destination, plus manifest.json
    spacevalue check-release dist/      the gate a release must pass
    spacevalue install prices-2026-12-02c cislunar -o out/
                                        a published release's table, checked
    spacevalue quotes list              the recorded metal snapshots
    spacevalue quotes check             hold each one to SHA256SUMS
    spacevalue quotes record            record the last finished closes

`build`, `release`, `install` and `quotes record` are the only ones that write.
Printed text is ASCII, because Windows gives a redirected stdout cp1252 and
one non-ASCII character there kills the run.
"""

import argparse
import dataclasses
import json
import os
import sys

from spacecost import quotes as _quotes
from spacecost import set_verbose

from . import __version__
from . import catalog as _catalog
from . import install as _install
from .release import _sha256, _source_state, build_release, check_release

_PREVIEW = ["name", "kind", "price_usd_per_kg", "price_basis", "value_route",
            "live_price_source", "annual_market_kg"]


def _quoted_rows(table) -> int:
    """Rows priced from a quote (live or recorded), not a reference row."""
    if "live_price_source" not in table.columns:
        return 0
    return int(table["live_price_source"].notna().sum())


def _live_quoted_nothing(args, table) -> bool:
    """True, and said on stderr, when `--live` was asked and nothing quoted.

    The library carries on with reference prices and warns in its banner
    (a pipeline stage should not die with a market feed), but `-q` hides the
    banner, and someone who typed `--live` asked for live prices.
    """
    if not args.live or _quoted_rows(table):
        return False
    print("FAIL  --live quoted nothing: every price is a reference row "
          "(is spacevalue[live] installed?)", file=sys.stderr)
    return True


def write_build_manifest(cfg, table) -> str:
    """Write `<table>.manifest.json` beside a standalone build's CSV.

    WHAT TO CITE, TRAVELLING WITH THE TABLE.  CITATIONS.md asks for the
    package release beside the data contract, and the CSV's rows carry only
    the contract (General_Research rc-776).  A standalone build is not a
    release, so `release_tag` is null and says so; `release` writes the
    full manifest.json.  Values are untouched: this file only names the build.
    """
    out_dir = cfg.resolved_output_dir()
    csv_path = os.path.join(out_dir, cfg.catalog_filename)
    stem = os.path.splitext(cfg.catalog_filename)[0]
    path = os.path.join(out_dir, stem + ".manifest.json")
    commit, dirty = _source_state()
    manifest = {
        "release_tag": None,
        "release_tag_note": "a standalone build, not a published release",
        "package_version": __version__,
        "pipeline_version": cfg.pipeline_version,
        "catalog_date": str(table["catalog_date"].iloc[0]),
        "delivery_destination": cfg.delivery_destination,
        "quote_snapshot": cfg.quote_snapshot or None,
        "live_quotes": bool(cfg.use_yfinance),
        # What was asked is `live_quotes`; what came back is this.
        "quoted_rows": _quoted_rows(table),
        "source_commit": commit or None,
        "source_dirty": dirty,
        "file": {"name": cfg.catalog_filename, "rows": int(len(table)),
                 "sha256": _sha256(csv_path)},
    }
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    return path


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spacevalue",
        description="What a kilogram of asteroid material is worth, and where.")
    p.add_argument("--version", action="version",
                   version="spacevalue %s (data contract %s)"
                   % (__version__, _catalog.CONFIG.pipeline_version))
    sub = p.add_subparsers(dest="command", required=True)
    dests = list(_catalog.DELIVERY_DESTINATIONS)

    for name, helptext in (("show", "print one destination's table"),
                           ("build", "write one destination's table")):
        c = sub.add_parser(name, help=helptext)
        c.add_argument("destination", choices=dests)
        src = c.add_mutually_exclusive_group()
        src.add_argument("--quotes", default="", metavar="SNAPSHOT",
                         help="price metals from a recorded snapshot")
        src.add_argument("--live", action="store_true",
                         help="fetch today's closes (needs spacevalue[live])")
        if name == "build":
            c.add_argument("-o", "--output-dir", default="",
                           help="where to write (default: "
                                "$SPACEVALUE_OUTPUT_DIR, else ./spacevalue_data)")
            c.add_argument("-q", "--quiet", action="store_true")
        else:
            c.add_argument("-n", "--rows", type=int, default=0,
                           help="only the first N rows")

    r = sub.add_parser("release", help="every destination's table from one "
                                       "snapshot, plus manifest.json")
    r.add_argument("--quotes", required=True, metavar="SNAPSHOT")
    r.add_argument("-o", "--output-dir", required=True)
    r.add_argument("--tag", default=None,
                   help="release tag (default: prices-<recorded date>)")

    k = sub.add_parser("check-release", help="the gate a release must pass")
    k.add_argument("directory")

    i = sub.add_parser("install", help="a published release's table for one "
                                       "destination, every byte checked")
    i.add_argument("tag", help="e.g. prices-2026-12-02c")
    i.add_argument("destination", choices=dests)
    i.add_argument("-o", "--output-dir", required=True)

    q = sub.add_parser("quotes", help="the recorded metal-quote snapshots")
    qa = q.add_subparsers(dest="action", required=True)
    qa.add_parser("list", help="name every snapshot, oldest first")
    qa.add_parser("check", help="hold every snapshot to SHA256SUMS")
    qa.add_parser("record", help="fetch the last finished close of each "
                                 "metal ticker and write a new snapshot")
    return p


def _config(args, **extra):
    return dataclasses.replace(
        _catalog.CONFIG, delivery_destination=args.destination,
        quote_snapshot=args.quotes, use_yfinance=args.live, **extra)


def main(argv=None) -> int:
    """Entry point.  Returns a process exit code."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    args = _parser().parse_args(argv)

    if args.command == "show":
        # Built into a scratch directory: `show` writes nothing you keep.
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            table = _catalog.build_mineral_value_catalog(
                _config(args, output_dir=tmp))
        cols = [c for c in _PREVIEW if c in table.columns]
        failed = _live_quoted_nothing(args, table)   # the whole table, not -n
        if args.rows:
            table = table.head(args.rows)
        print(table[cols].to_string(index=False))
        return 1 if failed else 0

    if args.command == "build":
        set_verbose(not args.quiet)
        cfg = _config(args, output_dir=args.output_dir)
        table = _catalog.build_mineral_value_catalog(cfg)
        if len(table):
            write_build_manifest(cfg, table)
        if args.quiet:
            print(os.path.join(cfg.resolved_output_dir(), cfg.catalog_filename))
        return 1 if _live_quoted_nothing(args, table) else 0

    if args.command == "release":
        set_verbose(True)
        manifest = build_release(args.quotes, args.output_dir, tag=args.tag)
        bad = check_release(args.output_dir)
        for line in bad:
            print("FAIL  " + line)
        if not bad:
            print("OK  %s: %d tables, data contract %s, quotes %s"
                  % (manifest["release_tag"], len(manifest["files"]),
                     manifest["pipeline_version"], manifest["quote_snapshot"]))
        return 1 if bad else 0

    if args.command == "check-release":
        bad = check_release(args.directory)
        for line in bad:
            print("FAIL  " + line)
        if not bad:
            print("OK  %s passes" % args.directory)
        return 1 if bad else 0

    if args.command == "install":
        set_verbose(True)
        try:
            said = _install.install_release(args.tag, args.destination, args.output_dir)
        except _install.ReleaseError as why:
            print("FAIL  %s.  Nothing was installed." % why)
            return 1
        print("OK  %s for %s, %d rows, data contract %s, in %s"
              % (said["release_tag"], said["destination"], said["rows"],
                 said["pipeline_version"], args.output_dir))
        return 0

    if args.command == "quotes":
        if args.action == "list":
            for name in _quotes.list_snapshots(_catalog.QUOTES_DIR):
                rows = _quotes.load_snapshot(name, _catalog.QUOTES_DIR)
                print("%-22s %s" % (name, " ".join(
                    "%s=%r" % (q.ticker, q.close) for q in rows)))
            return 0
        if args.action == "check":
            bad = _quotes.check_snapshots(_catalog.QUOTES_DIR)
            for line in bad:
                print("FAIL  " + line)
            if not bad:
                print("OK  %d snapshot(s) match %s" % (
                    len(_quotes.list_snapshots(_catalog.QUOTES_DIR)),
                    _quotes.SUMS_FILE))
            return 1 if bad else 0
        # The snapshot lands in this package's quotes/ folder.  For an
        # installed copy that is site-packages, where it is never committed,
        # and a release is built only from a committed snapshot.
        if not _source_state()[0]:
            print("FAIL  quotes record writes into %s, which is not a git "
                  "checkout of spacevalue.  Run it from a clone (pip install "
                  "-e .[freight]) and commit the new file." % _catalog.QUOTES_DIR,
                  file=sys.stderr)
            return 1
        set_verbose(True)
        path = _quotes.record_snapshot("metals", _catalog.metal_tickers(),
                                       _catalog.QUOTES_DIR)
        print("wrote " + path)
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
