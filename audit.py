"""Verify a local experiment against its saved answer logs, without calling a model."""

import argparse
import re

from engine import MODEL, PRIVATE, PROFILE, score
from experiment import decide, load, paired, prompt_id, read_rows, summarize
from lab import REPORTS, STATE, render
from tasks import VERSION, suite


def require(value, name):
    if not value:
        raise ValueError(f"Verification failed for {name}")


def audit(run):
    require(re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", run), "run id")
    folder = PRIVATE / run
    res = load(folder / "result.json")
    require(
        res["suite"] == VERSION and res["profile"] == PROFILE and res["model"] == MODEL, "profile"
    )
    settings = load(folder / "settings.json")
    require(prompt_id(settings["current"]) == res["current_id"], "current version")
    require(
        prompt_id(load(folder / "proposal.json")["prompt"]) == res["candidate_id"],
        "candidate version",
    )
    metrics = []
    for group, field in [("dev", "development_seed"), ("check", "check_seed")]:
        expected = suite(res[field])
        require(settings[group] == res[field], "seed")
        groups = []
        for name in ["current", "candidate"]:
            rows = read_rows(folder / f"{group}-{name}.jsonl")
            require(len(rows) == len(expected) == 20, "row count")
            for row, case in zip(rows, expected):
                require(all(row[k] == v for k, v in case.items()), case["id"])
                require(score(case, row) == row["passed"], "score")
            metric = summarize(rows)
            require(metric == res[group + "_" + name], "summary")
            metrics.append(metric)
            groups.append(rows)
        require(paired(*groups) == res[group + "_pair"], "paired results")
    require(decide(*metrics) == (res["decision"], res["reason"]), "decision")
    require(load(REPORTS / (run + ".json")) == res, "published summary")
    require((REPORTS / (run + ".md")).read_text(encoding="utf8") == render(res), "report")
    print(f"Verified {PROFILE} {run} against 80 saved responses.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", nargs="?")
    args = parser.parse_args()
    audit(args.run or load(STATE)["last"])
