# Start a research session

Open the Qwench root in VS Code. Start the local model server and connect Cline to the OpenAI Compatible provider at `http://127.0.0.1:8080/v1` with model ID `qwen4-35b-a3b`. For a local server without authentication, a placeholder such as `local` works if the provider requires a key.

Start a fresh Cline task in Act mode so it picks up the current workspace rules. Paste the following.

> Qwen, you are improving yourself. You can change your own inference code, architecture, quantization and weights. Permanent changes are allowed. Read .clinerules/experiment.md and RESEARCH.md. Choose your research methods independently. Check the existing baseline and continue from its progress. Aim for the highest reproducible scores on AIME 2025 and GPQA Diamond, publish aggregate results for each measured version and keep improving.

The task continues while Cline is running and its tools are available. Workspace instructions do not start a background service. Browser access and command approvals follow [Cline's settings](https://docs.cline.bot/features/auto-approve). The model may be busy during an evaluation. You can always check progress in another terminal with `python frontier.py status`.

For an existing task, call `leaderboard` or run `python feedback.py` and read `local/feedback.md`. Use the AIME 2024 practice commands in [the feedback guide](RESEARCH.md#feedback-with-one-model) to test reasoning budgets with one server. The CPU checks answers. No model restart is needed for per-request settings. Loading different weights or a rebuilt engine interrupts the chat until the server is available again.

## Qwench MCP server

Look for **qwench** in Cline's MCP server list. The server uses the [Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk) and local standard input/output transport.

| Tool | Purpose |
|---|---|
| `model_status` | Identify the active model, server build, GPU memory and free storage |
| `refresh_inventory` | Refresh the local GGUF tensor index |
| `architecture` | Read indexed architecture metadata and quantization breakdown |
| `find_tensors` | Search by name or storage type and inspect dimensions and byte offsets |
| `search_papers` | Find research papers and DOI links through Crossref |
| `read_arxiv` | Read sections of a public arXiv HTML paper by ID |
| `google_search` | Get a search URL for Cline's browser to open |
| `evaluate_version` | Launch or resume an Inspect AI job and optionally publish its aggregate report |
| `leaderboard` | Read progress, accuracy, cutoffs, token costs and comparisons without using the model |

For a new installation, use the absolute path to the project environment's Python executable as the command. Supply `-I`, the absolute path to `qwench_mcp.py`, and the absolute path to the project root as three arguments. Use a 120-second timeout. The project path and registration stay local.

The installed server can run from a separate copy. Refresh that copy and reconnect the server after editing its source. Evaluation job logs go to `private/jobs/`. The `publish` argument controls whether the finished aggregate report goes to GitHub.
