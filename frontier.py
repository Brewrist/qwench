"""CLI for the existing evaluator, with live feedback on every status query."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

import evaluation
from feedback import report
from storage import LEGACY, configure_runner


def __getattr__(name):
    # Preserve the previous imports used by local analysis scripts.
    return getattr(evaluation, name)


def status(tokens=evaluation.DEFAULT_TOKENS):
    evaluation.status(tokens)
    print(report(detail=False))


def main():
    if sys.argv[1:2] == ["status"]:
        parser = argparse.ArgumentParser()
        parser.add_argument("--tokens", type=int, default=evaluation.DEFAULT_TOKENS)
        status(parser.parse_args(sys.argv[2:]).tokens)
        return
    env = evaluation.ROOT / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.is_file() and Path(sys.prefix).resolve() != env.resolve():
        raise SystemExit(
            subprocess.call([str(python), str(Path(__file__).resolve()), *sys.argv[1:]])
        )
    configure_runner(evaluation)
    # Existing in-flight jobs keep their original checkpoint location.
    if len(sys.argv) > 2 and sys.argv[1] in ("run", "dev"):
        label = sys.argv[2]
        if label == "interactive":
            label = (
                input("Version label (blank for baseline, repeat label to resume): ").strip()
                or "baseline"
            )
            sys.argv[2] = label
        if any(p.parent.name == label for p in LEGACY.glob("*/*/run.json")):
            evaluation.PRIVATE = LEGACY
    evaluation.main()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit("Stopped. Repeat the command to resume.")
