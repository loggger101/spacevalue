# -*- coding: utf-8 -*-
"""A price release, and the gate that decides whether it may be published.

The release is built once per module from the seed snapshot.  Every defect
below is planted on a copy of it, and each must fail `check_release`: a gate
that passes a damaged release is the failure economicspace would inherit,
because it trusts whatever the manifest vouches for.
"""

import hashlib
import json
import os
import shutil

import pandas as pd
import pytest

import spacevalue
from spacevalue import catalog
from spacevalue.release import (ASSET_MANIFEST, build_release, check_release,
                                solar_system_table)

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "data", "prices-2026-10-07")


@pytest.fixture(scope="module")
def release(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("release"))
    build_release("metals-2026-10-07", out)
    return out


@pytest.fixture
def copy(release, tmp_path):
    dest = str(tmp_path / "copy")
    shutil.copytree(release, dest)
    return dest


def _manifest(d):
    with open(os.path.join(d, ASSET_MANIFEST), encoding="utf-8") as fh:
        return json.load(fh)


def _write_manifest(d, m):
    with open(os.path.join(d, ASSET_MANIFEST), "w", encoding="utf-8") as fh:
        json.dump(m, fh, indent=2)


def test_a_fresh_release_passes(release):
    assert check_release(release) == []


def test_the_release_is_tagged_and_dated_by_its_quotes(release):
    m = _manifest(release)
    assert m["release_tag"] == "prices-2026-10-07"
    assert m["catalog_date"] == "2026-10-07"
    assert m["pipeline_version"] == spacevalue.DATA_VERSION
    assert m["package_version"] == spacevalue.__version__
    assert m["quote_snapshot"] == "metals-2026-10-07"
    assert sorted(m["destinations"]) == sorted(catalog.DELIVERY_DESTINATIONS)


def test_the_release_tables_are_the_fixtures(release):
    for d in catalog.DELIVERY_DESTINATIONS:
        name = spacevalue.table_filename(d)
        a = open(os.path.join(release, name), "rb").read()
        b = open(os.path.join(FIXTURES, name), "rb").read()
        assert a == b, name


def test_the_solar_system_is_every_hub_as_it_is(release):
    """Each hub's rows to the byte, so a run of them all prices as a run to one does."""
    lines = open(os.path.join(release, spacevalue.table_filename("solar_system")), "rb").read()
    header, _, rows = lines.partition(b"\r\n")
    for hub in spacevalue.HUBS:
        its = open(os.path.join(release, spacevalue.table_filename(hub)), "rb").read()
        assert its.startswith(header + b"\r\n") and rows.startswith(its[len(header) + 2:]), hub
        rows = rows[len(its) - len(header) - 2:]
    assert rows == b"" and "earth_surface" not in spacevalue.HUBS and len(spacevalue.HUBS) == 7


def test_a_solar_system_table_with_another_price_fails(copy):
    """Under a manifest that vouches for it: only the hubs' own tables say it is wrong."""
    name = spacevalue.table_filename("solar_system")
    path = os.path.join(copy, name)
    raw = open(path, "rb").read().replace(b"cislunar", b"cislunaR", 1)
    open(path, "wb").write(raw)
    m = _manifest(copy)
    m["files"][name].update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    _write_manifest(copy, m)
    assert check_release(copy) == ["%s is not the hubs' tables one after another" % name]


def test_a_release_is_never_written_over(release):
    with pytest.raises(FileExistsError):
        build_release("metals-2026-10-07", release)


def test_a_release_cannot_be_built_live():
    with pytest.raises((FileNotFoundError, ValueError)):
        build_release("", "unused")


# ---------------------------------------------------------- planted defects
def test_an_edited_table_is_caught(copy):
    p = os.path.join(copy, spacevalue.table_filename("cislunar"))
    data = bytearray(open(p, "rb").read())
    i = data.index(b"water")
    data[i] = ord("W")                            # same length, one byte
    open(p, "wb").write(bytes(data))
    assert any("does not match" in x for x in check_release(copy))


def test_a_missing_table_is_caught(copy):
    os.remove(os.path.join(copy, spacevalue.table_filename("gto")))
    assert any("missing" in x for x in check_release(copy))


def test_a_destination_left_out_is_caught(copy):
    m = _manifest(copy)
    del m["files"][spacevalue.table_filename("geo")]
    _write_manifest(copy, m)
    assert any("no table for geo" in x for x in check_release(copy))


def test_another_data_contract_is_caught(copy):
    m = _manifest(copy)
    m["pipeline_version"] = "1.16.0"
    _write_manifest(copy, m)
    assert any("data contract" in x for x in check_release(copy))


def test_quotes_that_are_not_the_snapshots_are_caught(copy):
    m = _manifest(copy)
    m["quotes"][0]["close"] = repr(float(m["quotes"][0]["close"]) + 1.0)
    _write_manifest(copy, m)
    assert any("not the snapshot" in x for x in check_release(copy))


def _sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


@pytest.mark.parametrize("damage", [
    lambda q: q[0].update(unit="lb"),
    lambda q: q[0].update(source="elsewhere"),
    lambda q: q[0].update(close_date="1999-01-01"),
    lambda q: q[0].pop("unit"),
    lambda q: q[0].pop("source"),
    lambda q: q[0].pop("close_date"),
    lambda q: q.append(dict(q[0])),
    lambda q: q.append({**q[0], "source": "elsewhere"}),
], ids=["wrong-unit", "wrong-source", "wrong-date", "no-unit", "no-source",
        "no-date", "duplicate", "conflicting-duplicate"])
def test_every_declared_quote_field_is_held_to_the_snapshot(copy, damage):
    m = _manifest(copy)
    damage(m["quotes"])
    _write_manifest(copy, m)
    assert any("not the snapshot" in b for b in check_release(copy))


def test_the_order_of_the_quotes_does_not_matter(copy):
    m = _manifest(copy)
    m["quotes"].reverse()
    _write_manifest(copy, m)
    assert check_release(copy) == []


def _rehash(d, fname, edit):
    """Edit one table and vouch for it, so only the content can give it away."""
    path = os.path.join(d, fname)
    t = pd.read_csv(path, dtype=str, keep_default_na=False)
    edit(t)
    t.to_csv(path, index=False, lineterminator="\r\n")
    whole = os.path.join(d, spacevalue.table_filename("solar_system"))
    with open(whole, "wb") as fh:
        fh.write(solar_system_table(d))
    m = _manifest(d)
    for one in (path, whole):
        m["files"][os.path.basename(one)].update(bytes=os.path.getsize(one), sha256=_sha(one))
    _write_manifest(d, m)


def _set(t, name, col, value):
    t.loc[t["name"] == name, col] = value


EARTH = spacevalue.table_filename("earth_surface")
CISLUNAR = spacevalue.table_filename("cislunar")
GEO = spacevalue.table_filename("geo")


def _add(t, name, col, amount):
    _set(t, name, col, str(float(t.loc[t["name"] == name, col].iloc[0]) + amount))


def _double(t, name, col):
    _add(t, name, col, float(t.loc[t["name"] == name, col].iloc[0]))


@pytest.mark.parametrize("fname, edit", [
    (EARTH, lambda t: (_double(t, "gold", "live_price_usd_per_kg"),
                       _double(t, "gold", "price_usd_per_kg"))),
    (CISLUNAR, lambda t: (_double(t, "gold", "live_price_usd_per_kg"),
                          _double(t, "gold", "terrestrial_price_usd_per_kg"),
                          _add(t, "gold", "price_usd_per_kg", 1000.0))),
    (EARTH, lambda t: _add(t, "gold", "price_usd_per_kg", 1000.0)),
    (GEO, lambda t: _add(t, "gold", "price_usd_per_kg", 1000.0)),
    (EARTH, lambda t: _set(t, "gold", "live_price_date", "1999-01-01")),
    (EARTH, lambda t: _set(t, "gold", "live_price_source", "elsewhere")),
    (EARTH, lambda t: _set(t, "palladium", "name", "gold")),
], ids=["live-earth", "live-cislunar", "final-earth", "final-geo", "date", "source",
        "duplicate-metal"])
def test_a_quoted_row_is_held_to_its_quote_behind_a_good_checksum(copy, fname, edit):
    _rehash(copy, fname, edit)
    bad = check_release(copy)
    assert bad and all(fname in b for b in bad), bad


def test_a_reassigned_ticker_is_caught(copy):
    def swap(t):
        at = t["live_price_source"] != ""
        t.loc[at, "live_price_source"] = list(t.loc[at, "live_price_source"])[::-1]
    _rehash(copy, EARTH, swap)
    assert any("is quoted by" in b for b in check_release(copy))


def test_a_rewritten_table_with_the_same_numbers_passes(copy):
    _rehash(copy, EARTH, lambda t: None)
    assert check_release(copy) == []


def test_a_table_rewritten_with_lf_is_caught(copy):
    """Rehashed to match, so only the line-ending rule can see it."""
    import hashlib
    name = spacevalue.table_filename("leo")
    p = os.path.join(copy, name)
    data = open(p, "rb").read().replace(b"\r\n", b"\n")
    open(p, "wb").write(data)
    m = _manifest(copy)
    m["files"][name]["bytes"] = len(data)
    m["files"][name]["sha256"] = hashlib.sha256(data).hexdigest()
    _write_manifest(copy, m)
    assert any("CRLF" in x for x in check_release(copy))


def test_a_blank_price_not_marked_unpriced_is_caught(copy):
    """Rehashed to match, so only the price rule can see it."""
    import hashlib

    import pandas as pd
    name = spacevalue.table_filename("cislunar")
    p = os.path.join(copy, name)
    t = pd.read_csv(p, float_precision="round_trip", keep_default_na=False,
                    dtype=str)
    t.loc[t["name"] == "water", "price_usd_per_kg"] = ""
    t.to_csv(p, index=False, lineterminator="\r\n")
    data = open(p, "rb").read()
    m = _manifest(copy)
    m["files"][name]["bytes"] = len(data)
    m["files"][name]["sha256"] = hashlib.sha256(data).hexdigest()
    _write_manifest(copy, m)
    assert any("not marked unpriced" in x for x in check_release(copy))


def test_no_manifest_is_caught(tmp_path):
    assert check_release(str(tmp_path)) != []


# The source commit a manifest names.  Every release published before 0.8.8
# says "" here: the publish workflow ran an installed copy, whose directory is
# no checkout.  These use throwaway repositories, so they hold whichever way
# the package under test was installed.

def _git(cwd, *args):
    import subprocess
    return subprocess.run(["git", "-C", str(cwd)] + list(args), check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / "f.txt").write_text("one\n")
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "g.txt").write_text("two\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t",
         "-c", "commit.gpgsign=false", "commit", "-q", "-m", "seed")
    return tmp_path


def test_the_source_is_the_checkout_holding_the_package(repo):
    from spacevalue.release import _source_state
    assert _source_state(str(repo)) == (_git(repo, "rev-parse", "HEAD"), False)


def test_an_enclosing_repository_is_not_the_source(repo):
    """An installed copy in a project's .venv sits below that project's top
    level; the project's HEAD is not the commit this package came from."""
    from spacevalue.release import _source_state
    assert _source_state(str(repo / "site")) == ("", None)


def test_uncommitted_changes_are_named(repo):
    from spacevalue.release import _source_state
    (repo / "f.txt").write_text("changed\n")
    assert _source_state(str(repo))[1] is True


def test_outside_any_checkout_the_source_is_unknown(tmp_path):
    from spacevalue.release import _source_state
    assert _source_state(str(tmp_path)) == ("", None)


def test_the_manifest_names_its_source_state(release):
    m = _manifest(release)
    assert "source_commit" in m and "source_dirty" in m
    assert (m["source_dirty"] is None) == (m["source_commit"] == "")


def test_a_table_for_no_destination_is_caught(copy):
    """A table for a destination the package does not price, consistent with
    itself (its rows, its name, its hash), is a table nothing vouches for."""
    src = os.path.join(copy, spacevalue.table_filename("leo"))
    t = pd.read_csv(src, keep_default_na=False, dtype=str)
    t["delivery_destination"] = "venus_orbit"
    name = spacevalue.table_filename("venus_orbit")
    p = os.path.join(copy, name)
    t.to_csv(p, index=False, lineterminator="\r\n")
    data = open(p, "rb").read()
    m = _manifest(copy)
    m["files"][name] = {"destination": "venus_orbit", "rows": len(t),
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest()}
    _write_manifest(copy, m)
    assert any("venus_orbit" in x for x in check_release(copy))
