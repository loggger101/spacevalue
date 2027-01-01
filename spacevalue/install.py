# -*- coding: utf-8 -*-
"""Install a published price release: its bytes, or nothing.

    spacevalue install prices-2026-12-02c cislunar -o asteroid_pipeline

A release is every destination's table and a manifest of their sha256s
(`release.py` makes one).  This puts one destination's table where a run reads
it, and the rule is that nothing it replaces changes until every byte has been
checked:

    manifest  ->  its tag and data contract  ->  every table, into a folder of
    its own  ->  each one's size and sha256  ->  kept  ->  the one asked for

    <folder>/mineral_value_catalog.csv           the table for the destination
    <folder>/mineral_value_manifest.json         which one that is, for a reader
    <folder>/mineral_value/<tag>/                the whole release, kept, so
                                                 another destination needs no
                                                 network

This was economicspace's Stage 2 until 0.11.0, and is what it calls now.
"""

import json
import os
import shutil
import tempfile
from typing import Optional

from spacecost import say

from .catalog import CONFIG as _CONFIG
from .release import ASSET_MANIFEST, _sha256, table_filename

RELEASES_URL = "https://github.com/loggger101/spacevalue/releases/download"
TABLE = _CONFIG.catalog_filename
RECORD = "mineral_value_manifest.json"
KEPT = "mineral_value"


class ReleaseError(RuntimeError):
    """A release that cannot be installed, and why.  Nothing was replaced."""


def _read(path: str) -> Optional[dict]:
    """A manifest on disk, or None when it is missing or unreadable."""
    try:
        with open(path, encoding="utf-8") as fh:
            found = json.load(fh)
    except (OSError, ValueError):
        return None
    return found if isinstance(found, dict) else None


def _write(path: str, content: dict) -> None:
    """`content` as a manifest is written: whole, or not there."""
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(content, fh, indent=2)
        fh.write("\n")
    os.replace(path + ".tmp", path)


def installed_release(folder: str, record: str = RECORD) -> Optional[dict]:
    """What `install_release` last put into `folder`, by the record it left."""
    return _read(os.path.join(folder, record))


def _fetch(url: str, path: str, timeout: float, what: str) -> None:
    """Save `url` as `path`, or say why there is no `what`."""
    import requests
    try:
        with requests.get(url, stream=True, timeout=timeout) as reply:
            if reply.status_code == 404:
                raise ReleaseError("there is no %s at %s" % (what, url))
            reply.raise_for_status()
            with open(path, "wb") as fh:
                for chunk in reply.iter_content(1 << 20):
                    fh.write(chunk)
    except requests.RequestException as why:
        raise ReleaseError("%s could not be downloaded: %s" % (what, why)) from why


def _check_manifest(manifest: Optional[dict], tag: str, contract: str) -> dict:
    """`manifest` if it is `tag`'s, of the data contract the caller reads."""
    try:
        named, kind, files = (manifest[k] for k in ("release_tag", "pipeline_version", "files"))
        entries = {str(n): (int(e["bytes"]), str(e["sha256"])) for n, e in files.items()}
    except (TypeError, KeyError, ValueError, AttributeError):
        raise ReleaseError("the manifest served for %s is not one" % tag) from None
    if named != tag:
        raise ReleaseError("the manifest served for %s names itself %s" % (tag, named))
    if kind != contract:
        raise ReleaseError("release %s is data contract %s, and this was written for %s"
                           % (tag, kind, contract))
    for name in entries:        # it is somebody else's text until it is checked
        if name in ("", ".", "..") or set(name) & set("/\\:"):
            raise ReleaseError("the manifest of %s names a file %r" % (tag, name))
    return manifest


def _check_file(path: str, entry: dict, name: str) -> None:
    """Refuse a file whose size or sha256 is not the manifest's."""
    size, digest = os.path.getsize(path), _sha256(path)
    if size != entry["bytes"]:
        raise ReleaseError("%s is %d bytes, and the manifest says %d"
                           % (name, size, entry["bytes"]))
    if digest != entry["sha256"]:
        raise ReleaseError("%s has sha256 %s, and the manifest says %s"
                           % (name, digest, entry["sha256"]))


def _kept(tag: str, home: str, contract: str) -> Optional[dict]:
    """The manifest of a release kept whole in `home`, or None.

    Every table is hashed: a manifest beside a table that was edited since
    would vouch for bytes it never saw.
    """
    manifest = _read(os.path.join(home, ASSET_MANIFEST))
    if manifest is None or manifest.get("release_tag") != tag:
        return None
    _check_manifest(manifest, tag, contract)
    try:
        for name, entry in manifest["files"].items():
            _check_file(os.path.join(home, name), entry, name)
    except (OSError, ReleaseError):
        return None
    return manifest


def _download(tag: str, home: str, contract: str, base_url: str, timeout: float) -> dict:
    """Fetch and check the whole release, then keep it in `home`."""
    parent = os.path.dirname(home)
    made = not os.path.isdir(parent)
    os.makedirs(parent, exist_ok=True)
    stage = tempfile.mkdtemp(prefix=".prices_download-", dir=parent)
    try:
        def fetch(name, what):
            """One asset of the release, into the stage; its path."""
            path = os.path.join(stage, name)
            _fetch("%s/%s/%s" % (base_url.rstrip("/"), tag, name), path, timeout, what)
            return path

        listed = fetch(ASSET_MANIFEST, "price release %s" % tag)
        manifest = _check_manifest(_read(listed), tag, contract)
        say("  Release   : %s, quotes %s recorded %s, data contract %s"
            % (tag, manifest.get("quote_snapshot"), manifest.get("catalog_date"), contract))
        for name, entry in sorted(manifest["files"].items()):
            _check_file(fetch(name, "%s in %s" % (name, tag)), entry, name)
        # FILES ARE REPLACED, NOT THE FOLDER: swapping a folder fails where a
        # sync client holds it (WinError 5).  The manifest goes first and comes
        # back last, so it never vouches for tables that are not there.
        os.makedirs(home, exist_ok=True)
        manifest_path = os.path.join(home, ASSET_MANIFEST)
        if os.path.exists(manifest_path):
            os.remove(manifest_path)
        for name in manifest["files"]:
            os.replace(os.path.join(stage, name), os.path.join(home, name))
        _write(manifest_path, manifest)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
        if made and not os.listdir(parent):
            os.rmdir(parent)
    return manifest


def install_release(tag: str, destination: str, folder: str, *, contract: str = "",
                    base_url: str = "", timeout: float = 60, table: str = TABLE,
                    record: str = RECORD, kept: str = KEPT) -> dict:
    """Put `destination`'s table of release `tag` into `folder`; its record.

    `contract` is the data contract the caller was written against, this
    package's unless it says otherwise.  Nothing is downloaded when the
    release is already kept in `folder` and intact.  Raises `ReleaseError`.
    """
    contract = contract or _CONFIG.pipeline_version
    home = os.path.join(folder, kept, tag)
    manifest = _kept(tag, home, contract)
    if manifest is not None:
        say("  OK  %s is kept in %s, and every table's sha256 matches." % (tag, home))
    else:
        manifest = _download(tag, home, contract, base_url or RELEASES_URL, timeout)
    name = table_filename(destination)
    entry = manifest["files"].get(name)
    if entry is None:
        raise ReleaseError("release %s has no table for %s; it has %s"
                           % (tag, destination, ", ".join(sorted(
                               str(e.get("destination")) for e in manifest["files"].values()))))
    target = os.path.join(folder, table)
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    shutil.copyfile(os.path.join(home, name), target + ".installing")
    _check_file(target + ".installing", entry, name)
    os.replace(target + ".installing", target)
    said = dict(entry, release_tag=tag, quote_snapshot=manifest.get("quote_snapshot"),
                catalog_date=manifest.get("catalog_date"), pipeline_version=contract,
                destination=destination)
    _write(os.path.join(folder, record), said)
    return said
