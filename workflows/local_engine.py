"""The frozen compiler ("engine") kept in this repository.

``engine/`` holds the compiler files that build the registers, the review queue and
the recipe candidate. ``engine/MANIFEST.json`` names where they came from and lists
every file with its Git blob id, so each copy can be checked file by file against
the published upstream tree. Nothing here reads another repository.
"""

import argparse
import hashlib
import json
from pathlib import Path
import shutil

from git_snapshot import require

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "engine"
MANIFEST = "MANIFEST.json"
# Files that describe the copy and are not part of the compiler tree.
NOTES = {MANIFEST, "README.md", "LICENSE"}
SCRIPTS = "scripts/"


def blob_id(data):
    """Git's object id for file content, computed without Git."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def manifest(home=HOME):
    return json.loads((home / MANIFEST).read_bytes())


def verify(home=HOME):
    """Require the stored tree to be exactly the files the manifest lists."""
    record = manifest(home)
    listed = record["files"]
    omitted = record.get("omitted", {})
    require(not (listed.keys() & omitted.keys()), "Engine file both active and omitted")
    for name, meta in omitted.items():
        require(
            name.startswith(("pipeline/t4_audit/", "schema/design/"))
            and set(meta) == {"blob", "mode"}
            and len(meta["blob"]) == 40
            and all(c in "0123456789abcdef" for c in meta["blob"])
            and meta["mode"] in {"100644", "100755"},
            f"Invalid omitted archive record: {name}",
        )
    present = {
        p.relative_to(home).as_posix()
        for p in home.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    } - NOTES
    require(
        present == set(listed),
        "Engine files differ from the manifest: "
        + ", ".join(sorted(present ^ set(listed))[:5]),
    )
    for name, meta in listed.items():
        path = home / name
        require(
            not path.is_symlink() and blob_id(path.read_bytes()) == meta["blob"],
            f"Engine file changed: {name}",
        )
    return listed


def original(name, home=HOME):
    """Return one engine file exactly as imported, checked against the manifest."""
    meta = manifest(home)["files"].get(name)
    require(meta, f"Not an engine file: {name}")
    require("upstream" not in meta, f"Engine file no longer as imported: {name}")
    data = (home / name).read_bytes()
    require(blob_id(data) == meta["blob"], f"Engine file changed: {name}")
    return data


def materialize(destination, home=HOME, *, scripts=False):
    """Write a private working copy of the engine into a new directory."""
    destination = Path(destination)
    require(
        not destination.exists() or not any(destination.iterdir()),
        "Select a new directory for the engine",
    )
    for name in verify(home):
        if name.startswith(SCRIPTS) and not scripts:
            continue
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(home / name, target)
        shutil.copymode(home / name, target)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["verify"])
    parser.parse_args()
    files = verify()
    print(f"{len(files)} engine files match the manifest.")


if __name__ == "__main__":
    main()
