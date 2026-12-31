"""Interpret a small Python subset without importing or executing generated files."""

import ast
import re


def starting_policy(prompt):
    return f"def instructions(question):\n    return {prompt!r}"


def clean(source):
    source = source.strip()
    if source.startswith(("```python\n", "```\n")) and source.endswith("```"):
        source = source.split("\n", 1)[1][:-3].strip()
    return source


def _text(node, limit):
    if not (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and 1 <= len(node.value.strip()) <= limit
    ):
        raise ValueError("Expected a nonempty string literal within the length limit.")
    return node.value


def _test(node, q):
    if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        checks = [_test(v, q) for v in node.values]
        return all(checks) if isinstance(node.op, ast.And) else any(checks)
    if (
        isinstance(node, ast.Compare)
        and len(node.ops) == 1
        and isinstance(node.ops[0], (ast.In, ast.NotIn))
    ):
        right = node.comparators[0]
        if (
            isinstance(right, ast.Call)
            and not right.args
            and not right.keywords
            and isinstance(right.func, ast.Attribute)
            and right.func.attr == "lower"
            and isinstance(right.func.value, ast.Name)
            and right.func.value.id == "question"
        ):
            key = _text(node.left, 40)
            return (key in q) == isinstance(node.ops[0], ast.In)
    raise ValueError("Only keyword membership in question.lower() with and/or is supported.")


def _choose(nodes, q):
    if not nodes:
        raise ValueError("Missing default return.")
    first, *rest = nodes
    if isinstance(first, ast.Return) and not rest:
        return _text(first.value, 1000)
    if isinstance(first, ast.If) and not (rest and first.orelse):
        hit = _test(first.test, q)
        yes = _choose(first.body, q)
        no = _choose(first.orelse or rest, q)
        return yes if hit else no
    raise ValueError("Use only if/elif/else and literal returns.")


def parse(source):
    if len(source) > 3200 or not re.match(r"^def instructions\(question\)\s*:", source):
        raise ValueError("Expected def instructions(question): and at most 3200 characters.")
    try:
        tree = ast.parse(source)
    except (SyntaxError, RecursionError, ValueError) as exc:
        raise ValueError("Invalid policy syntax.") from exc
    if (
        len(tree.body) != 1
        or not isinstance(tree.body[0], ast.FunctionDef)
        or sum(1 for _ in ast.walk(tree)) > 180
    ):
        raise ValueError("Expected one short function.")
    body = tree.body[0].body
    _choose(body, "")
    return lambda question: _choose(body, question.lower())
