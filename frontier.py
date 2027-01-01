"""Rank local model versions on complete public benchmark sets."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

import benchmarks as bench
from engine import BASE, MODEL, ROOT
from experiment import load, save
from lab import check_repo, exclusive, git
from runtime import identity

PRIVATE = ROOT / "private" / "frontier"
PUBLIC = ROOT / "reports" / "frontier"
DEFAULT_TOKENS = 8192
REFERENCES = {
    bench.AIME: [
        (40.2, "GPT-4.1 mini"),
        (46.4, "GPT-4.1"),
        (85.2, "GPT-5 nano (high)"),
        (94.6, "GPT-5 (high)"),
        (100, "GPT-5.2 Thinking"),
    ],
    bench.GPQA: [
        (50.3, "GPT-4.1 nano"),
        (66.3, "GPT-4.1"),
        (70, "Claude Sonnet 4 without extended thinking"),
        (74.9, "Claude Opus 4 without extended thinking"),
        (85.7, "GPT-5 (high)"),
        (92.4, "GPT-5.2 Thinking"),
    ],
}


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]


def framework_version(package="inspect-ai"):
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        import subprocess

        executable = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not executable.is_file():
            raise SystemExit("Install the requirements in .venv first.")
        return subprocess.check_output(
            [
                str(executable),
                "-c",
                f"from importlib.metadata import version;print(version({package!r}))",
            ],
            text=True,
        ).strip()


def protocol(names, tokens):
    return dict(
        suites=list(names),
        framework="Inspect AI",
        version=framework_version(),
        lm_eval=framework_version("lm_eval"),
        datasets={s: bench.SHA[s] for s in names},
        temperature=0,
        max_tokens=tokens,
        attempts=1,
        tools=False,
        thinking=True,
        seed=0,
        evaluator=fingerprint(
            [
                Path(__file__).read_text(encoding="utf-8-sig"),
                (ROOT / "inspect_tasks.py").read_text(encoding="utf-8-sig"),
                Path(bench.__file__).read_text(encoding="utf-8-sig"),
            ]
        ),
    )


def server():
    info = identity()
    folder = Path(info["path"]).parent
    info["shards"] = [
        [p.name, p.stat().st_size, p.stat().st_mtime_ns] for p in sorted(folder.glob("*.gguf"))
    ]
    return info


def scores(rows, names):
    out = {}
    for name in names:
        cases = [r for r in rows if r["suite"] == name]
        if len(cases) != bench.SIZES[name] or [r["index"] for r in cases] != list(
            range(bench.SIZES[name])
        ):
            raise ValueError("Incomplete benchmark cannot be ranked")
        n = len(cases)
        correct = sum(r["passed"] for r in cases)
        pct = 100 * correct / n
        next_ref = next(
            (f"{label} ({mark:g}%)" for mark, label in REFERENCES.get(name, []) if mark > pct), None
        )
        out[name] = dict(
            correct=correct,
            n=n,
            accuracy=round(pct, 4),
            cutoffs=sum(r["finish"] == "length" for r in cases),
            unparsed=sum(r["answer"] is None for r in cases),
            next_reference=next_ref,
            median_seconds=round(statistics.median(r["seconds"] for r in cases), 2),
        )
    return out


def group_results(protocol_id, committed_only=False):
    if committed_only:
        paths = git("ls-tree", "-r", "--name-only", "HEAD", "--", "reports/frontier")
        files = [ROOT / p for p in paths.splitlines() if p.endswith(".json")]
    else:
        files = sorted(PUBLIC.glob("*.json"))
    return [r for r in map(load, files) if r["protocol"] == protocol_id]


def table(results):
    ordered = sorted(results, key=lambda r: (-r["mean"], r["run"]))
    names = ordered[0]["config"]["suites"]
    lines = [
        "| Rank | Version | " + " | ".join(names) + " | Mean |",
        "|---:|---|" + "---:|" * (len(names) + 1),
    ]
    for i, r in enumerate(ordered, 1):
        cells = " | ".join(f"{r['scores'][name]['accuracy']:.2f}%" for name in names)
        lines.append(f"| {i} | [{r['label']}]({r['run']}.md) | {cells} | {r['mean']:.2f}% |")
    return lines


def make_report(run, label, config, info, rows, prior):
    names = config["suites"]
    metrics = scores(rows, names)
    mean = round(statistics.mean(100 * m["correct"] / m["n"] for m in metrics.values()), 6)
    result = dict(
        run=run,
        label=label,
        model=MODEL,
        build=info["build"],
        config=config,
        protocol=fingerprint(config),
        scores=metrics,
        mean=mean,
    )
    ranked = tuple(names) == bench.MAIN
    heading = "Full evaluation" if ranked else "Development only"
    lines = [
        f"# {heading} · {label}",
        "",
        f"Inspect AI {config['version']} · lm-eval {config['lm_eval']} · Model {MODEL} · build {info['build']} · protocol {result['protocol']}",
        "",
        "| Benchmark | Passes | Accuracy | Cutoffs | Unparsed | Median seconds |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, m in metrics.items():
        lines.append(
            f"| {name} | {m['correct']}/{m['n']} | {m['accuracy']:.2f}% | {m['cutoffs']} | {m['unparsed']} | {m['median_seconds']:.2f} |"
        )
    if ranked:
        lines += ["", f"**Local mean {mean:.2f}%** · each benchmark counts equally."]
        if prior:
            best = max(prior, key=lambda r: r["mean"])
            result["previous_best"] = best["run"]
            result["delta_pp"] = round(mean - best["mean"], 6)
            lines += [
                "",
                f"Change against [{best['label']}]({best['run']}.md), the previous local best, in percentage points",
            ]
            for name, m in metrics.items():
                delta = m["accuracy"] - best["scores"][name]["accuracy"]
                lines.append(f"- {name} {delta:+.2f}")
            lines.append(f"- Mean {result['delta_pp']:+.2f}")
        else:
            lines += ["", "This is the first complete local run under these settings."]
        lines += ["", "## Next published reference points", ""]
        for name, m in metrics.items():
            lines.append(
                f"- {name} · {m['next_reference'] or 'All listed reference scores reached'}"
            )
        lines += [
            "",
            "Vendor scores use different evaluation setups. These milestones provide context only. [Reference sources](../../RESEARCH.md#reference-scores).",
        ]
    else:
        lines += ["", "This set is for iteration. It does not enter the main ranking."]
    lines += [
        "",
        f"One attempt per item, no tools, temperature 0, thinking requested, {config['max_tokens']} output tokens. Truncated responses count as misses. Unparsed is a formatting diagnostic.",
        "",
        f"[JSON]({run}.json) · [Method](../../RESEARCH.md)",
        "",
    ]
    return result, "\n".join(lines)


def save_reports(result, md, prior, commit):
    PUBLIC.mkdir(parents=True, exist_ok=True)
    run = result["run"]
    files = [PUBLIC / (run + ".json"), PUBLIC / (run + ".md")]
    save(files[0], result)
    files[1].write_text(md, encoding="utf8")
    if commit and tuple(result["config"]["suites"]) == bench.MAIN:
        path = PUBLIC / ("ladder-" + result["protocol"] + ".md")
        path.write_text(
            "\n".join(
                [
                    "# Qwench local ranking",
                    "",
                    "Full runs under one protocol. Higher is better. The mean weights math and science equally.",
                    "",
                ]
                + table(prior + [result])
                + [""]
            ),
            encoding="utf8",
        )
        files.append(path)
    return files


def evaluate(label, dev, tokens, commit, push):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", label):
        raise ValueError("Choose a short public version label.")
    if tokens < 1:
        raise ValueError("Expected positive token budget")
    names = (bench.DEV,) if dev else bench.MAIN
    config = protocol(names, tokens)
    pid = fingerprint(config)
    inputs = {name: bench.cases(name) for name in names}
    try:
        info = server()
    except OSError as exc:
        raise SystemExit(
            f"Cannot reach {BASE}. Start the local llama.cpp server and retry. {exc}"
        ) from None
    folder = PRIVATE / pid / label
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "changed.json").exists():
        raise ValueError("A server swap invalidated this label. Start a new label.")
    metadata = folder / "run.json"
    if metadata.exists():
        meta = load(metadata)
        if meta["info"] != info or meta["config"] != config or meta["label"] != label:
            raise ValueError("Model or protocol changed. Use a fresh version label.")
    else:
        meta = dict(
            run=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"),
            label=label,
            info=info,
            config=config,
        )
        save(metadata, meta)
    run = meta["run"]
    if commit:
        check_repo(push)
    # Regrade saved checkpoints when promoting a local run to a public report.
    # Only committed versions may appear in public comparisons and ladder links.
    prior = group_results(pid, committed_only=commit)
    if any(r["run"] == run for r in prior):
        print("Already completed", PUBLIC / (run + ".md"))
        return
    from inspect_tasks import run_inspect

    rows = run_inspect(inputs, folder, tokens, info, server)
    result, md = make_report(run, label, config, info, rows, prior)
    if commit:
        check_repo(push)
    paths = save_reports(result, md, prior, commit)
    print(md, flush=True)
    if commit:
        files = [p.relative_to(ROOT).as_posix() for p in paths]
        git("add", "--", *files)
        git(
            "commit",
            "--only",
            "-m",
            f"Record {label} | {'development' if dev else 'full'} | {result['mean']:.2f}%",
            "--",
            *files,
        )
        if push:
            git("push", "origin", "HEAD:refs/heads/main")


def status(tokens=DEFAULT_TOKENS):
    print("BUSY" if (PRIVATE.parent / "running.lock").exists() else "IDLE")
    for meta in PRIVATE.glob("*/*/run.json"):
        entry = load(meta)
        if not (PUBLIC / (entry["run"] + ".json")).exists():
            print(
                entry["label"],
                len(list(meta.parent.glob("[0-9]*.json"))),
                "/",
                sum(bench.SIZES[n] for n in entry["config"]["suites"]),
                "saved",
            )
    prior = group_results(fingerprint(protocol(bench.MAIN, tokens)))
    if prior:
        print("\n".join(table(prior)))
    else:
        print("No complete ranked run for this protocol.")


def main():
    env = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if env.is_file() and Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        import subprocess

        raise SystemExit(subprocess.call([str(env), str(Path(__file__).resolve()), *sys.argv[1:]]))
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["run", "dev", "status", "prepare"])
    p.add_argument("label", nargs="?")
    p.add_argument("--tokens", type=int, default=DEFAULT_TOKENS)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--commit", action="store_true")
    mode.add_argument("--push", action="store_true")
    args = p.parse_args()
    if args.action == "prepare":
        from inspect_tasks import build_task, provider

        print("Inspect AI", framework_version(), "| lm-eval", framework_version("lm_eval"))
        print("Local endpoint", provider(args.tokens).api.base_url)
        for name in (*bench.MAIN, bench.DEV):
            task = build_task(name, bench.cases(name))
            print(name, len(task.dataset), "verified")
    elif args.action == "status":
        status(args.tokens)
    else:
        if args.label == "interactive":
            args.label = (
                input("Version label (blank for baseline, repeat label to resume): ").strip()
                or "baseline"
            )
        if not args.label:
            p.error("Provide a public version label, such as baseline or v002")
        with exclusive():
            evaluate(
                args.label, args.action == "dev", args.tokens, args.commit or args.push, args.push
            )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit("Stopped. Repeat the command to resume.")
