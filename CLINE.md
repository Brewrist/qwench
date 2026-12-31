# Optional prompt-only workflow

For model files and inference source, use [the main workspace guide](RESEARCH.md).

# Run Qwench from Cline

Open the **Qwench folder** in VS Code so Cline sees the project rules. The Cline extension runs the conversation. Your local model writes a candidate function. The Python program measures that exact file against the active version.

## 1. Connect the local model

In Cline settings, choose these values for the mode you use to run the experiment.

| Setting | Value |
|---|---|
| API provider | OpenAI Compatible |
| Base URL | `http://127.0.0.1:8080/v1` |
| Model ID | `qwen4-35b-a3b` |
| API key | Leave blank if allowed. If a value is required for an unauthenticated local server, use `local`. |

This setup assumes a loopback server without authentication. Keep command approval on. Cline can use your terminal directly, and the experiment requires no MCP server. See [Cline provider configuration](https://docs.cline.bot/provider-config/openai-compatible).

## 2. Check progress

In VS Code, run **Terminal → Run Task → Qwench - Show progress**, or enter the following in the terminal.

```powershell
python status.py --brief
```

If the first line says **BUSY**, wait for the current round to finish. Your local server can be busy processing one request at a time. The progress command uses no model calls.

## 3. Let Cline write the next candidate

In Cline's Act mode, paste this request.

> Read .clinerules/workflows/qwench.md and follow it for one GGUF experiment. Write the proposed Python function in proposal.py yourself, validate it, run the paired benchmark, publish only the aggregate reports and audit the result. If a round is busy, show progress and stop.

The [workflow](.clinerules/workflows/qwench.md) explains the function syntax and commands. The terminal runs `python lab.py --candidate --push`. That flag uses Cline’s file directly, so there is no second proposal request. The active version stays in place unless the candidate passes the selection rules. The public report identifies this proposal as `workspace`.

Before approving, check that Cline only edited `proposal.py`, which is ignored by Git. Keep secrets out of the conversation. Cline's workspace rules guide its behavior. Review the commands it asks to run.

## 4. Read the result

Open the newest Markdown file in `reports/gguf/` and press **Ctrl+Shift+V** for a preview. Run `python audit.py` to verify it against the saved local data. A check of 20 questions is a small experiment. Look at lost cases and final-line accuracy alongside exact matches.

For a series without Cline writing each candidate, use `python lab.py --rounds 3 --push`. Each round asks the local model for a fresh function directly through its API. Both paths use the same grader and share the GGUF history. See the [project README](README.md).
