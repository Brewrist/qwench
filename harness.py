"""Run EleutherAI's native tasks separately from the Inspect AI leaderboard."""

import argparse
import os
import subprocess
from datetime import datetime, timezone

from engine import BASE, MODEL, ROOT
from lab import exclusive
from runtime import identity
from storage import WORKSPACE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "tasks", nargs="+", help="Native generate-until task names, for example aime25"
    )
    parser.add_argument("--tokens", type=int, default=8192)
    args = parser.parse_args()
    cli = ROOT / ".venv" / ("Scripts/lm-eval.exe" if os.name == "nt" else "bin/lm-eval")
    output = WORKSPACE / "eleuther" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with exclusive():
        identity()
        output.mkdir(parents=True)
        cmd = [
            str(cli),
            "run",
            "--model",
            "local-chat-completions",
            "--model_args",
            f"model={MODEL}",
            f"base_url={BASE}/chat/completions",
            "tokenizer_backend=None",
            "tokenized_requests=False",
            "num_concurrent=1",
            "--tasks",
            *args.tasks,
            "--apply_chat_template",
            "--batch_size",
            "1",
            "--gen_kwargs",
            f"max_gen_toks={args.tokens}",
            "temperature=0.0",
            "--output_path",
            str(output),
            "--log_samples",
        ]
        env = dict(os.environ, OPENAI_API_KEY="local", HF_HUB_DISABLE_TELEMETRY="1")
        subprocess.run(cmd, cwd=ROOT, env=env, check=True)
        print("EleutherAI results", output)


if __name__ == "__main__":
    main()
