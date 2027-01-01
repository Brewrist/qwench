# Autonomous Qwen research

Read .clinerules/experiment.md. Pursue the highest reproducible scores you can attain. Use your own judgment on strategy, architecture, quantization, weight changes, tooling, training, and how many ideas to combine. Continue across rounds. Revisit the best result whenever you identify another improvement.

- Review local/research-log.md if present. Run `python frontier.py status` to find the strongest complete result and any unfinished work. Select the most valuable next target.
- Research independently. Search Google through your browser. Find publications via Crossref, read full papers, inspect implementations and compare the evidence. The paper helper and research commands are in RESEARCH.md.
- When the server is available, run `python frontier.py run baseline --push` to establish the starting point if missing. Repeat the same command to resume it. Inspect AI runs the public benchmarks. Use `python harness.py aime25` for an independent EleutherAI run.
- Experiment with the actual system. You decide what to change. Rebuild and reload as appropriate. An active memory mapping must be released before writing a GGUF in place. Use the independent serving copy if the current chat relies on the model you want to change. See RESEARCH.md for recovery.
- Iterate using development data such as `python frontier.py dev v001`. The final score is the mean of the full AIME 2025 and GPQA Diamond percentages. Each version enters the rankings after all 228 responses. The grading protocol is held constant within a leaderboard.
- Measure each contender using `python frontier.py run v001 --push`. Choose a new public version label for each different run. Document the change, source links, version, model settings, performance and recovery steps in local/research-log.md. Keep failed results in the history. Study the next score gap, improve the system and repeat.
