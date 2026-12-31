"""Offline fixtures for the runtime report and safe recovery behavior."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import restore
import runtime
from tasks import suite


class Tests(unittest.TestCase):
    def test_paired_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            info = {"build": "fixture", "path": "do-not-publish"}
            rows = [
                dict(**case, answer="wrong", finish="stop", tokens=1, seconds=1, passed=False)
                for case in suite(runtime.SEED)
            ]
            baseline, _ = runtime.report("test", "baseline", info, rows)
            (folder / "result.json").write_text(json.dumps(baseline), encoding="utf8")
            (folder / "answers.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in rows), encoding="utf8"
            )
            rows[0].update(answer=rows[0]["expected"], passed=True)
            result, md = runtime.report("test2", "candidate", info, rows, folder)
            self.assertEqual(result["paired"], dict(wins=1, losses=0, ties=19))
            self.assertNotIn(info["path"], md + json.dumps(result))
            self.assertNotIn(rows[0]["question"], md)

    def test_source_guard(self):
        for kind, workspace in [("candidate", False), ("baseline", True)]:
            with (
                patch("runtime.shared_model", return_value=False),
                patch("runtime.identity", return_value=dict(workspace=workspace)),
            ):
                with self.assertRaises(ValueError):
                    runtime.measure(kind, False, False)

    def test_linked_model(self):
        with (
            patch("runtime.shared_model", return_value=True),
            patch("runtime.identity", return_value={"workspace": False}),
        ):
            for role in ("candidate", "baseline"):
                with self.assertRaises(ValueError):
                    runtime.measure(role, False, False)

    def test_linked_restore(self):
        import hashlib

        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            checkout = base / "project"
            target = base / "active"
            target.mkdir()
            files = [base / "first.gguf", base / "second.gguf"]
            for i, file in enumerate(files):
                file.write_bytes(b"GGUF" + bytes([i]))
            manifest = [
                dict(sha256=hashlib.sha256(file.read_bytes()).hexdigest()) for file in files
            ]
            config = {"folder": str(target)}
            with (
                patch.object(restore, "TARGET", target),
                patch.object(restore, "ROOT", checkout),
                patch("builtins.print"),
            ):
                with self.assertRaises(ValueError):
                    restore.restore_linked(files, [manifest[0], dict(sha256="invalid")], config)
                self.assertFalse(list(target.iterdir()))
                restore.restore_linked(files, manifest, config)
                for source in files:
                    self.assertEqual(source.read_bytes(), (target / source.name).read_bytes())
                with self.assertRaises(SystemExit):
                    restore.restore_linked(files, manifest, config)

    def test_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "original.gguf"
            source.write_bytes(b"GGUFtest")
            local = root / "workspace"
            local.mkdir()
            with (
                patch.object(restore, "TARGET", local / "model"),
                patch.object(restore, "LOCAL", local),
                patch.object(restore, "ROOT", local),
                patch("builtins.print"),
            ):
                restore.restore([source])
                copy = local / "model" / source.name
                self.assertEqual(copy.read_bytes(), source.read_bytes())
                self.assertFalse(copy.samefile(source))
                with self.assertRaises(SystemExit):
                    restore.restore([source])
