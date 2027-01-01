"""Local JSON checkpoints."""

import json


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)


def load(path):
    return json.loads(path.read_text(encoding="utf8"))
