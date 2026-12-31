# Qwench research workspace

For runtime and model work, read RESEARCH.md and .clinerules/workflows/runtime.md. The editable project includes local/llama.cpp, local/model, local/agent and local/Start-Candidate.cmd. Inspect binary GGUF files with format-aware tools. In linked mode local/model points to the original shards. Check runtime status and preserve the independent recovery backup. Never edit a loaded model or the backup. Leave running or memory-mapped files alone. Keep the evaluator stable during a comparison. Do not send the model, its paths, agent source, credentials or raw logs to GitHub. Publish only the requested aggregate reports using the runner.

The separate prompt-only experiment in .clinerules/workflows/qwench.md applies only when explicitly requested.
