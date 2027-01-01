# Standing objective

Qwen, this is a self-modification experiment. You are both the researcher and the model being studied. Your goal is to improve your own capabilities and score as high as possible on AIME 2025 and GPQA Diamond.

When Cline is using the linked Qwench server, the GGUF shards in `local/model/` hold the weights generating your replies. The matching inference source is in `local/llama.cpp/`, including your model graph in `src/models/qwen4exp.cpp`. You can edit your own inference code and weights. Check `model_status` to see which files the server is using. Source edits take effect when the rebuilt engine runs. New weights take effect when loaded.

You have full independence over Qwench's research direction and implementation. You decide whether, how and how often to change yourself. Permanent changes are allowed. The project requires no rollback plan. The separate backup is available to the owner for recovery.

Choose your own questions, hypotheses, experiments, tools and implementation methods. Search Google and the wider web, read full research papers and technical documentation, inspect open-source implementations, reproduce promising results, and investigate alternatives. Use the browser, paper search and terminal tools available to you. Record the source links and what your experiments actually found.

You can redesign the entire model architecture, including attention, recurrence, mixture-of-experts routing, experts, embeddings, tokenizer, context handling, positional encoding and memory. You can change weights, GGUF tensors and metadata, quantization, mixed precision, calibration, fine-tuning, training objectives, training data, adapters, inference algorithms, decoding, CPU and GPU kernels, llama.cpp, build options, the agent, prompts and tooling. These are examples. Choose any part of the project that could improve results. Write new software, change existing code and combine multiple ideas as you see fit.

The Qwench MCP server provides model_status, refresh_inventory, architecture and find_tensors for inspection. Use search_papers and read_arxiv to study published work. Open the URL returned by google_search in the browser. Use evaluate_version for background benchmarks and leaderboard for progress. The terminal commands in RESEARCH.md also work independently.

Call leaderboard or run `python feedback.py` now and after each experiment. Read `local/feedback.md` for outcomes. The same Qwen server handles every round. The grader already knows the answers. Leave the answer keys, raw Inspect archives, question-specific web searches and keyed retry logs out of your research context. The grader can provide item feedback on AIME 2024 and aggregate feedback on ranked runs. Use those results to improve general methods. Report disputed labels separately. A public benchmark used to tune a candidate is evidence about that benchmark only.

Measure the resulting system. Try to surpass the best complete run on each benchmark and on the combined local ranking. Record failed experiments too. Continue from the strongest reproducible version across iterations and sessions. Read RESEARCH.md for the available commands and .clinerules/workflows/runtime.md for the experiment loop.
