"""Measure a running llama.cpp build and a model pair. The evaluator never starts or stops servers."""

import argparse
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from engine import BASE, LIMIT, MODEL, ORIGINAL, PROFILE, ROOT, ask, check_server, score
from experiment import load, paired, read_rows, save, summarize
from lab import check_repo, exclusive, git
from tasks import VERSION, suite

DATA = ROOT / "private" / "runtime"
REPORTS = ROOT / "reports" / "runtime"
LOCAL = ROOT / "local"
SEED = 6024835
BASELINE = DATA / "baseline.json"


def shared_model():
    folder = LOCAL / "model"
    return folder.exists() and folder.resolve() != folder.absolute()


def identity():
    if PROFILE != "gguf":
        raise ValueError("Select the gguf profile.")
    check_server()
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        BASE.removesuffix("/v1") + "/props", timeout=10
    ) as resp:
        props = json.load(resp)
    path = Path(props["model_path"]).resolve(strict=True)
    build = props.get("build_info", "unknown")
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,64}", build):
        build = "custom"
    return dict(
        build=build,
        path=str(path),
        model=MODEL,
        workspace=path.is_relative_to((LOCAL / "model").resolve()),
        size=path.stat().st_size,
        mtime=path.stat().st_mtime_ns,
    )


def inventory():
    import sys
    from collections import Counter

    sys.path.insert(0, str(LOCAL / "llama.cpp" / "gguf-py"))
    from gguf import GGUFReader

    files = sorted((LOCAL / "model").glob("*.gguf"))
    if not files:
        raise ValueError("Place working GGUF files in local/model first.")
    DATA.mkdir(parents=True, exist_ok=True)
    output = []
    for file in files:
        reader = GGUFReader(str(file), "r")
        counts = Counter(t.tensor_type.name for t in reader.tensors)
        print(file.name, file.stat().st_size, "bytes", len(reader.tensors), "tensors", dict(counts))
        fields = {}
        for k, f in reader.fields.items():
            if k.startswith("tokenizer.") or k.startswith("GGUF."):
                continue
            if len(f.data) == 1:
                val = f.contents()
                if isinstance(val, (int, str, float, bool)):
                    fields[k] = val
        print(
            "Architecture",
            fields.get("general.architecture"),
            "tensor example",
            reader.tensors[0].name,
        )
        output.append(
            dict(
                file=file.name,
                metadata=fields,
                tensors=[
                    dict(
                        name=t.name,
                        shape=[int(d) for d in t.shape],
                        type=t.tensor_type.name,
                        offset=int(t.data_offset),
                        nbytes=int(t.n_bytes),
                    )
                    for t in reader.tensors
                ],
            )
        )
        del reader
    save(DATA / "inventory.json", output)
    print("Local tensor index saved in private/runtime/inventory.json")


def policy_id():
    return hashlib.sha256(
        json.dumps([VERSION, SEED, ORIGINAL, LIMIT, suite(SEED)], sort_keys=True).encode()
    ).hexdigest()[:12]


def report(run, kind, info, rows, old=None):
    result = dict(
        run=run,
        role=kind,
        model=MODEL,
        build=info["build"],
        suite=VERSION,
        seed=SEED,
        protocol=policy_id(),
        temperature=0,
        max_tokens=LIMIT,
        metrics=summarize(rows),
    )
    lines = [
        f"# Qwench runtime / {kind} / {run}",
        "",
        f"Model `{MODEL}` | build `{info['build']}` | protocol `{policy_id()}`",
        "",
        "| Run | Exact | Last line | Cutoffs | Median seconds | Total output tokens |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    comparisons = []
    if old:
        parent = load(old / "result.json")
        before = read_rows(old / "answers.jsonl")
        if parent["protocol"] != policy_id() or len(before) != len(rows):
            raise ValueError("Incompatible baseline.")
        result["baseline"] = old.name
        result["paired"] = paired(before, rows)
        comparisons.append((f"[Baseline]({old.name}.md)", summarize(before)))
    comparisons.append((kind.capitalize(), result["metrics"]))
    for label, m in comparisons:
        lines.append(
            f"| {label} | {m['correct']}/{m['total']} | {m['last_line']} | {m['cutoff']} | {m['median']:.2f} | {m['tokens']} |"
        )
    if old:
        pairs = result["paired"]
        lines += [
            "",
            f"The candidate fixed {pairs['wins']} cases, lost {pairs['losses']} and tied on {pairs['ties']}. No model was deployed automatically.",
        ]
    lines += [
        "",
        "Both runs use the same fixed system instruction and task generator. Exact scoring ignores outer whitespace. The last-line diagnostic also accepts a final line in bold. This small suite measures short-answer behavior. Runtime and cache state can affect timing.",
        "",
        f"[Summary]({run}.json) · [Method](../../RESEARCH.md)",
        "",
    ]
    return result, "\n".join(lines)


def measure(kind, push, commit):
    info = identity()
    old = None
    if kind == "baseline":
        if info["workspace"] and not shared_model():
            raise ValueError("Baseline must use the original model outside local/model.")
        if shared_model() and not info["workspace"]:
            raise ValueError("Record the baseline on the linked working model, not the backup.")
    else:
        if not info["workspace"]:
            raise ValueError("Candidate must load the working model from local/model.")
        if not BASELINE.exists():
            raise ValueError("Record a baseline first.")
        old = DATA / load(BASELINE)["run"]
        if load(old / "result.json")["protocol"] != policy_id():
            raise ValueError("Record a fresh baseline.")
    if commit:
        check_repo(push)
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = DATA / run
    folder.mkdir(parents=True)
    save(folder / "settings.json", info)
    rows = []
    for i, case in enumerate(suite(SEED), 1):
        if identity() != info:
            raise ValueError("Server identity changed.")
        reply = ask(ORIGINAL, case["question"])
        row = {**case, **reply, "passed": score(case, reply)}
        rows.append(row)
        with (folder / "answers.jsonl").open("a", encoding="utf8") as out:
            out.write(json.dumps(row) + "\n")
        print(
            i, "/ 20", case["id"], "pass" if row["passed"] else "miss", reply["seconds"], flush=True
        )
    if identity() != info:
        raise ValueError("Server identity changed.")
    result, md = report(run, kind, info, rows, old)
    save(folder / "result.json", result)
    REPORTS.mkdir(parents=True, exist_ok=True)
    paths = [REPORTS / (run + ".json"), REPORTS / (run + ".md")]
    save(paths[0], result)
    paths[1].write_text(md, encoding="utf8")
    if kind == "baseline":
        save(BASELINE, {"run": run})
    print(md)
    if commit:
        check_repo(push)
        files = [str(p.relative_to(ROOT)) for p in paths]
        git("add", "--", *files)
        git(
            "commit",
            "--only",
            "-m",
            f"Measure runtime {kind} {run} | {result['metrics']['correct']}/20",
            "--",
            *files,
        )
        if push:
            git("push", "origin", "HEAD:refs/heads/main")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["status", "inspect", "baseline", "candidate"])
    g = p.add_mutually_exclusive_group()
    g.add_argument("--commit", action="store_true")
    g.add_argument("--push", action="store_true")
    args = p.parse_args()
    if args.action == "inspect":
        inventory()
    elif args.action == "status":
        print("Lab", "BUSY" if (DATA.parent / "running.lock").exists() else "IDLE")
        info = identity()
        print(
            info["model"],
            info["build"],
            ("linked working model" if shared_model() else "workspace copy")
            if info["workspace"]
            else "external model",
        )
        print("Baseline", load(BASELINE)["run"] if BASELINE.exists() else "not recorded")
    else:
        with exclusive():
            measure(args.action, args.push, args.commit or args.push)
