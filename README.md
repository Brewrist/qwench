# Qwench

**What happens when a local Qwen model can inspect and edit a working copy of its own runtime and weights?**

The main experiment uses VS Code and Cline with a two-shard GGUF model and matching llama.cpp source. In linked mode, Qwench edits the original files and an independent backup provides rollback. A fixed Python grader compares the two running versions and can publish one report per measurement.

**[Start the model and runtime experiment](RESEARCH.md)** · [Cline workflow](.clinerules/workflows/runtime.md) · [Benchmark code](runtime.py)

The public repository contains the harness and aggregate evidence. Weights, local code copies, machine paths and raw answers stay local. The first completed pilot below tested prompt changes on Strata. It provides no evidence of weight or engine improvements.

## Earlier prompt experiment

**Can a local language model write better instructions for itself?**

I gave Qwen a small piece of Python to rewrite. The function sees a question and chooses the instructions Qwen will receive when it answers. A separate program tests each rewrite against the previous version, keeps the winner, and records the failures as well as the wins.

The weights stay fixed. This experiment measures how much a model can change its behavior by changing the code around inference.

[Experiment reports](reports/) · [Question generator](tasks.py) · [Scoring and selection](experiment.py) · [Policy interpreter](policy.py)

**For the prompt-only track** [use these Cline steps](CLINE.md). Cline writes the Python function in the workspace, and Qwench scores it before publishing any results.

## First finding

In the [Strata pilot](reports/strata/20261231T092522Z.md), the revised prompt made answers shorter. On the fresh questions the median fell from 3.65 to 0.94 seconds and cutoffs fell from four to zero. Exact passes went from one to two out of 20. The rewrite fixed two cases and lost one. **The original stayed active.**

After the run, I checked what happened when I allowed explanations and scored just the last line, ignoring bold markers. The original had six matching final lines and the rewrite had three. That reversal is why the GGUF track now checks both formats. The extra measure was added after the pilot and had no role in its decision.

## What Qwen can change in the prompt-only track

Here is an example of the entire editable surface in the GGUF track.

```python
def instructions(question):
    if "python" in question.lower():
        return "Trace the program carefully. Return only the printed value."
    return "Return only the requested answer."
```

The initial function always returns the same general instruction. Qwen can introduce branches, combine keyword tests with `and` or `or`, and rewrite the returned strings. [The interpreter](policy.py) parses the function as a Python syntax tree and evaluates only these operations. It never imports generated files. Qwen has no shell or Git access.

There are two independent tracks. **GGUF** tests code changes with `qwen4-35b-a3b`. **Strata** tests a single prompt with `qwen4-35b-a3b-balanced`. Each keeps its own state, history and reports. Comparing the tracks directly would mix changes in the model, backend and experiment design.

## Run one round

You need Python 3.10 or later, a local OpenAI-compatible server and an already loaded model. There are no Python packages to install. Git is needed for versioned reports.

1. Start the server on loopback. The default GGUF track expects the exact model alias `qwen4-35b-a3b` on port 8080. Set `QWENCH_PORT` to change the port. The model list must include the expected alias.
2. From this directory, check the installation and send one short request.

```powershell
python -m unittest -v
python lab.py --probe
```

3. Run one local round, then check the saved scores against every recorded response.

```powershell
python lab.py
python audit.py
```

To run the Strata track instead, set `$env:QWENCH_PROFILE = "strata"` in PowerShell first. Set it back to `"gguf"` for the code experiment. Use a separate checkout if you change the actual model behind an alias.

### Record a series

| Command | After each completed round |
|---|---|
| `python lab.py --rounds 3` | Save locally |
| `python lab.py --rounds 3 --commit` | Save and commit the Markdown and JSON summaries |
| `python lab.py --rounds 3 --push` | Commit and push the two summaries to GitHub |
| `python audit.py RUN_ID` | Recompute a previous run from local evidence, without model calls |

On Windows, `Run-GGUF.cmd` probes the server, runs three rounds **with publishing enabled** and audits the last round. Use a dedicated checkout with a clean working tree. Push mode requires write access, Git authentication and a synchronized `main` branch on a GitHub `origin`. Fork the project first if you want reports on your own account.

Press Ctrl+C to interrupt. Unfinished batches retain their local logs and cannot win. If a push fails, check `git status` and `git log -1` before retrying `git push origin main`. A rejected proposal leaves the previous version active. The next round uses the last accepted version.

## How a round works

1. **Measure the current version.** Ask 20 short-answer questions using development seed 21739. Python computes the keys. The questions cover arithmetic, string manipulation, Python tracing and rule following, five per category.
2. **Propose one change.** Qwen sees up to ten development misses with expected answers, short excerpts of its own responses, and the last two attempts with development scores. It has no access to the fresh check answers while proposing. Invalid code gets up to two retries.
3. **Test both versions.** Run the candidate on development, then both versions on 20 more questions from a new seed. Check order varies by seed. Each request starts with a system message and one question. A completed round costs 80 scored requests plus any proposal requests. With `--candidate`, the local file supplied by the user or Cline replaces the proposal step.
4. **Make the decision.** The candidate must gain at least one development pass and two net fresh passes, with no drop in any fresh category. GGUF also requires at least as many correct final lines on fresh inputs. These are practical thresholds for a small trial. They do not establish statistical significance.

**Exact** requires a normal stop and an exact match after trimming outer whitespace. A correct result wrapped in bold fails. **Last line** checks only the final line, allowing one surrounding pair of Markdown bold markers. It misses answers written as sentences. **Cutoffs** count responses stopped by the output limit. Latency measures client wall time, including prompt handling and generation.

Scoring requests use temperature 0 and a 256-token cap. The client asks the server to disable thinking. Proposal requests use temperature 0.7 with caps of 700 tokens for GGUF and 300 for Strata. Servers may handle template options differently. Seeds reproduce the question sets. Model outputs and timings can vary.

## What the repository records

| Location | Contents | Visibility |
|---|---|---|
| `reports/<track>/<run>.md` | Comparison, decision, category breakdown | Shareable |
| `reports/<track>/<run>.json` | Metrics, seeds, model alias, version fingerprints | Shareable |
| `private/<track>/<run>/` | Settings, generated proposal, raw per-question JSONL logs, summary | Local |
| `private/<track>/state.json` | Current version and history used by the next round | Local |
| `private/gguf/active.py` or `private/strata/active.txt` | Readable copy of the selected version | Local |

A run ID is a UTC timestamp. A fingerprint is the first 12 hexadecimal characters of the SHA-256 digest of the version text. The public data lets readers regenerate the tasks and inspect the comparisons. Exact replay of a generated policy requires the corresponding private files. The experiment only applies changes inside Qwench. An accepted function affects later Qwench trials. The global server configuration stays unchanged.

## What would count as stronger evidence?

The fresh inputs reuse the same templates. A system could improve by learning their quirks. Before claiming a broader improvement, freeze the chosen version, compare it with the original on several unseen task families and report losses alongside gains. Keep that final evaluation out of the selection loop.
