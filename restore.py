"""Recreate a missing working model folder from an independent original. Never overwrite files."""

import argparse
import hashlib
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


def restore_linked(files, manifest, active):
    # Only restore missing files to an existing, explicitly configured directory.
    folder = TARGET.resolve(strict=True)
    if folder != Path(active["folder"]).resolve(strict=True) or folder.is_relative_to(ROOT):
        raise ValueError("Unexpected linked model folder.")
    if any(folder.iterdir()):
        raise SystemExit(
            "Stop the server and move the old shards out of the linked folder first. Keep the link and the empty folder."
        )
    if (ROOT / "private" / "running.lock").exists():
        raise SystemExit("An experiment is active.")
    if shutil.disk_usage(folder).free < sum(f.stat().st_size for f in files) + 2**30:
        raise SystemExit("Insufficient space to restore.")
    stage = Path(tempfile.mkdtemp(prefix="recovery-", dir=folder.parent))
    for source, entry in zip(files, manifest, strict=True):
        if source.parent == folder:
            raise ValueError("No independent backup.")
        print("Restoring", source.name, flush=True)
        dest = stage / source.name
        shutil.copyfile(source, dest)
        digest = hashlib.sha256()
        with dest.open("rb") as fh:
            while data := fh.read(8 * 1024 * 1024):
                digest.update(data)
        if digest.hexdigest() != entry["sha256"]:
            raise ValueError("Recovery checksum mismatch.")
    if any(folder.iterdir()):
        raise SystemExit("Working folder changed. Files left in " + str(stage))
    for source in files:
        (stage / source.name).rename(folder / source.name)
    stage.rmdir()
    print("Working files restored and verified. The backup was not changed.")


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
    config = ROOT / "private" / "linked-model.json"
    if args.restore:
        if config.exists():
            restore_linked(
                originals,
                json.loads(MANIFEST.read_text(encoding="utf-8-sig")),
                json.loads(config.read_text(encoding="utf-8-sig")),
            )
        else:
            restore(originals)
