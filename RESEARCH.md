# Qwench · Model and runtime experiments

Open the entire Qwench folder in VS Code. This workspace is set up for Cline to work on the inference engine, model files and launcher. The original server can keep answering requests while its independent copy is edited.

## Start in Cline

In Cline settings use **OpenAI Compatible**, base URL `http://127.0.0.1:8080/v1` and model ID `qwen4-35b-a3b`. If a key is required for this unauthenticated local endpoint, use `local`. Review proposed commands before approving them. The [Cline provider guide](https://docs.cline.bot/provider-config/openai-compatible) explains these fields.

Paste this into Cline in Act mode.

> Read RESEARCH.md and .clinerules/workflows/runtime.md. Run the status and GGUF inventory checks. Show me which files implement my model. Record a baseline and publish the aggregate results. Pick one measurable improvement to the inference code, launcher or working GGUF. Explain your hypothesis, make one reversible change in local/ and test it offline. Leave the original cache, live server and grader intact. Stop before switching servers and tell me what to do next.

The workspace instructions guide Cline. They do not isolate it from the operating system. The terminal already provides the file and build access needed here. MCP is a standard for connecting an AI application to additional tools. This project does not require one.

## Find the files

| Local path | Role |
|---|---|
| `local/model/` | Two independent GGUF shards. Keep both together and load the first. |
| `local/llama.cpp/src/models/qwen4exp.cpp` | Qwen4 inference graph and model-specific loading code |
| `local/llama.cpp/src/llama-model-loader.cpp` | General model loading |
| `local/llama.cpp/gguf-py/gguf/scripts/` | Format-aware inspection, metadata and conversion tools |
| `local/Start-Candidate.cmd` | Starts the working GGUF with the copied Windows runtime |
| `local/runtime/` | Prebuilt server and DLLs. They do not change when C++ files are edited. |
| `local/agent/` | Copies of the optional Python context agent. Cline and llama-server do not run these files automatically. |
| `private/runtime/inventory.json` | Regenerated local index of metadata, tensor names, dimensions, storage types and byte offsets |

The GGUF files hold numerical tensors and metadata. The model cannot read 31 GB of binary data into its chat context. Cline can run a script that opens a shard, inspects selected tensors and writes a measured modification. Never save a GGUF through a text editor. Random byte edits can silently break the model. Metadata edits alone do not train it.

The checked-out [llama.cpp source](https://github.com/ggml-org/llama.cpp/tree/88405c1afe4557e6e90e078650d94d61a3a568aa) matches build b13171. It is the inference implementation. The original training pipeline and training data are separate artifacts. For C++ changes follow the [build guide](https://github.com/ggml-org/llama.cpp/blob/b13171/docs/build.md) and point the candidate launcher at the rebuilt server with its matching libraries. Confirm the build with `--version`. The copied launcher initially uses the prebuilt executable.

## Measure a real change

Run commands from the project root. The status command shows which file location is active without exposing its path. Only the two measurement commands generate answers.

```powershell
python runtime.py status
python runtime.py inspect
python runtime.py baseline --push
```

The baseline uses the original server. After it finishes and the offline edits are complete, stop the original server yourself. Start `local\Start-Candidate.cmd` and wait for the API to return. Both launchers use port 8080. Switching interrupts Cline if the same server powers it. Reconnect and run the following.

```powershell
python runtime.py status
python runtime.py candidate --push
```

Each completed measurement makes 20 requests using the same system prompt, scoring rules, temperature, token limit and question seed. Each `--push` commits and pushes a Markdown report and a JSON summary to `reports/runtime/`. Use `--commit` for local Git history or omit both flags for local files only. Keep the Git working tree clean in publishing mode. The nested llama.cpp checkout has separate history.

The candidate must load from `local/model/`. The runner checks the server path and build, then pairs answers against the most recent baseline. A second baseline becomes the new reference. It never deploys anything. Build labels and file paths cannot prove which code changed. Record the exact diff and runtime settings locally. Use multiple trials to separate a real gain from warm caches and noise. Repeated use makes this suite a development set.

## Recovery

For an immediate rollback, stop the candidate and start the original external launcher. No deletion is necessary. Both working files are disposable. Both original shards must remain in the external cache. Clearing that cache would remove this recovery source.

To regenerate the working copies after stopping the candidate, first run `python restore.py` to check the originals. Rename `local/model` to an unused name such as `local/model-old`. Run `python restore.py --restore`. It requires the size of both shards plus 1 GiB free, refuses to overwrite an existing folder and copies into a staging folder first. It does not change the original files. Run `python runtime.py inspect` again before reloading. These copies share a disk and cannot protect against disk failure.

## Setting up a different computer

The public repo excludes local assets and paths. Clone llama.cpp at b13171 into `local/llama.cpp`, install the Python dependencies in its gguf-py project, and copy your own model into `local/model/`. Use independent files, avoiding links to the originals. Provide your own matching server launcher. The optional recovery helper expects a private `private/originals.json` array containing each original's absolute `path`, byte `size` and modification time `mtime` in nanoseconds. The runner expects a llama.cpp server exposing `/props` and the configured model alias on localhost.
