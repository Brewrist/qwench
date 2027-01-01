"""Qwench stdio tools. Start with python -I qwench_mcp.py PATH_TO_QWENCH."""

import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from mcp.server.fastmcp import FastMCP

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
PRIVATE = ROOT / "private"
MCP = FastMCP("Qwench")
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def get(url):
    with urlopen(Request(url, headers={"User-Agent": "Qwench-MCP/1.0"}), timeout=40) as r:
        return r.read()


def run(args):
    result = subprocess.run(
        args,
        cwd=ROOT,
        creationflags=FLAGS,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=100,
        text=True,
        encoding="utf8",
        errors="replace",
        env=dict(os.environ, PYTHONUTF8="1"),
    )
    if result.returncode:
        raise RuntimeError(result.stderr[-800:] or result.stdout[-800:])
    return result.stdout.strip()


@MCP.tool()
def model_status() -> dict:
    """Show local server identity, model linkage, GPU memory and free disk space."""
    import shutil

    status = {
        "free_gib": round(shutil.disk_usage(ROOT).free / 2**30, 1),
        "benchmark_busy": (PRIVATE / "running.lock").exists(),
    }
    try:
        data = json.loads(
            get("http://127.0.0.1:" + str(int(os.getenv("QWENCH_PORT", "8080"))) + "/props")
        )
        path = Path(data["model_path"]).resolve()
        status.update(
            model=data.get("model_alias"),
            build=data.get("build_info"),
            active_shard=path.name,
            using_working_files=path.is_relative_to((ROOT / "local/model").resolve()),
        )
    except (OSError, ValueError, KeyError):
        status["server"] = "unavailable"
    try:
        status["gpu"] = run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.free,utilization.gpu",
                "--format=csv",
            ]
        )
    except (OSError, RuntimeError):
        status["gpu"] = "unavailable"
    return status


def inventory():
    path = PRIVATE / "runtime" / "inventory.json"
    if not path.exists():
        raise ValueError("Use refresh_inventory first.")
    return json.loads(path.read_text(encoding="utf8"))


@MCP.tool()
def refresh_inventory() -> str:
    """Re-read working GGUF headers and tensor directories into the local index without modifying weights."""
    return run([sys.executable, str(ROOT / "runtime.py"), "inspect"])


@MCP.tool()
def architecture() -> dict:
    """Return indexed model architecture, dimensions, quantization breakdown and per-shard sizes."""
    shards = inventory()
    result = {"metadata": {}, "shards": []}
    for shard in shards:
        tensors = shard["tensors"]
        result["metadata"].update({k: v for k, v in shard["metadata"].items() if len(str(v)) < 250})
        result["shards"].append(
            dict(
                file=shard["file"],
                tensors=len(tensors),
                tensor_bytes=sum(t["nbytes"] for t in tensors),
                types=dict(Counter(t["type"] for t in tensors)),
            )
        )
    return result


@MCP.tool()
def find_tensors(
    name_contains: str = "", storage_type: str = "", offset: int = 0, count: int = 25
) -> dict:
    """Page through matching tensors with names, dimensions, types, byte offsets and sizes."""
    hits = [
        dict(file=s["file"], **t)
        for s in inventory()
        for t in s["tensors"]
        if name_contains.lower() in t["name"].lower()
        and (not storage_type or t["type"].lower() == storage_type.lower())
    ]
    return dict(matches=len(hits), items=hits[offset : offset + count])


@MCP.tool()
def search_papers(query: str, count: int = 8) -> list[dict]:
    """Search Crossref for publications by title, keyword, method or author. Returns titles and DOI links."""
    response = json.loads(
        get(
            "https://api.crossref.org/works?"
            + urlencode({"query.bibliographic": query, "rows": count})
        )
    )
    return [
        dict(
            title=(item.get("title") or ["Untitled"])[0],
            url=item.get("URL"),
            published=item.get("published", {}).get("date-parts"),
        )
        for item in response["message"]["items"]
    ]


@MCP.tool()
def read_arxiv(arxiv_id: str, offset: int = 0, characters: int = 8000) -> dict:
    """Read a section of a public arXiv HTML paper. Pass the next offset for subsequent sections."""
    if not re.fullmatch(r"[0-9]{4}\.[0-9]{4,5}(v[0-9]+)?", arxiv_id):
        raise ValueError("Expected a numeric arXiv ID")
    file = ROOT / "local" / "papers" / (arxiv_id + ".txt")
    if not file.is_file():
        run([sys.executable, str(ROOT / "papers.py"), "read", arxiv_id])
    text = file.read_text(encoding="utf8")
    end = offset + characters
    return dict(
        source="https://arxiv.org/html/" + arxiv_id,
        text=text[offset:end],
        next_offset=end if end < len(text) else None,
    )


@MCP.tool()
def google_search(query: str) -> str:
    """Build a Google Search URL for Cline's browser. Open the returned URL in the browser to read results."""
    return "https://www.google.com/search?" + urlencode({"q": query})


@MCP.tool()
def leaderboard() -> str:
    """Read full benchmark rankings and active progress without taking a model slot."""
    return run([sys.executable, str(ROOT / "frontier.py"), "status"])


@MCP.tool()
def evaluate_version(
    label: str, development: bool = False, tokens: int = 8192, publish: bool = False
) -> dict:
    """Launch or resume a local Inspect AI benchmark in the background. Publish sends completed aggregate results to GitHub."""
    if (
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", label)
        or label == "interactive"
        or tokens < 1
    ):
        raise ValueError("Use a short version label and positive output token budget.")
    if (PRIVATE / "running.lock").exists():
        raise ValueError("An evaluation is already active. Call leaderboard.")
    if model_status().get("server") == "unavailable":
        raise ValueError("Local inference endpoint is offline.")
    folder = PRIVATE / "jobs"
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / (label + ".log")
    cmd = [
        sys.executable,
        "-u",
        str(ROOT / "frontier.py"),
        "dev" if development else "run",
        label,
        "--tokens",
        str(tokens),
    ]
    if publish:
        cmd.append("--push")
    with log.open("ab") as out:
        proc = subprocess.Popen(
            cmd,
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=out,
            creationflags=FLAGS,
            env=dict(os.environ, PYTHONUTF8="1"),
        )
    return dict(pid=proc.pid, label=label, log=log.relative_to(ROOT).as_posix(), publish=publish)


if __name__ == "__main__":
    MCP.run(transport="stdio")
