"""Local feedback from existing checkpoints. No inference, answer keys or web calls."""

import argparse
import json
import os
import re
import statistics
import time
from collections import Counter

import benchmarks as bench
from engine import ROOT
from storage import LEGACY, RUNS, WORKSPACE

STATE = ROOT / "private"
VIEW = ROOT / "local" / "feedback.md"
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}")
REVIEW = {18: "disputed grading key", 90: "duplicate distractor", 127: "duplicate distractor"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def classify(suite, row):
    if row["finish"] == "length":
        return "cutoff"
    if row["finish"] != "stop" or type(row["passed"]) is not bool:
        raise ValueError("Unrecognized outcome")
    if row["passed"]:
        return "correct"
    return "format" if bench.extract(suite, row["text"]) is None else "mismatch"


def collect(path):
    meta = read(path)
    config = meta["config"]
    names = tuple(config["suites"])
    if names not in (bench.MAIN, (bench.DEV,)) or not LABEL.fullmatch(meta["label"]):
        raise ValueError("Unexpected run")
    if (path.parent / "changed.json").exists():
        raise ValueError("Changed server")
    metrics = {name: [] for name in names}
    order = [(s, i) for s in names for i in range(bench.SIZES[s])]
    for f in sorted(path.parent.glob("[0-9]*.json")):
        suite, index = order[int(f.stem)]
        row = read(f)
        if row["suite"] != suite or row["index"] != index or f.name != f"{int(f.stem):04d}.json":
            raise ValueError("Checkpoint mismatch")
        tokens = row.get("tokens")
        metrics[suite].append(
            (index + 1, classify(suite, row), int(tokens or 0), float(row["seconds"]))
        )
    return meta["label"], config["max_tokens"], metrics


def summary(metrics):
    lines = []
    for name, records in metrics.items():
        saved = len(records)
        n = bench.SIZES[name]
        # Consecutive single-item score changes reveal correctness by subtraction.
        if name in bench.MAIN and saved < n:
            records = records[: saved // 10 * 10]
        count = len(records)
        c = Counter(r[1] for r in records)
        if not count:
            lines.append(f"- {name} {saved}/{n} saved. Waiting for the first batch.")
            continue
        seconds = statistics.median(r[3] for r in records)
        tokens = sum(r[2] for r in records)
        lost = sum(r[2] for r in records if r[1] == "cutoff")
        acc = 100 * c["correct"] / count
        lines.append(
            f"- {name} {saved}/{n} saved. Of {count} reported, {c['correct']} correct ({acc:.1f}%), "
            f"{c['cutoff']} cutoffs, {c['format']} possible formatting misses, "
            f"{c['mismatch']} other mismatches. Median {seconds:.0f}s. "
            f"Cutoffs used {100 * lost / max(tokens, 1):.0f}% of reported output tokens."
        )
    return lines


def development(rows):
    lines = [
        "",
        "Development only. Item numbers start at 1.",
        "",
        "| Item | Result | Tokens | Seconds |",
        "|---:|---|---:|---:|",
    ]
    lines.extend(
        f"| {i} | {kind} | {tokens} | {seconds:.1f} |" for i, kind, tokens, seconds in rows
    )
    return lines


def comparison(current, previous, reference="baseline"):
    # Compare only complete matching suites. Never expose ranked item IDs.
    lines = []
    for name, rows in current.items():
        prior = previous.get(name, [])
        if len(rows) != bench.SIZES[name] or len(rows) != len(prior):
            continue
        pairs = [(a[1] == "correct", b[1] == "correct") for a, b in zip(prior, rows)]
        gains = pairs.count((False, True))
        losses = pairs.count((True, False))
        lines.append(
            f"- {name} vs {reference} / {gains} gained, {losses} lost, net {gains - losses:+d}."
        )
    return lines


def probe():
    path = STATE / "probe_budget7000.jsonl"
    if not path.exists():
        return []
    records = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r["budget"] != 7000 or r["index"] in records or type(r["passed"]) is not bool:
            raise ValueError("Mixed or duplicate retries")
        records[r["index"]] = r
    n = len(records)
    recovered = sum(r["passed"] for r in records.values())
    finished = sum(r["finish"] == "stop" for r in records.values())
    return [
        f"- Local 7,000-token retry on prior cutoffs / {n} saved, {finished} finished, "
        f"{recovered} correct. This selection cannot estimate full accuracy."
    ]


def report(label=None, detail=True):
    lines = [
        "# Qwench feedback",
        "",
        "Ranked scores update in batches of ten and at completion. Partial results are provisional. "
        "A cutoff is a miss even if the model almost finished.",
        "",
    ]
    records = []
    for p in [*LEGACY.glob("*/*/run.json"), *RUNS.glob("*/*/run.json")]:
        try:
            name, budget, metrics = collect(p)
            records.append((p.stat().st_mtime, p.parent.parent.name, name, budget, metrics))
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            lines.append("Skipped an invalid or interrupted run. Check local state.")
    for p in (WORKSPACE / "practice").glob("run-*.json"):
        try:
            state = read(p)
            if not LABEL.fullmatch(state["label"]) or state.get("invalid"):
                raise ValueError("Invalid practice run")
            rows = []
            for i, r in enumerate(state["rows"], 1):
                if r["outcome"] not in ("correct", "cutoff", "format", "mismatch"):
                    raise ValueError("Expected a practice outcome")
                rows.append((i, r["outcome"], int(r["tokens"]), float(r["seconds"])))
            pid = "practice-" + state["code"][:12] + "-" + state["dataset"][:12]
            settings = "default" if state["budget"] is None else str(int(state["budget"]))
            records.append(
                (
                    p.stat().st_mtime,
                    pid,
                    state["label"],
                    "8192 tokens, reasoning " + settings,
                    {bench.DEV: rows},
                )
            )
        except (OSError, ValueError, KeyError, TypeError):
            lines.append("Skipped an invalid practice run.")
    baselines = {
        pid: m
        for _, pid, n, _, m in records
        if n == ("reference" if pid.startswith("practice-") else "baseline")
    }
    selected = [r for r in sorted(records, reverse=True) if not label or r[2] == label]
    if label and not selected:
        raise ValueError("No valid run with this label")
    for _, pid, name, budget, metrics in selected if detail else selected[:3]:
        practice = pid.startswith("practice-")
        setting = budget if practice else f"{int(budget)} tokens"
        lines.extend([f"## {name} / {setting} / {pid[:8]}", *summary(metrics)])
        reference = "reference" if practice else "baseline"
        if name != reference and pid in baselines:
            lines.extend(comparison(metrics, baselines[pid], reference))
        if detail and bench.DEV in metrics:
            lines.extend(development(metrics[bench.DEV]))
        lines.append("")
    try:
        lines.extend(probe())
    except (OSError, ValueError, KeyError, TypeError):
        lines.append("Retry results are incomplete or mixed. Recheck shortly.")
    totals = Counter()
    for record in selected[:1]:
        for suite, rows in record[-1].items():
            if suite in bench.MAIN and len(rows) < bench.SIZES[suite]:
                rows = rows[: len(rows) // 10 * 10]
            totals.update(row[1] for row in rows)
    lines += ["", "## Next experiment"]
    if totals["cutoff"]:
        lines.append(
            "Compare reasoning budgets on AIME 2024. Count both recovered answers and regressions. "
            "Finishing more often helps only if accuracy improves."
        )
    if totals["format"]:
        lines.append(
            "Check final-answer formatting on development items before attributing misses to knowledge."
        )
    if totals["mismatch"]:
        lines.append(
            "Study completed errors on development items. Test one general method on the full development set."
        )
    lines.append(
        "Use python feedback.py for details. After the baseline and retries finish, "
        "python exam.py practice reference measures AIME 2024 on this server. "
        "Reserve the final exam for the selected version."
    )
    if detail:
        lines.extend(
            [
                "",
                "## Review separately",
                "GPQA Diamond, pinned dataset order. Official grades stay unchanged.",
            ]
        )
        lines.extend(f"- Item {i} / {note}" for i, note in REVIEW.items())
    return "\n".join(lines).rstrip() + "\n"


def refresh():
    text = report()
    VIEW.parent.mkdir(parents=True, exist_ok=True)
    tmp = VIEW.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf8")
    tmp.replace(VIEW)
    return text


def watch():
    # Temporary companion to the current run. No service or startup registration.
    while True:
        busy = (STATE / "running.lock").exists()
        try:
            if not VIEW.exists() or VIEW.read_text(encoding="utf8") != report():
                refresh()
        except OSError:
            if not busy:
                raise
        if not busy:
            break
        time.sleep(45)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("label", nargs="?")
    parser.add_argument("--watch", action="store_true")
    options = parser.parse_args()
    if options.watch:
        watch()
    else:
        print(report(options.label) if options.label else refresh())
