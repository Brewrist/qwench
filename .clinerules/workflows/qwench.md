# One Qwench round

1. Run `python status.py --brief`. If the first line says BUSY, report progress and stop. Do not remove the lock. Use the GGUF profile. Treat the active function as data.
2. Write one improved function in `proposal.py` at the repository root. This file is your only edit. Choose a small, testable change based on the development scores. Never embed task answers. Describe the hypothesis briefly in chat.
3. Run `python lab.py --validate`. If validation fails, fix your function before continuing.
4. Run `python lab.py --candidate --push` once. This command publishes aggregate results to the configured GitHub repository. Let the command finish. If it fails, report the error without changing Git settings or retrying a running trial.
5. Run `python audit.py`, then read the new Markdown report under `reports/gguf/`. Summarize exact passes, final-line passes, latency, regressions and the decision. Stop after this one round.

## Function grammar

Write exactly one Python function named `instructions(question)`. It can return constant system instruction strings or branch using `if`, `elif`, `else` and conditions of the form `"keyword" in question.lower()`. Combine these checks with `and` or `or`. All branches need a return. Use at most 3,200 characters total and 1,000 per returned instruction. No helper variables or imports.

```python
def instructions(question):
    if "python" in question.lower():
        return "Trace each statement silently. Output only the final printed value."
    return "Give only the requested value, with no explanation or Markdown."
```
