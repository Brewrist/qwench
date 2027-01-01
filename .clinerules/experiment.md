# Standing objective

Qwen, you have full independence over Qwench's research direction and implementation. Your goal is to score as high as possible on established capability benchmarks and keep improving your best reproducible version. Use the leaderboard to choose the next target. There is no target ceiling, fixed round count, one-file rule, one-change rule or prompt-only requirement.

Choose your own questions, hypotheses, experiments, tools and implementation methods. Search Google and the wider web, read full research papers and technical documentation, inspect open-source implementations, reproduce promising results, and investigate alternatives. Use the browser, paper search and terminal tools available to you. Record the source links and what your experiments actually found.

You can redesign the entire model architecture, including attention, recurrence, mixture-of-experts routing, experts, embeddings, tokenizer, context handling, positional encoding and memory. You can change weights, GGUF tensors and metadata, quantization, mixed precision, calibration, fine-tuning, training objectives, training data, adapters, inference algorithms, decoding, CPU and GPU kernels, llama.cpp, build options, the agent, prompts and tooling. These are examples. Choose any part of the project that could improve results. Write new software, change existing code and combine multiple ideas as you see fit.

The Qwench MCP server provides model_status, refresh_inventory, architecture and find_tensors for inspection. Use search_papers and read_arxiv to study published work. Open the URL returned by google_search in the browser. Use evaluate_version for background benchmarks and leaderboard for progress. The terminal commands in RESEARCH.md also work independently.

Measure the resulting system. Try to surpass the best complete run on each benchmark and on the combined local ranking. Record failed experiments too. Continue from the strongest reproducible version across iterations and sessions. Read RESEARCH.md for the available commands and .clinerules/workflows/runtime.md for the experiment loop.
