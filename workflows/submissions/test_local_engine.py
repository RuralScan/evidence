import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import local_engine  # noqa: E402
from git_snapshot import git, snapshot  # noqa: E402
import check_registers  # noqa: E402


def small_home(folder, files):
    home = Path(folder) / "engine"
    listed = {}
    for name, data in files.items():
        path = home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        listed[name] = {"blob": local_engine.blob_id(data), "mode": "100644"}
    (home / local_engine.MANIFEST).write_text(json.dumps({"files": listed}))
    return home


def tree(root):
    """List a working tree the way the manifest lists the stored engine."""
    return {
        path.relative_to(root).as_posix(): {
            "blob": local_engine.blob_id(path.read_bytes()),
            "mode": "100755" if os.access(path, os.X_OK) else "100644",
        }
        for path in root.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }


class StoredEngine(unittest.TestCase):
    def test_stored_files_match_the_manifest(self):
        files = local_engine.verify()
        self.assertTrue({"src/nbs_ruralscan/__init__.py"} <= files.keys())

    def test_committed_files_match_the_manifest(self):
        listed = {
            name: {"blob": meta["blob"], "mode": meta["mode"]}
            for name, meta in local_engine.manifest()["files"].items()
        }
        committed = {}
        for line in (
            git("ls-files", "-s", "--", "engine", cwd=local_engine.ROOT)
            .decode()
            .splitlines()
        ):
            meta, name = line.split("\t", 1)
            mode, blob, _ = meta.split()
            committed[name.removeprefix("engine/")] = {"blob": blob, "mode": mode}
        for note in local_engine.NOTES:
            committed.pop(note, None)
        self.assertEqual(committed, listed)

    @unittest.skipUnless(os.environ.get("CIAT_TEST_REPO"), "Requires upstream history")
    def test_copy_is_the_tree_the_writer_used_to_fetch(self):
        record = local_engine.manifest()
        source = record["source"]
        with TemporaryDirectory() as tmp:
            fetched = Path(tmp) / "fetched"
            snapshot(
                fetched,
                "",
                source["revision"],
                source["patterns"],
                Path(os.environ["CIAT_TEST_REPO"]),
            )
            copied = local_engine.materialize(Path(tmp) / "copied", scripts=True)
            upstream = tree(fetched)
            self.assertEqual(
                {
                    name: {
                        "blob": meta.get("upstream", meta["blob"]),
                        "mode": meta["mode"],
                    }
                    for name, meta in {
                        **record["files"], **record.get("omitted", {})
                    }.items()
                },
                upstream,
            )
            self.assertEqual(
                tree(copied),
                {
                    name: {"blob": meta["blob"], "mode": meta["mode"]}
                    for name, meta in record["files"].items()
                },
            )

    def test_changed_files_record_what_they_replaced(self):
        changed = {
            name: meta
            for name, meta in local_engine.manifest()["files"].items()
            if set(meta) != {"blob", "mode"}
        }
        for name, meta in changed.items():
            self.assertIn("upstream", meta, name)
            self.assertLessEqual(
                set(meta), {"blob", "mode", "upstream", "revision"}, name
            )
            self.assertNotEqual(meta["blob"], meta["upstream"], name)
        self.assertTrue(changed)
        notes = (local_engine.HOME / "README.md").read_text()
        for name in changed:
            self.assertIn(f"`{name}`", notes)

    @unittest.skipUnless(os.environ.get("CIAT_TEST_REPO"), "Requires upstream history")
    def test_changed_files_match_the_upstream_revision_they_name(self):
        for name, meta in local_engine.manifest()["files"].items():
            if "revision" in meta:
                published = git(
                    "rev-parse",
                    f"{meta['revision']}:{name}",
                    cwd=Path(os.environ["CIAT_TEST_REPO"]),
                )
                self.assertEqual(published.decode().strip(), meta["blob"], name)


class WorkingCopy(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = small_home(
            self.tmp.name, {"src/a.py": b"A = 1\n", "scripts/run.py": b"print(1)\n"}
        )
        (self.home / "README.md").write_text("note")

    def test_copy_leaves_out_scripts_unless_asked(self):
        plain = local_engine.materialize(Path(self.tmp.name) / "plain", self.home)
        full = local_engine.materialize(
            Path(self.tmp.name) / "full", self.home, scripts=True
        )
        names = lambda root: sorted(  # noqa: E731
            p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
        )
        self.assertEqual(names(plain), ["src/a.py"])
        self.assertEqual(names(full), ["scripts/run.py", "src/a.py"])

    def test_changed_added_or_missing_file_is_refused(self):
        dest = Path(self.tmp.name) / "copy"
        (self.home / "src/a.py").write_bytes(b"A = 2\n")
        with self.assertRaisesRegex(ValueError, "Engine file changed: src/a.py"):
            local_engine.materialize(dest, self.home)
        with self.assertRaisesRegex(ValueError, "Engine file changed"):
            local_engine.original("src/a.py", self.home)
        (self.home / "src/a.py").write_bytes(b"A = 1\n")
        (self.home / "src/extra.py").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "differ from the manifest"):
            local_engine.verify(self.home)
        (self.home / "src/extra.py").unlink()
        (self.home / "scripts/run.py").unlink()
        with self.assertRaisesRegex(ValueError, "differ from the manifest"):
            local_engine.verify(self.home)

    def test_original_refuses_a_file_changed_since_import(self):
        self.assertEqual(local_engine.original("src/a.py", self.home), b"A = 1\n")
        record = local_engine.manifest(self.home)
        record["files"]["src/a.py"]["upstream"] = "0" * 40
        (self.home / local_engine.MANIFEST).write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError, "no longer as imported"):
            local_engine.original("src/a.py", self.home)

    def test_existing_destination_is_refused(self):
        with self.assertRaisesRegex(ValueError, "new directory"):
            local_engine.materialize(self.home, self.home)

    def test_omitted_archive_is_not_materialized(self):
        record = local_engine.manifest(self.home)
        name = "pipeline/t4_audit/example/notes.md"
        record["omitted"] = {name: {"blob": "a" * 40, "mode": "100644"}}
        (self.home / local_engine.MANIFEST).write_text(json.dumps(record))
        dest = local_engine.materialize(Path(self.tmp.name) / "subset", self.home)
        self.assertFalse((dest / name).exists())
        self.assertTrue((dest / "src/a.py").exists())
        # Reintroducing an omitted file must not silently expand the working tree.
        (self.home / name).parent.mkdir(parents=True)
        (self.home / name).write_text("old notes")
        with self.assertRaisesRegex(ValueError, "differ from the manifest"):
            local_engine.verify(self.home)

    def test_omission_cannot_hide_an_active_or_arbitrary_file(self):
        record = local_engine.manifest(self.home)
        record["omitted"] = {"src/a.py": record["files"]["src/a.py"]}
        (self.home / local_engine.MANIFEST).write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError, "both active and omitted"):
            local_engine.verify(self.home)
        record["omitted"] = {"src/other.py": {"blob": "a" * 40, "mode": "100644"}}
        (self.home / local_engine.MANIFEST).write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError, "Invalid omitted archive record"):
            local_engine.verify(self.home)


class SeparateChanges(unittest.TestCase):
    def test_engine_and_register_changes_cannot_share_a_pull_request(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            git("init", "-q", cwd=root)
            git("config", "user.name", "Fixture", cwd=root)
            git("config", "user.email", "fixture@example.invalid", cwd=root)
            for name in ("engine/a.py", "registers/a.csv"):
                (root / name).parent.mkdir()
                (root / name).write_text("1\n")
            git("add", ".", cwd=root)
            git("commit", "-qm", "Base", cwd=root)
            base = git("rev-parse", "HEAD", cwd=root).decode().strip()
            (root / "engine/a.py").write_text("2\n")
            check_registers.separate_engine_change(root, base)
            (root / "registers/a.csv").write_text("2\n")
            with self.assertRaisesRegex(ValueError, "separate pull requests"):
                check_registers.separate_engine_change(root, base)
            (root / "engine/a.py").write_text("1\n")
            check_registers.separate_engine_change(root, base)


if __name__ == "__main__":
    unittest.main()
