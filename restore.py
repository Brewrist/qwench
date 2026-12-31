"""Recreate a missing working model folder from an independent original. Never overwrite files."""

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / "local"
TARGET = LOCAL / "model"
MANIFEST = ROOT / "private" / "originals.json"


def check(manifest):
    files = []
    for entry in manifest:
        src = Path(entry["path"]).resolve(strict=True)
        if src.is_relative_to(ROOT) or src.suffix.lower() != ".gguf":
            raise ValueError("Expected an original GGUF outside this checkout.")
        if src.stat().st_size != entry["size"] or src.stat().st_mtime_ns != entry["mtime"]:
            raise ValueError("Original file has changed. Check it before proceeding.")
        with src.open("rb") as source:
            if source.read(4) != b"GGUF":
                raise ValueError("Invalid GGUF header.")
        files.append(src)
    if not files or len({f.name.lower() for f in files}) != len(files):
        raise ValueError("Missing or duplicate shard names.")
    return files


def restore(files):
    if os.path.lexists(TARGET):
        raise SystemExit(
            "Refusing to overwrite local/model. Stop the candidate server and rename that folder first."
        )
    if (ROOT / "private" / "running.lock").exists():
        raise SystemExit("An experiment is active.")
    size = sum(f.stat().st_size for f in files)
    if shutil.disk_usage(LOCAL).free < size + 2**30:
        raise SystemExit("Insufficient space. Need the model size plus 1 GiB free.")
    stage = Path(tempfile.mkdtemp(prefix="restoring-", dir=LOCAL))
    for src in files:
        print("Copying", src.name, flush=True)
        dest = stage / src.name
        shutil.copyfile(src, dest)
        if dest.stat().st_size != src.stat().st_size:
            raise ValueError("Size mismatch.")
    if os.path.lexists(TARGET):
        raise SystemExit("Target now exists. Staged files left in " + str(stage))
    stage.rename(TARGET)
    print("Working copy restored. The originals were left untouched.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--restore", action="store_true")
    args = p.parse_args()
    if not MANIFEST.exists():
        raise SystemExit("No local originals manifest. See RESEARCH.md.")
    originals = check(json.loads(MANIFEST.read_text(encoding="utf-8-sig")))
    print(
        len(originals),
        "originals identified by header, timestamp and size.",
        sum(f.stat().st_size for f in originals),
        "bytes",
    )
    if args.restore:
        restore(originals)
