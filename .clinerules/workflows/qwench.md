# Autonomous Qwen research

Read .clinerules/experiment.md. Pursue the highest reproducible scores you can attain. Use your own judgment on strategy, architecture, quantization, weight changes, tooling, training, and how many ideas to combine. Continue across rounds. Revisit the best result whenever you identify another improvement.

- Review local/research-log.md if present. Run `python frontier.py status` to find the strongest complete result and any unfinished work. Select the most valuable next target.
- Research independently. Search Google through your browser. Find publications via Crossref, read full papers, inspect implementations and compare the evidence. The paper helper and research commands are in RESEARCH.md.
- When the server is available, run `python frontier.py run baseline --push` to establish the starting point if missing. Repeat the same command to resume it. Inspect AI runs the public benchmarks. Use `python harness.py aime25` for an independent EleutherAI run.
- You are experimenting on yourself. You decide whether to change your own code, weights, architecture or any other part of the system. Permanent changes are allowed. Writing to a memory-mapped GGUF can corrupt the running model. Unloading it first releases the mapping. An independent serving copy can keep the chat available during a rebuild or reload.
- Iterate using development data such as `python frontier.py dev v001`. The final score is the mean of the full AIME 2025 and GPQA Diamond percentages. Each version enters the rankings after all 228 responses. The grading protocol is held constant within a leaderboard.
- Measure each contender using `python frontier.py run v001 --push`. Choose a new public version label for each different run. Document the change, source links, version, model settings and performance in local/research-log.md. Keep failed results in the history. Study the next score gap, improve the system and repeat.
