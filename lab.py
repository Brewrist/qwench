"""Qwench command line. Only aggregate results cross the Git boundary."""

import argparse
import os
import subprocess
from contextlib import contextmanager
from datetime import datetime, timezone

import policy
from engine import MODEL, PRIVATE, PROFILE, ROOT, ask, check_server
from experiment import initial, load, prompt_id, save, trial
from tasks import VERSION

REPORTS = ROOT / "reports" / PROFILE
STATE = PRIVATE / "state.json"


def git(*args):
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
    ).stdout.strip()


def check_repo(push):
    if git("rev-parse", "--show-prefix") or git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError(
            "Use a clean, dedicated Qwench checkout. Save your edits before running with Git."
        )
    if push:
        remote = git("remote", "get-url", "--push", "origin")
        if (
            not remote.startswith(("https://github.com/", "git@github.com:"))
            or git("branch", "--show-current") != "main"
        ):
            raise ValueError("Push mode expects main and a GitHub origin.")
        git("fetch", "--quiet", "origin", "main")
        if git("rev-parse", "HEAD") != git("rev-parse", "FETCH_HEAD"):
            raise ValueError(
                "Local main and origin/main differ. Review and sync them before using --push."
            )


def render(r):
    lines = [
        "# Qwench · " + r["profile"] + " · " + r["run"],
        "",
        f"Mode `{r['mode']}` · model `{r['model']}` · temperature {r['temperature']} · limit {r['max_tokens']} output tokens",
        "",
        *([f"Proposal source · {r['source']}", ""] if "source" in r else []),
        f"**{r['decision']}** — {r['reason']}.",
        "",
        "| Inputs | Prompt | Exact | Last line | Cutoffs | Median seconds | Output tokens |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for split in ["dev", "check"]:
        for who in ["current", "candidate"]:
            m = r[split + "_" + who]
            lines.append(
                f"| {split} | {who} | {m['correct']}/{m['total']} | {m['last_line']} | {m['cutoff']} | {m['median']:.2f} | {m['tokens'] if m['tokens'] is not None else 'n/a'} |"
            )
    lines += ["", "## Fresh inputs", "", "| Category | Current | Candidate |", "|---|---:|---:|"]
    for name, count in r["check_current"]["groups"].items():
        lines.append(f"| {name} | {count}/5 | {r['check_candidate']['groups'][name]}/5 |")
    p = r["check_pair"]
    lines += [
        "",
        f"The candidate fixed {p['wins']} cases and lost {p['losses']} that the current prompt passed. Both had the same pass/fail outcome on {p['ties']}.",
        "",
        "## Reading this run",
        "",
        "The same model answered all questions. Only its system instructions changed. The score requires an exact answer after trimming outer whitespace. Extra explanations count as misses. Last line checks just the final line after removing a surrounding pair of bold markers. The GGUF profile rejects a drop in this count on fresh inputs. The Strata profile reports it for context only. The fresh inputs reuse the development templates, so this measures short-answer performance within these task families.",
        "",
        f"Suite `{r['suite']}` · development seed `{r['development_seed']}` · check seed `{r['check_seed']}` · first on check `{r['check_order'][0]}`",
        "",
        f"Version fingerprints · current `{r['current_id']}` · candidate `{r['candidate_id']}`",
        "",
        f"[Machine-readable summary]({r['run']}.json) · [Method](../../README.md)",
        "",
    ]
    return "\n".join(lines)


def finish(folder, state, commit, push):
    result = load(folder / "result.json")
    candidate = load(folder / "proposal.json")["prompt"]
    if PROFILE == "gguf":
        policy.parse(candidate)
        (folder / "candidate.py").write_text(candidate + "\n", encoding="utf8")
    if result["current_id"] != prompt_id(state["current"]) or result["candidate_id"] != prompt_id(
        candidate
    ):
        raise ValueError("Prompt mismatch. The active prompt has changed.")
    if result["check_seed"] in state["seeds"]:
        raise ValueError("Already recorded.")
    REPORTS.mkdir(parents=True, exist_ok=True)
    summary = REPORTS / (folder.name + ".json")
    report = summary.with_suffix(".md")
    if commit:
        check_repo(push)
    save(summary, result)
    report.write_text(render(result), encoding="utf8")
    if result["decision"] == "Adopt candidate":
        state["current"] = candidate
    state["history"].append(
        {"prompt": candidate, "development_passes": result["dev_candidate"]["correct"]}
    )
    state["seeds"].append(result["check_seed"])
    state["last"] = folder.name
    save(STATE, state)
    (PRIVATE / ("active.py" if PROFILE == "gguf" else "active.txt")).write_text(
        state["current"] + "\n", encoding="utf8"
    )
    print(result["decision"], "-", result["reason"], "\n", report, flush=True)
    if commit:
        files = [str(path.relative_to(ROOT)) for path in (report, summary)]
        git("add", "--", *files)
        before = result["check_current"]["correct"]
        after = result["check_candidate"]["correct"]
        git(
            "commit",
            "--only",
            "-m",
            f"Check {PROFILE} {folder.name} | {before} to {after} of 20 | " + result["decision"],
            "--",
            *files,
        )
        if push:
            git("push", "origin", "HEAD:refs/heads/main")


@contextmanager
def exclusive():
    PRIVATE.mkdir(parents=True, exist_ok=True)
    lock = PRIVATE.parent / "running.lock"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError(
            "Lab already running. If a crash left the profile lock behind, remove it after checking."
        ) from None
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(
        description="Let a local model propose and test its own system prompt."
    )
    parser.add_argument("--rounds", type=int, default=1, choices=range(1, 101), metavar="1..100")
    parser.add_argument(
        "--candidate",
        action="store_true",
        help="Read the proposed function from proposal.py in this checkout",
    )
    parser.add_argument(
        "--validate", action="store_true", help="Validate proposal.py without a model call"
    )
    parser.add_argument("--probe", action="store_true", help="Send a small request and exit")
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument(
        "--commit", action="store_true", help="Commit aggregate reports after each trial"
    )
    opts.add_argument(
        "--push", action="store_true", help="Commit and push each trial to origin/main"
    )
    args = parser.parse_args()
    supplied = None
    if args.candidate or args.validate:
        if PROFILE != "gguf" or args.rounds != 1:
            parser.error("Workspace proposals need one GGUF round")
        supplied = policy.clean((ROOT / "proposal.py").read_text(encoding="utf-8-sig"))
        policy.parse(supplied)
        previous = load(STATE) if STATE.exists() else initial()
        if supplied == previous["current"]:
            raise ValueError("Identical to active policy.")
        if args.validate:
            print("Valid workspace proposal", prompt_id(supplied))
            return
    check_server()
    if args.probe:
        reply = ask("Answer with a single integer.", "What is 9+6? Return only the integer.")
        print(
            "Connected to",
            MODEL,
            "in",
            reply["seconds"],
            "seconds. Exact match:",
            reply["answer"] == "15",
        )
        return
    commit = args.commit or args.push
    with exclusive():
        state = load(STATE) if STATE.exists() else initial()
        if state["model"] != MODEL or state["suite"] != VERSION:
            raise ValueError("Use a separate checkout for a different model or suite.")
        for i in range(args.rounds):
            if commit:
                check_repo(args.push)
            folder = PRIVATE / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            folder.mkdir()
            print(f"Round {i + 1}/{args.rounds} | {folder.name} | {MODEL}", flush=True)
            trial(folder, state, supplied)
            finish(folder, state, commit, args.push)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit("Stopped. Partial trials do not count.")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Stopped: {exc}")
