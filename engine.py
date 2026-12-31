"""Local inference only. No model output is interpreted as code."""

import json
import os
import time
import urllib.request
from pathlib import Path

import policy
from tasks import suite

PORT = int(os.environ.get("QWENCH_PORT", "8080"))
BASE = f"http://127.0.0.1:{PORT}/v1"
PROFILE = os.environ.get("QWENCH_PROFILE", "gguf")
MODELS = {"strata": "qwen4-35b-a3b-balanced", "gguf": "qwen4-35b-a3b"}
if PROFILE not in MODELS:
    raise SystemExit("Choose gguf or strata for QWENCH_PROFILE.")
MODEL = MODELS[PROFILE]
ORIGINAL = "You are a helpful assistant. Follow the user's instructions."
DEV = 21739
LIMIT = 256
ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / "private" / PROFILE


def check_server():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(BASE + "/models", timeout=10) as response:
        ids = [entry["id"] for entry in json.load(response)["data"]]
    if MODEL not in ids:
        raise ValueError(f"Expected {MODEL} at {BASE}. Server lists {ids}. Switch models first.")


def ask(system, question, *, proposal=False):
    body = {
        "model": MODEL,
        "stream": False,
        "temperature": 0.7 if proposal else 0,
        "max_tokens": (700 if PROFILE == "gguf" else 300) if proposal else LIMIT,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": question}],
    }
    req = urllib.request.Request(
        BASE + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    start = time.perf_counter()
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=150) as r:
        data = json.load(r)
    if data.get("model") and data["model"] != MODEL:
        raise ValueError("Server reported a different model. Trial cancelled.")
    choice = data["choices"][0]
    usage = data.get("usage") or {}
    return {
        "answer": (choice["message"].get("content") or "").strip(),
        "seconds": round(time.perf_counter() - start, 3),
        "tokens": usage.get("completion_tokens"),
        "finish": choice.get("finish_reason"),
    }


def score(case, reply):
    return reply["finish"] == "stop" and reply["answer"] == case["expected"]


def measure(path, system, seed):
    cases = suite(seed)
    choose = policy.parse(system) if PROFILE == "gguf" else lambda question: system
    rows = []
    for i, case in enumerate(cases, 1):
        result = ask(choose(case["question"]), case["question"])
        row = {**case, **result, "passed": score(case, result)}
        with path.open("a", encoding="utf8") as out:
            out.write(json.dumps(row) + "\n")
        rows.append(row)
        print(
            f"{path.stem} {i}/{len(cases)}  {case['id']}  {'pass' if row['passed'] else 'miss'}  {result['seconds']}s",
            flush=True,
        )
    return rows
