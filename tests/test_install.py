# -*- coding: utf-8 -*-
"""Installing a published release: what lands, and what must never land.

economicspace's Stage 2 is this: whatever goes wrong, a table that prices a
mission is either the release's own bytes or the ones that were there before.
Each way it can go wrong is served by a small web server on this computer.
"""

import contextlib
import functools
import http.server
import json
import os
import threading

import pytest

import spacevalue
from spacevalue import install
from spacevalue.cli import main

TAG = "prices-2026-10-07"


class Shelf(http.server.SimpleHTTPRequestHandler):
    """Serves a folder, keeps a list of what was asked for, and can hang up."""

    def do_GET(self):
        self.server.asked.append(self.path.rsplit("/", 1)[1])
        if self.server.hang_up_at and len(self.server.asked) >= self.server.hang_up_at:
            self.send_response(200)
            self.send_header("Content-Length", "99999")
            self.end_headers()
            self.wfile.write(b"name,kind\r\n")
            return
        super().do_GET()

    def log_message(self, *args):
        """Quiet."""


@pytest.fixture(scope="session")
def published(tmp_path_factory):
    """A release as the publish workflow leaves it, built once."""
    folder = tmp_path_factory.mktemp("published") / TAG
    spacevalue.build_release("metals-2026-10-07", str(folder), tag=TAG)
    return folder


@pytest.fixture
def shelf(published, tmp_path):
    """That release on a web server, in a copy a test may spoil."""
    home = tmp_path / "web" / TAG
    home.mkdir(parents=True)
    for path in published.iterdir():
        (home / path.name).write_bytes(path.read_bytes())
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Shelf, directory=str(tmp_path / "web")))
    server.asked, server.hang_up_at, server.home = [], 0, home
    server.address = "http://127.0.0.1:%d" % server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def folder(tmp_path):
    return tmp_path / "asteroid_pipeline"


def put(shelf, folder, dest="cislunar", tag=TAG, **more):
    """Install `dest` of `tag` from the shelf."""
    return install.install_release(tag, dest, str(folder), base_url=shelf.address, **more)


def everything(folder):
    """{path: bytes} of every file under `folder`."""
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in folder.rglob("*") if p.is_file()} if folder.exists() else {}


@contextlib.contextmanager
def refused(folder, *words):
    """What runs inside is refused, saying `words`, and changes nothing."""
    before = everything(folder)
    with pytest.raises(install.ReleaseError) as why:
        yield
    for word in words:
        assert word in str(why.value), why.value
    assert everything(folder) == before
    assert not [d for d, _, _ in os.walk(folder) if "download" in d]


def test_a_table_and_its_record_are_installed(shelf, folder, published):
    record = put(shelf, folder)
    manifest = json.loads((published / "manifest.json").read_text(encoding="utf-8"))
    name = "mineral_value_catalog.cislunar.csv"
    assert (folder / "mineral_value_catalog.csv").read_bytes() == (published / name).read_bytes()
    assert record == dict(manifest["files"][name], destination="cislunar", release_tag=TAG,
                          quote_snapshot="metals-2026-10-07", catalog_date="2026-10-07",
                          pipeline_version=spacevalue.DATA_VERSION)
    assert install.installed_release(str(folder)) == record
    kept = {n.rsplit("/", 1)[1]: data for n, data in everything(folder / "mineral_value").items()}
    assert kept == {p.name: p.read_bytes() if p.suffix == ".csv" else kept["manifest.json"]
                    for p in published.iterdir()}
    assert json.loads(kept["manifest.json"]) == manifest


def test_a_second_install_asks_for_nothing(shelf, folder):
    put(shelf, folder)
    del shelf.asked[:]
    assert put(shelf, folder, "geo")["destination"] == "geo"
    assert shelf.asked == []


def test_a_kept_table_that_was_edited_is_fetched_again(shelf, folder, published):
    put(shelf, folder)
    kept = folder / "mineral_value" / TAG / "mineral_value_catalog.geo.csv"
    kept.write_bytes(kept.read_bytes().replace(b"1", b"2", 1))
    del shelf.asked[:]
    put(shelf, folder, "geo")
    assert shelf.asked and kept.read_bytes() == (published / kept.name).read_bytes()


@pytest.mark.parametrize("spoil, said", [
    (lambda data: data.replace(b"1", b"2", 1), "sha256"),
    (lambda data: data[:-7], "bytes"),
])
def test_a_table_that_is_not_the_manifests_is_refused(shelf, folder, spoil, said):
    put(shelf, folder / "elsewhere")        # the good release installs
    table = shelf.home / "mineral_value_catalog.mars_orbit.csv"
    table.write_bytes(spoil(table.read_bytes()))
    with refused(folder, table.name, said):
        put(shelf, folder)


def test_a_release_is_whole_or_not_there(shelf, folder):
    """Every table is fetched, so one that is missing stops the install even
    when it is not the one wanted: a change of destination needs no network."""
    (shelf.home / "mineral_value_catalog.leo.csv").unlink()
    with refused(folder, TAG, "mineral_value_catalog.leo.csv"):
        put(shelf, folder)


def test_a_connection_lost_half_way_changes_nothing(shelf, folder):
    put(shelf, folder)
    kept = folder / "mineral_value" / TAG / "mineral_value_catalog.geo.csv"
    kept.write_bytes(b"spoiled")            # so the release is fetched again
    shelf.hang_up_at = len(shelf.asked) + 4
    with refused(folder):
        put(shelf, folder, "geo")


def test_no_connection_at_all(shelf, folder):
    shelf.shutdown()
    shelf.server_close()
    with refused(folder, TAG):
        put(shelf, folder, timeout=2)


def test_a_release_nobody_published(shelf, folder):
    with refused(folder, "there is no price release prices-1999-01-01"):
        put(shelf, folder, tag="prices-1999-01-01")


def test_another_data_contract_is_refused_before_a_table_is_fetched(shelf, folder):
    with refused(folder, "0.0.1", spacevalue.DATA_VERSION):
        put(shelf, folder, contract="0.0.1")
    assert shelf.asked == ["manifest.json"]
    put(shelf, folder)
    with refused(folder, "0.0.1"):          # and from the kept copy, offline
        put(shelf, folder, contract="0.0.1")


def spoil_manifest(shelf, **changed):
    """Rewrite the served manifest with `changed`."""
    path = shelf.home / "manifest.json"
    path.write_text(json.dumps(dict(json.loads(path.read_text(encoding="utf-8")), **changed)),
                    encoding="utf-8")


def test_a_manifest_of_another_release_is_refused(shelf, folder):
    spoil_manifest(shelf, release_tag="prices-2026-10-08")
    with refused(folder, TAG, "prices-2026-10-08"):
        put(shelf, folder)


@pytest.mark.parametrize("name", ["../outside.csv", "a/b.csv", "C:\\outside.csv", "", ".."])
def test_a_manifest_cannot_name_a_file_outside_the_folder(shelf, folder, name):
    spoil_manifest(shelf, files={name: {"bytes": 1, "sha256": "0"}})
    with refused(folder, repr(name)):
        put(shelf, folder)


@pytest.mark.parametrize("text", ["[]", "{", '{"release_tag": "%s"}' % TAG])
def test_a_manifest_that_is_none_is_refused(shelf, folder, text):
    (shelf.home / "manifest.json").write_text(text, encoding="utf-8")
    with refused(folder, "manifest"):
        put(shelf, folder)


def test_a_destination_the_release_does_not_price(shelf, folder):
    put(shelf, folder)
    with refused(folder, "venus_orbit", "cislunar"):
        put(shelf, folder, "venus_orbit")


def test_nothing_is_installed_where_nothing_was(tmp_path):
    assert install.installed_release(str(tmp_path)) is None
    (tmp_path / "mineral_value_manifest.json").write_text("{", encoding="utf-8")
    assert install.installed_release(str(tmp_path)) is None


def test_the_command_line(shelf, folder, capsys, monkeypatch):
    monkeypatch.setattr(install, "RELEASES_URL", shelf.address)
    assert main(["install", TAG, "leo", "-o", str(folder)]) == 0
    assert "leo" in capsys.readouterr().out
    assert install.installed_release(str(folder))["destination"] == "leo"
    assert main(["install", "prices-1999-01-01", "leo", "-o", str(folder)]) == 1
    assert "FAIL" in capsys.readouterr().out
