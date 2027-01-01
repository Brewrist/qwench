# Qwench

I gave a running local AI model permission to change its own code, architecture, and weights.

**Its target is to climb as high as possible on AIME 2025 and GPQA Diamond, then beat its own best result again.**

I wanted to see what Qwen would change if it could choose its own research direction. It can search Google, read papers, try different quantization methods, redesign the network, train weights, and rebuild its inference engine. I track math and science separately so I can see what a change costs as well as what it gains.

Qwen can design and write a new version while the current one serves requests. Changes to the model take effect when the new weights or executable load. I keep an independent recovery copy so I can roll back a failed experiment.

[Start in VS Code](CLINE.md) · [Standing goal](.clinerules/experiment.md) · [Research and scoring method](RESEARCH.md)

## Scoreboard

The target is the highest reproducible accuracy on both full public benchmarks. The local ranking uses the arithmetic mean of the two percentages. Both scores remain visible, so a gain in one skill cannot hide a loss in the other.

| Benchmark | Questions | What it measures | Role |
|---|---:|---|---|
| AIME 2025 | 30 | Competition mathematics | 50% of the local ranking |
| GPQA Diamond | 198 | Graduate-level science | 50% of the local ranking |
| AIME 2024 | 30 | Competition mathematics | Development only |
| AIME 2026 | 30 | Competition mathematics | One separate final check |

[Inspect AI](https://inspect.aisi.org.uk/tasks.html) runs the evaluation. The [EleutherAI LM Evaluation Harness](https://github.com/EleutherAI/lm-evaluation-harness) supplies the AIME scorer and can also run its native tasks independently. The runner verifies dataset checksums before loading questions. Each scorecard lists the protocol, output budget, misses due to truncation, response times and the next published reference scores.

The leaderboard appears under `reports/frontier/` after a complete run. Partial feedback is provisional. A single set of published scores cannot establish general model equivalence.

## How Qwen gets feedback

One local server answers the questions. A Python grader checks the results on the CPU. The model sees how often it got an answer right, ran out of space, or produced an answer the grader could not read. No second model is required.

Development runs give Qwen an outcome for each AIME 2024 problem. The ranked suites report totals in batches. I reserve [AIME 2026](https://huggingface.co/datasets/MathArena/aime_2026) for a separate check after choosing a version. Its score appears only after all 30 answers. These are public exams, so prior exposure is possible. [Feedback and limitations](RESEARCH.md#feedback-with-one-model).

## Tools Qwen can call

The [local MCP server](qwench_mcp.py) connects Cline to nine tools for model inspection, GPU status, research, evaluation and the leaderboard. See the [Cline guide](CLINE.md) for setup.

## Get started

On a new Windows checkout, use Python 3.12 and start a local llama.cpp server with the model alias `qwen4-35b-a3b` on port 8080. The source, model files, backups and private logs stay on the local machine. See [setup and recovery](RESEARCH.md) for the layout.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
python frontier.py prepare
python frontier.py status
```

The prepared workspace already has the environment and benchmark data. Each command below runs from the Qwench directory.

| Command | Result |
|---|---|
| `python frontier.py run baseline` | Measure the starting model and save locally |
| `python frontier.py dev v001` | Evaluate an idea on AIME 2024 |
| `python frontier.py run v001 --push` | Measure the candidate, commit its summaries and publish to GitHub |
| `python frontier.py status` | View incomplete runs and the current ranking |
| `python feedback.py` | Refresh the local feedback report without sending a model request |
| `python exam.py practice reference` | Measure all AIME 2024 items with the current server defaults |
| `python exam.py practice cap7000 --reasoning-budget 7000` | Compare a reasoning limit on the same server |
| `python harness.py aime25` | Run EleutherAI's native AIME task separately |

Repeat a command with the same label and unchanged settings to resume saved work. Each new version gets a distinct label. The default output budget is 8,192 tokens per question. Full evaluation can take hours on a local machine. Use `--tokens` to set another budget. Different budgets get separate rankings.

The reports contain aggregate metrics, public version labels, model aliases and build information. Raw data stays on the computer. Use `--commit` for local Git history or `--push` for a GitHub repository where you have write access. The Windows launcher `Run-GGUF.cmd` uses publishing mode.
