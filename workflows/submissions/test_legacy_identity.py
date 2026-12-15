import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from legacy_identity import apply
from registers import ROOT, SRC, rows
from registration import QUEUE


class LegacyIdentityTests(unittest.TestCase):
    def test_replay_and_refuse_collision_or_changed_edition(self):
        # Replay a recorded Crossref response offline against its pre-operation inputs.
        import subprocess

        op_file = ROOT / "operations/legacy-identity-mushtaq_2023.json"
        record = json.loads(op_file.read_bytes())
        op = record["operation"]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in (SRC, QUEUE):
                target = root / "registers" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(
                    subprocess.check_output(
                        ["git", "show", record["base"] + ":registers/" + name], cwd=ROOT
                    )
                )
            path = root / "registers" / QUEUE
            before = rows(path.read_bytes())
            for change in (
                {"sha1": "0" * 40},
                {"title": "Unrelated title"},
                {"document": dict(op["document"], verified=False)},
            ):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    apply(root, op | change)
                self.assertEqual(rows(path.read_bytes()), before)
            apply(root, op)
            after = rows(path.read_bytes())
            self.assertEqual(before, after[:-1])
            self.assertEqual(after[-1]["source_id"], op["source_id"])
            self.assertEqual(after[-1]["doi_verified"], "true")
            with self.assertRaises(ValueError):
                apply(root, op)
