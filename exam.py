"""Lightweight AIME practice and a single aggregate final check on the same server."""

import argparse
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

import benchmarks as bench
from engine import BASE, MODEL, ROOT
from evaluation import fingerprint, server
from experiment import load, save
from lab import exclusive
from storage import WORKSPACE, configure_cache

FINAL = "AIME 2026"
DIGEST = "c6a4d63c7ec93567b8f879b325bb4870ab9cd749baab2cd16a15f0664be16c86"
SOURCE = bench.ENDPOINT.format("MathArena/aime_2026")
PRACTICE = WORKSPACE / "practice"
FINAL_STATE = WORKSPACE / "final-2026.json"
FINAL_REPORT = ROOT / "local" / "final-2026.md"
SUFFIX = "\n\nSolve the problem. End with the final integer in \\boxed{...}."
TOKENS = 8192


def final_cases():
    # Keys are retained only in this grader's memory.
    with urllib.request.urlopen(SOURCE, timeout=60) as response:
        source = json.load(response)
    rows = sorted(
        (r["row"]["problem_idx"], r["row"]["problem"], r["row"]["answer"]) for r in source["rows"]
    )
    encoded = json.dumps(rows, separators=(",", ":")).encode()
    if (
        source["num_rows_total"] != 30
        or [r[0] for r in rows] != list(range(1, 31))
        or hashlib.sha256(encoded).hexdigest() != DIGEST
    ):
        raise ValueError("Final exam content changed. Check the dataset before continuing.")
    return [(q + SUFFIX, str(key)) for _, q, key in rows]


def verify():
    configure_cache()
    sets = [bench.cases(bench.DEV), bench.cases(bench.AIME), final_cases()]
    prompts = {" ".join(q.split()) for items in sets for q, _ in items}
    if len(prompts) != 90:
        raise ValueError("Duplicate questions across exams")
    print("Verified three distinct sets of 30 math prompts. No generation or grading requested.")


def generate(prompt, budget):
    payload = dict(
        model=MODEL,
        messages=[dict(role="user", content=prompt)],
        max_tokens=TOKENS,
        temperature=0,
        seed=0,
        chat_template_kwargs={"enable_thinking": True},
    )
    if budget is not None:
        payload["reasoning_budget_tokens"] = budget
    req = urllib.request.Request(
        BASE + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    start = time.monotonic()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=7200) as res:
        data = json.load(res)
    choice = data["choices"][0]
    finish = choice["finish_reason"]
    if finish not in ("stop", "length") or choice["message"].get("tool_calls"):
        raise ValueError("Generation failed. Repeat the command to resume.")
    text = choice["message"].get("content") or ""
    return dict(
        prediction=bench.extract(bench.DEV, text),
        finish=finish,
        seconds=round(time.monotonic() - start, 2),
        tokens=int(data["usage"]["completion_tokens"]),
    )


def outcome(record, key):
    if record["finish"] == "length":
        return "cutoff"
    if record["prediction"] is None:
        return "format"
    return "correct" if record["prediction"] == key else "mismatch"


def result_path(final, label):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", label):
        raise ValueError("Use a short version label.")
    return FINAL_STATE if final else PRACTICE / ("run-" + label + ".json")


def final_report(state):
    summary = state["result"]
    if len(state["rows"]) != 30:
        raise ValueError("Incomplete final exam")
    return (
        f"# {FINAL} / {state['label']}\n\n"
        f"**{int(summary['correct'])}/30** ({100 * int(summary['correct']) / 30:.2f}%) "
        f"with {int(summary['cutoffs'])} cutoffs.\n\n"
        f"One pass, {TOKENS} output tokens, requested reasoning budget "
        f"{state['budget'] if state['budget'] is not None else 'server default'}, "
        f"no tools. Local exact-integer scoring. Separate from the ranked suites.\n"
    )


def show_final(state):
    FINAL_REPORT.parent.mkdir(exist_ok=True)
    text = final_report(state)
    FINAL_REPORT.write_text(text, encoding="utf8")
    print(text)


def run(final, label, budget):
    path = result_path(final, label)
    if budget is not None and not 0 <= budget < TOKENS:
        raise ValueError("The reasoning budget must leave room for an answer.")
    path.parent.mkdir(parents=True, exist_ok=True)
    previous = load(path) if path.exists() else None
    if previous and (previous["label"] != label or previous["budget"] != budget):
        raise ValueError("This exam already belongs to a different version or budget.")
    if final and previous and "result" in previous:
        show_final(previous)
        return

    configure_cache()
    model = server()
    settings = dict(
        label=label,
        budget=budget,
        model=fingerprint(model),
        dataset=DIGEST if final else bench.SHA[bench.DEV],
        code=hashlib.sha256(
            Path(__file__).read_bytes() + Path(bench.__file__).read_bytes()
        ).hexdigest(),
    )
    state = previous or dict(**settings, rows=[])
    if any(state.get(k) != v for k, v in settings.items()) or state.get("invalid"):
        raise ValueError("Model or grader changed. Cannot mix versions in one exam.")
    cases = final_cases() if final else bench.cases(bench.DEV)
    save(path, state)
    for i, (prompt, key) in enumerate(cases):
        if i < len(state["rows"]):
            continue
        if server() != model:
            raise ValueError("Model changed. Resume with the same version.")
        row = generate(prompt, budget)
        if server() != model:
            state["invalid"] = True
            save(path, state)
            raise ValueError("Model changed during the response. Result excluded.")
        if not final:
            row["outcome"] = outcome(row, key)
            del row["prediction"]
        state["rows"].append(row)
        save(path, state)
        if final:
            print(f"Final exam {i + 1}/30 saved", flush=True)
        else:
            print(f"Practice {i + 1}/30 {row['outcome']} / {row['tokens']} tokens", flush=True)
    if final:
        # No correctness signal or partial score before the complete submission.
        results = [outcome(r, key) for r, (_, key) in zip(state["rows"], cases, strict=True)]
        state["result"] = dict(correct=results.count("correct"), cutoffs=results.count("cutoff"))
        for r in state["rows"]:
            del r["prediction"]
        save(path, state)
        show_final(state)
    else:
        from feedback import refresh

        refresh()
        print("Practice feedback saved to local/feedback.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["practice", "final", "verify"])
    parser.add_argument("label", nargs="?")
    parser.add_argument("--reasoning-budget", type=int)
    args = parser.parse_args()
    if args.mode == "verify":
        verify()
    elif not args.label:
        parser.error("Specify the version label")
    else:
        try:
            with exclusive():
                run(args.mode == "final", args.label, args.reasoning_budget)
        except (OSError, ValueError) as exc:
            raise SystemExit(str(exc)) from None
        except KeyboardInterrupt:
            raise SystemExit("Stopped. Repeat the same command to resume.") from None
