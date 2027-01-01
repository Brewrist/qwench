# Start a research session

Open the Qwench root in VS Code. Start the local model server and connect Cline to the OpenAI Compatible provider at `http://127.0.0.1:8080/v1` with model ID `qwen4-35b-a3b`. For a local server without authentication, a placeholder such as `local` works if the provider requires a key.

Start a fresh Cline task in Act mode so it picks up the current workspace rules. Paste the following.

> Read .clinerules/experiment.md and RESEARCH.md. Pursue the highest reproducible scores you can achieve. You have full independence over the project’s research methods and implementation. Search Google, read research papers, and change any part of the model or software, including architecture, quantization, weights, training and inference. Establish the full baseline, keep improving across rounds, and publish the aggregate reports for each measured version. Use the strongest reproducible version as the next starting point.

The task continues while Cline is running and its tools are available. Workspace instructions do not start a background service. Browser access and command approvals follow [Cline's settings](https://docs.cline.bot/features/auto-approve). The model may be busy during an evaluation. You can always check progress in another terminal with `python frontier.py status`.

If Cline is running on the model being modified, switch the conversation to an independent serving copy before unloading the working model. Keep the backup available for recovery. [Research commands and recovery](RESEARCH.md).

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
| `leaderboard` | See results and resumable runs while the server works |

For a new installation, use the absolute path to the project environment's Python executable as the command. Supply `-I`, the absolute path to `qwench_mcp.py`, and the absolute path to the project root as three arguments. Use a 120-second timeout. The project path and registration stay local.

The installed server can run from a separate copy. Refresh that copy and reconnect the server after editing its source. Evaluation job logs go to `private/jobs/`. The `publish` argument controls whether the finished aggregate report goes to GitHub.
