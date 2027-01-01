"""Inspect AI tasks on actual AIME and GPQA Diamond data with local checkpointing."""

import time
from pathlib import Path

from inspect_ai import Task
from inspect_ai import eval as inspect_eval
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import GenerateConfig, get_model
from inspect_ai.scorer import Score, Scorer, Target, accuracy, scorer, stderr
from inspect_ai.solver import Generate, Solver, TaskState, solver
from lm_eval.tasks.aime.utils import process_results

import benchmarks as bench
from engine import BASE, MODEL
from experiment import load, save


def grade(name, text, key, finish):
    if finish != "stop":
        return False
    if name == bench.GPQA:
        return bench.extract(name, text) == key
    return bool(process_results({"answer": key}, [text])["exact_match"])


@solver
def timed_completion() -> Solver:
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        start = time.monotonic()
        state = await generate(state)
        state.metadata["seconds"] = round(time.monotonic() - start, 3)
        return state

    return solve


@scorer(metrics=[accuracy(), stderr()])
def benchmark_accuracy() -> Scorer:
    async def score(state: TaskState, target: Target) -> Score:
        name = state.metadata["benchmark"]
        text = state.output.completion
        reason = state.output.stop_reason
        if reason not in ("stop", "max_tokens", "model_length"):
            raise ValueError(f"Incomplete generation: {reason}")
        finish = "stop" if reason == "stop" else "length"
        passed = grade(name, text, target.text, finish)
        usage = state.output.usage
        record = dict(
            suite=name,
            index=state.metadata["index"],
            text=text,
            finish=finish,
            passed=passed,
            seconds=state.metadata["seconds"],
            tokens=usage.output_tokens if usage else None,
        )
        path = state.metadata.get("checkpoint")
        if path:
            save(Path(path), record)
        return Score(value=int(passed), answer=bench.extract(name, text))

    return score


def provider(tokens):
    return get_model(
        "openai-api/qwench/" + MODEL,
        base_url=BASE,
        api_key="local",
        config=GenerateConfig(
            temperature=0,
            max_tokens=tokens,
            seed=0,
            timeout=7200,
            max_retries=1,
            extra_body={"chat_template_kwargs": {"enable_thinking": True}},
        ),
    )


def build_task(name, items, folder=None, offset=0):
    pending = []
    for i, (prompt, key) in enumerate(items):
        meta = {"benchmark": name, "index": i}
        if folder is not None:
            path = folder / f"{offset + i:04d}.json"
            if path.exists():
                continue
            meta["checkpoint"] = str(path)
        pending.append(Sample(id=i + 1, input=prompt, target=key, metadata=meta))
    if not pending:
        return None
    return Task(
        name=name.lower().replace(" ", "_"),
        dataset=MemoryDataset(pending),
        solver=timed_completion(),
        scorer=benchmark_accuracy(),
        max_samples=1,
    )


def run_inspect(inputs, folder, tokens, info, server):
    model = provider(tokens)
    logs_dir = folder / "inspect"
    logs_dir.mkdir(exist_ok=True)
    rows = []
    for name, items in inputs.items():
        task = build_task(name, items, folder, len(rows))
        if task:
            if server() != info:
                raise ValueError("Server changed before evaluation.")
            logs = inspect_eval(
                task,
                model=model,
                log_dir=str(logs_dir),
                max_samples=1,
                log_buffer=1,
                display="plain",
                fail_on_error=True,
                log_model_api=False,
            )
            if server() != info:
                save(
                    folder / "changed.json",
                    {"message": "Server changed during evaluation. Use a new label."},
                )
                raise ValueError("Server changed during evaluation. Use a new label.")
            if len(logs) != 1 or logs[0].status != "success":
                raise RuntimeError(
                    "Incomplete Inspect run. Check local logs and repeat this command to resume."
                )
        for i, (_, key) in enumerate(items):
            row = load(folder / f"{len(rows):04d}.json")
            if (
                row["suite"] != name
                or row["index"] != i
                or row["passed"] != grade(name, row["text"], key, row["finish"])
            ):
                raise ValueError("Checkpoint verification failed.")
            rows.append(dict(**row, answer=bench.extract(name, row["text"])))
    return rows


if __name__ == "__main__":
    model = provider(8192)
    print("Configured local provider", model.name)
    for name in (*bench.MAIN, bench.DEV):
        job = build_task(name, bench.cases(name))
        print(job.name, len(job.dataset), "real samples ready")
