"""Keep the grader's private files out of the Cline workspace."""

import hashlib
import os
from pathlib import Path

import benchmarks as bench
from engine import ROOT

GRADER = (
    Path(os.environ.get("LOCALAPPDATA") or (Path.home() / ".local" / "share")) / "Qwench" / "grader"
)
WORKSPACE = GRADER / hashlib.sha256(os.fsencode(ROOT)).hexdigest()[:16]
RUNS = WORKSPACE / "frontier"
LEGACY = ROOT / "private" / "frontier"


def configure_cache():
    bench.DATA = GRADER / "benchmarks"


def configure_runner(runner):
    """Resume existing jobs in place, keep new raw runs out of the workspace."""
    configure_cache()
    runner.PRIVATE = RUNS
