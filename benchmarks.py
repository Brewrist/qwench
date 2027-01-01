"""Load verified public datasets locally. The API receives only the question and choices."""

import csv
import hashlib
import io
import json
import random
import re
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent / "private" / "benchmarks"
GPQA = "GPQA Diamond"
AIME = "AIME 2025"
DEV = "AIME 2024"
MAIN = (AIME, GPQA)
SIZES = {GPQA: 198, AIME: 30, DEV: 30}
SHA = {
    AIME: "f4f7fa93c3eeb3039aae756a7478bf1253e936e7ffbaa1778d2be48f1052be0d",
    DEV: "7abac38d61a1234a9efe5bf9a5297d807a2a8e6f3033e30586fe3367b6227229",
    GPQA: "41d1213cd7a4998605a26c2798500652572007161b3a92817ba46b35befcd305",
    "template": "84616c52821a30ae3f55f153a763153fd833cb41b547b09f547b46e6337f8f35",
}
ENDPOINT = "https://datasets-server.huggingface.co/rows?dataset={}&config=default&split=train&offset=0&length=30"
URLS = {
    GPQA: "https://openaipublic.blob.core.windows.net/simple-evals/gpqa_diamond.csv",
    "template": "https://raw.githubusercontent.com/openai/simple-evals/652c89d0ca9df547706735883097e9537d40dc47/common.py",
    AIME: ENDPOINT.format("MathArena/aime_2025"),
    DEV: ENDPOINT.format("HuggingFaceH4/aime_2024"),
}


def cached(name):
    path = DATA / (SHA[name] + ".data")
    if path.is_file():
        data = path.read_bytes()
    else:
        with urllib.request.urlopen(URLS[name], timeout=60) as resp:
            data = resp.read()
        if name in (AIME, DEV):
            source = json.loads(data)
            if source["num_rows_total"] != 30:
                raise ValueError("Incomplete AIME data")
            data = json.dumps(
                [[r["row"]["problem"], int(r["row"]["answer"])] for r in source["rows"]],
                separators=(",", ":"),
            ).encode()
    if hashlib.sha256(data).hexdigest() != SHA[name]:
        raise ValueError(f"{name} content changed. Review the source before updating checksums.")
    if not path.exists():
        DATA.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return data.decode("utf8")


def cases(name):
    items = []
    if name == GPQA:
        # Use the released prompt as data. Never import or execute downloaded Python.
        template = (
            cached("template")
            .split('QUERY_TEMPLATE_MULTICHOICE = """', 1)[1]
            .split('"""', 1)[0]
            .strip()
        )
        rng = random.Random(0)
        for row in csv.DictReader(io.StringIO(cached(name))):
            options = [row["Correct Answer"]] + [row[f"Incorrect Answer {k}"] for k in range(1, 4)]
            perm = rng.sample(range(4), 4)
            choices = [options[i] for i in perm]
            text = template.format(Question=row["Question"], **dict(zip("ABCD", choices)))
            items.append((text, "ABCD"[choices.index(options[0])]))
    elif name in (AIME, DEV):
        for problem, answer in json.loads(cached(name)):
            if not 0 <= answer <= 999:
                raise ValueError("Unexpected AIME key")
            items.append(
                (
                    problem + "\n\nSolve the problem. End with the final integer in \\boxed{...}.",
                    str(answer),
                )
            )
    else:
        raise ValueError("Unknown benchmark")
    if len(items) != SIZES[name] or len(set(q for q, _ in items)) != SIZES[name]:
        raise ValueError("Missing or duplicate questions")
    return items


def extract(name, text):
    if name == GPQA:
        # OpenAI simple-evals uses the first matching Answer marker.
        m = re.search(r"(?i)Answer[ \t]*:[ \t]*\$?([A-D])\$?", text)
        return m[1].upper() if m else None
    line = text.strip().split("\n")[-1].strip()
    match = re.fullmatch(r"(?i)(?:final\s+)?(?:answer\s*[:=]\s*)?(\d{1,3})[.]?", line)
    if match:
        return str(int(match[1]))
    boxes = re.findall(r"\\boxed\s*\{([^{}]*)\}", text)
    if boxes and re.fullmatch(r"\s*\d{1,3}\s*", boxes[-1]):
        return str(int(boxes[-1]))
    return None


if __name__ == "__main__":
    for name in (*MAIN, DEV):
        print(name, len(cases(name)), "unique questions verified")
