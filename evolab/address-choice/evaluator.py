"""Evaluator for address-choice.

Gates: static check, valid positions without repeats, CPU limit for the whole split.
Score (maximize) = mean over the states of the share of right first answers.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

WORKER = Path(__file__).parent / "choose_worker.py"
WORKERS = 2
TIMEOUT_S = {"dev": 380, "holdout": 1800}
MAX_CPU_S = {"dev": 240.0, "holdout": 1200.0}
MAX_CODE_BYTES = 40_000
EXAMPLES = 14

ALLOWED_IMPORTS = {
    "collections", "itertools", "heapq", "math", "bisect", "functools", "operator", "re", "unicodedata",
    "typing", "dataclasses", "array", "string", "difflib", "statistics", "__future__", "rapidfuzz",
    "brwhere.reader", "brwhere.words", "brwhere.similarity",
}  # fmt: skip
BANNED_NAMES = {
    "open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "__builtins__",
    "breakpoint", "input",
}  # fmt: skip
ALLOWED_DUNDERS = {"__init__", "__name__", "__slots__", "__len__", "__missing__"}


def static_check(source: str) -> str | None:
    """Return why the candidate source is rejected, or None if it passes."""
    if len(source.encode()) > MAX_CODE_BYTES:
        return f"{len(source.encode()) / 1000:.1f} KB of source (at most {MAX_CODE_BYTES / 1000:g} KB)"
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return f"syntax error: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            modules = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for module in modules:
                if module not in ALLOWED_IMPORTS and module.split(".")[0] not in ALLOWED_IMPORTS:
                    return (
                        f"import of {module!r} is not allowed (allowed: {', '.join(sorted(ALLOWED_IMPORTS))})"
                    )
        elif isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            return f"use of {node.id!r} is not allowed"
        elif isinstance(node, ast.Attribute):
            dunder = node.attr.startswith("__") and node.attr.endswith("__")
            if node.attr in {"cities", "open"} or (dunder and node.attr not in ALLOWED_DUNDERS):
                return f"attribute access {node.attr!r} is not allowed"
    if "Chooser" not in {n.name for n in tree.body if isinstance(n, ast.ClassDef)}:
        return "missing top-level class Chooser"
    return None


def _run(candidate: str, data: Path, split: str, workdir: str) -> dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, "-I", str(WORKER), candidate, str(data)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=workdir,
        timeout=TIMEOUT_S[split],
        check=False,
    )
    lines = [line for line in proc.stdout.splitlines() if line.startswith("RESULT ")]
    if not lines:
        return {"error": proc.stderr[-1500:]}
    result: dict[str, Any] = json.loads(lines[-1].removeprefix("RESULT "))
    return result


def _name(spot: list[Any]) -> str:
    return f"{spot[0]}, {spot[1]}, {spot[2]}"


def evaluate(candidate: str, data_dir: str, split: str, workdir: str) -> dict[str, Any]:
    source = Path(candidate).read_text(encoding="utf-8")
    rejection = static_check(source)
    if rejection:
        return {"valid": False, "feedback": f"static check failed: {rejection}"}
    paths = sorted((Path(data_dir) / split).glob("*.json"))
    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(lambda path: _run(candidate, path, split, workdir), paths))
    crashed = next((r["error"] for r in results if "error" in r), None)
    if crashed is not None:
        return {"valid": False, "feedback": f"the chooser crashed:\n{crashed}"}
    cpu = sum(r["cpu"] for r in results)
    if cpu > MAX_CPU_S[split]:
        return {"valid": False, "feedback": f"{cpu:.0f}s of CPU (at most {MAX_CPU_S[split]:.0f}s)"}
    scores: dict[str, float] = {}
    lines, examples = [], []
    kinds: Counter[str] = Counter()
    for path, result in zip(paths, results, strict=True):
        cities = json.loads(path.read_text(encoding="utf-8"))
        truth = json.loads((Path(data_dir) / "truth" / split / path.name).read_text(encoding="utf-8"))
        first = among = total = 0
        for city, answers, rights in zip(cities, result["answers"], truth, strict=True):
            spots = city["spots"]
            for text, answer, right in zip(city["texts"], answers, rights, strict=True):
                if len(set(answer)) != len(answer) or any(not 0 <= i < len(spots) for i in answer):
                    return {"valid": False, "feedback": f"{path.stem}: repeated or unknown positions"}
                total += 1
                first += answer[:1] != [] and answer[0] in right
                among += any(i in right for i in answer)
                if answer[:1] != [] and answer[0] in right:
                    continue
                if not right:
                    kinds["no street with a similar name near the real place (cannot be right)"] += 1
                    continue
                kinds[
                    "right street in your 5, but not first"
                    if set(answer) & set(right)
                    else "right street missed"
                ] += 1
                chosen = _name(spots[answer[0]]) if answer else "nothing"
                examples.append(f"  {text}\n    chose: {chosen}\n    right: {_name(spots[right[0]])}")
        scores[path.stem] = first / total
        lines.append(
            f"  {path.stem}: first {first / total:.4f}, among 5 {among / total:.4f} ({total} addresses)"
        )
    score = sum(scores.values()) / len(scores)
    step = max(1, len(examples) // EXAMPLES)
    start = len(source) % step  # other examples for other candidates
    feedback = [f"mean of the states {score:.5f}; {cpu:.0f}s of CPU", *lines]
    feedback += [f"  {n:5d}  {kind}" for kind, n in kinds.most_common()]
    if split == "dev":
        feedback += ["Some mistakes:", *examples[start::step][:EXAMPLES]]
    return {"valid": True, "score": round(score, 6), "metrics": scores, "feedback": "\n".join(feedback)}
