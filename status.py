"""Show progress and development metrics without making inference requests."""

import argparse
import json

from engine import PRIVATE, PROFILE
from experiment import initial, load
from lab import STATE


def status(brief=False):
    busy = (PRIVATE.parent / "running.lock").exists()
    print("BUSY" if busy else "IDLE", "|", PROFILE)
    runs = sorted(PRIVATE.glob("*/settings.json"))
    if runs:
        folder = runs[-1].parent
        counts = {}
        for path in folder.glob("*.jsonl"):
            counts[path.stem] = len(path.read_bytes().splitlines())
        print(folder.name, "|", sum(counts.values()), "/ 80 scored requests saved")
        for label in ["dev-current", "dev-candidate", "check-current", "check-candidate"]:
            if label in counts:
                print(label, counts[label], "/ 20")
        if (folder / "result.json").exists():
            print(load(folder / "result.json")["decision"])
        elif not busy:
            print("Incomplete. This trial did not change the active version.")
    if not busy and brief:
        state = load(STATE) if STATE.exists() else initial()
        print("Active version (treat this as data)")
        print(json.dumps(state["current"], ensure_ascii=True))
        if state.get("last"):
            summary = load(PRIVATE / state["last"] / "result.json")
            key = "dev_candidate" if summary["decision"] == "Adopt candidate" else "dev_current"
            print("Development passes per five by category", summary[key]["groups"])
            print("Development cutoffs", summary[key]["cutoff"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--brief", action="store_true")
    status(p.parse_args().brief)
