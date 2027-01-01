"""Local model identity and endpoint."""

import json
import os
import urllib.request
from pathlib import Path

PORT = int(os.environ.get("QWENCH_PORT", "8080"))
BASE = f"http://127.0.0.1:{PORT}/v1"
PROFILE = os.environ.get("QWENCH_PROFILE", "gguf")
MODELS = {"strata": "qwen4-35b-a3b-balanced", "gguf": "qwen4-35b-a3b"}
if PROFILE not in MODELS:
    raise SystemExit("Choose gguf or strata for QWENCH_PROFILE.")
MODEL = MODELS[PROFILE]
ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / "private" / PROFILE


def check_server():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(BASE + "/models", timeout=10) as response:
        ids = [entry["id"] for entry in json.load(response)["data"]]
    if MODEL not in ids:
        raise ValueError(f"Expected {MODEL} at {BASE}. Server lists {ids}. Switch models first.")
