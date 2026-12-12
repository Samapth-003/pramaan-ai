"""Single-head attention encoder for predicate alignment, with a local JSON checkpoint."""
import json
import math
from functools import lru_cache
from pathlib import Path
from .language import norm

LABELS = ("entailment", "contradiction", "neutral")

def tokens(left, right):
    # [CLS], then one categorical token per aligned role with role-specific IDs.
    return [0] + [1 + i * 2 + int(a != b) for i, (a, b) in enumerate(
        (norm(left[k]), norm(right[k])) if k != "negative" else (left[k], right[k])
        for k in ("subject", "period", "predicate", "object", "negative"))]

def dot(a, b):
    return sum(x * y for x, y in zip(a, b))

def project(x, w):
    return [dot(x, col) for col in zip(*w)]

def softmax(x):
    peak = max(x)
    out = [math.exp(v - peak) for v in x]
    return [v / sum(out) for v in out]

@lru_cache
def weights():
    return json.loads(Path(__file__).with_name("alignment.json").read_text(encoding="utf-8"))

def infer(premise, hypothesis):
    w = weights()
    x = [w["E"][i] for i in tokens(premise, hypothesis)]
    query = project(x[0], w["Q"])
    a = softmax([dot(query, project(t, w["K"])) / math.sqrt(len(query)) for t in x])
    context = [dot(a, col) for col in zip(*x)]
    h = [u + v for u, v in zip(x[0], project(context, w["V"]))]
    ff = [math.tanh(v) for v in project(h, w["A"])]
    h = [u + v for u, v in zip(h, project(ff, w["B"]))]
    scores = softmax(project(h, w["O"]))
    return {"label": LABELS[scores.index(max(scores))], "model": "alignment-1",
            "scores": dict(zip(LABELS, (round(v, 7) for v in scores)))}
