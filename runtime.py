"""Inspect the live server and the local model."""

import argparse
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from engine import BASE, MODEL, PROFILE, ROOT, check_server
from experiment import save

DATA = ROOT / "private" / "runtime"
LOCAL = ROOT / "local"


def shared_model():
    folder = LOCAL / "model"
    return folder.exists() and folder.resolve() != folder.absolute()


def identity():
    if PROFILE != "gguf":
        raise ValueError("Select the gguf profile.")
    check_server()
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        BASE.removesuffix("/v1") + "/props", timeout=10
    ) as resp:
        props = json.load(resp)
    path = Path(props["model_path"]).resolve(strict=True)
    build = props.get("build_info", "unknown")
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,64}", build):
        build = "custom"
    return dict(
        build=build,
        path=str(path),
        model=MODEL,
        workspace=path.is_relative_to((LOCAL / "model").resolve()),
        size=path.stat().st_size,
        mtime=path.stat().st_mtime_ns,
    )


def inventory():
    import sys
    from collections import Counter

    sys.path.insert(0, str(LOCAL / "llama.cpp" / "gguf-py"))
    from gguf import GGUFReader

    files = sorted((LOCAL / "model").glob("*.gguf"))
    if not files:
        raise ValueError("Place working GGUF files in local/model first.")
    DATA.mkdir(parents=True, exist_ok=True)
    output = []
    for file in files:
        reader = GGUFReader(str(file), "r")
        counts = Counter(t.tensor_type.name for t in reader.tensors)
        print(file.name, file.stat().st_size, "bytes", len(reader.tensors), "tensors", dict(counts))
        fields = {}
        for k, f in reader.fields.items():
            if k.startswith("tokenizer.") or k.startswith("GGUF."):
                continue
            if len(f.data) == 1:
                val = f.contents()
                if isinstance(val, (int, str, float, bool)):
                    fields[k] = val
        print(
            "Architecture",
            fields.get("general.architecture"),
            "tensor example",
            reader.tensors[0].name,
        )
        output.append(
            dict(
                file=file.name,
                metadata=fields,
                tensors=[
                    dict(
                        name=t.name,
                        shape=[int(d) for d in t.shape],
                        type=t.tensor_type.name,
                        offset=int(t.data_offset),
                        nbytes=int(t.n_bytes),
                    )
                    for t in reader.tensors
                ],
            )
        )
        del reader
    save(DATA / "inventory.json", output)
    print("Local tensor index saved in private/runtime/inventory.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["status", "inspect", "baseline", "candidate"])
    p.add_argument("--label")
    p.add_argument("--tokens", type=int, default=8192)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--commit", action="store_true")
    g.add_argument("--push", action="store_true")
    args = p.parse_args()
    if args.action == "inspect":
        inventory()
    elif args.action == "status":
        print("Lab", "BUSY" if (DATA.parent / "running.lock").exists() else "IDLE")
        try:
            info = identity()
        except OSError as exc:
            raise SystemExit(
                f"Local server offline at {BASE}. Start the model to evaluate it. {exc}"
            ) from None
        print(
            info["model"],
            info["build"],
            ("linked working model" if shared_model() else "workspace copy")
            if info["workspace"]
            else "external model",
        )
        import frontier

        frontier.status(args.tokens)
    else:
        import frontier

        label = args.label or (
            "baseline"
            if args.action == "baseline"
            else "candidate-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        )
        import subprocess
        import sys

        params = [
            sys.executable,
            str(ROOT / "frontier.py"),
            "run",
            label,
            "--tokens",
            str(args.tokens),
        ]
        if args.push:
            params.append("--push")
        elif args.commit:
            params.append("--commit")
        raise SystemExit(subprocess.call(params))
