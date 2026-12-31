"""Offline tests. No network or model required."""

import json
import subprocess
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import engine
import experiment
import lab
import policy
from tasks import suite


class Tests(unittest.TestCase):
    def test_code_policy(self):
        example = 'def instructions(question):\n    if "python" in question.lower():\n        return "Trace"\n    return "Other"'
        choose = policy.parse(example)
        self.assertEqual(choose("Python"), "Trace")
        self.assertEqual(choose("math"), "Other")
        for bad in [
            "import os",
            "return open('file')",
            "return question",
            "while True: pass",
            "return 123",
        ]:
            with self.assertRaises(ValueError):
                policy.parse(example.replace('return "Trace"', bad))

    def test_last_line(self):
        row = dict(answer="A guess\n**12**", expected="12", finish="stop")
        self.assertTrue(experiment.last_line(row))
        self.assertFalse(engine.score(row, row))
        row["finish"] = "length"
        self.assertFalse(experiment.last_line(row))

    def test_keys(self):
        rows = suite(21739)
        self.assertEqual(rows, suite(21739))
        self.assertEqual(len({x["id"] for x in rows}), 20)
        self.assertEqual(
            [x["expected"] for x in rows],
            [
                "1718",
                "9",
                "57",
                "428.72",
                "03:50",
                "ACBADBAABCBCD",
                "CBBB",
                "5",
                "RLPMNQ",
                "bar,barley,barn,bean,bear,beat,bend",
                "12",
                "12",
                "41",
                "25",
                "3",
                "45",
                "404",
                "GDFAEB",
                "Bea",
                "2,1",
            ],
        )
        self.assertNotEqual(rows, suite(123))

    def test_strict(self):
        case = {"expected": "12"}
        for text, finish, ok in [
            ("12", "stop", True),
            ("12", "length", False),
            ("**12**", "stop", False),
            ("12.", "stop", False),
        ]:
            self.assertEqual(engine.score(case, {"answer": text, "finish": finish}), ok)

    def test_gates(self):
        current = {"last_line": 4, "correct": 3, "groups": {"a": 1, "b": 2}}
        candidate = {"last_line": 5, "correct": 5, "groups": {"a": 2, "b": 3}}
        for dev, check, label in [
            (current, candidate, "Keep current"),
            (candidate, {"correct": 4}, "Keep current"),
            (candidate, {"correct": 5, "groups": {"a": 0, "b": 5}}, "Keep current"),
            (candidate, candidate, "Adopt candidate"),
        ]:
            self.assertEqual(experiment.decide(current, dev, current, check)[0], label)

    def test_final_line_regression(self):
        old = dict(correct=3, groups={"math": 3}, last_line=7)
        new = dict(correct=5, groups={"math": 5}, last_line=6)
        with patch("experiment.PROFILE", "gguf"):
            self.assertEqual(experiment.decide(old, new, old, new)[0], "Keep current")

    def test_model_mismatch(self):
        with patch("engine.urllib.request.build_opener") as op:
            op.return_value.open.return_value.__enter__.return_value.read.return_value = (
                b'{"data":[{"id":"wrong"}]}'
            )
            with self.assertRaises(ValueError):
                engine.check_server()

    def test_trial_and_git(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp)
            private = root / "private" / "test"
            folder = private / "trial"
            folder.mkdir(parents=True)
            for key, value in {
                "ROOT": root,
                "PRIVATE": private,
                "REPORTS": root / "reports" / "test",
                "STATE": private / "state.json",
            }.items():
                stack.enter_context(patch.object(lab, key, value))
            subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
            lab.git("config", "user.name", "offline-test")
            lab.git("config", "user.email", "test@example.invalid")
            lab.git("config", "commit.gpgsign", "false")
            state = experiment.initial()
            secret = "Private experiment output"
            if engine.PROFILE == "gguf":
                secret = policy.starting_policy(secret)

            def fake_answer(system, question, proposal=False):
                return {
                    "answer": secret if proposal else "wrong",
                    "finish": "stop",
                    "seconds": 0.5,
                    "tokens": 1,
                }

            stack.enter_context(patch("engine.ask", side_effect=fake_answer))
            mock = stack.enter_context(patch("experiment.ask", side_effect=fake_answer))
            stack.enter_context(patch("builtins.print"))
            result = experiment.trial(folder, state)
            lab.finish(folder, state, True, False)
            self.assertEqual(state["current"], experiment.initial()["current"])
            self.assertEqual(len(lab.git("ls-files").splitlines()), 2)
            self.assertNotIn(secret, json.dumps(result))
            self.assertNotIn(secret, lab.render(result))
            self.assertEqual(mock.call_count, 1)
            self.assertEqual(len(list(folder.glob("*.jsonl"))), 4)
            self.assertEqual(result["decision"], "Keep current")
            with self.assertRaises(ValueError):
                lab.finish(folder, state, False, False)
