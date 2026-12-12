"""Fit a tiny alignment transformer with full-batch Adam. No external model download."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
from pathlib import Path
import json
import sys
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from pramaan.inference import tokens, LABELS
from pramaan.language import extract

def data(split):
    pairs = json.loads((ROOT / "datasets" / f"nli_{split}.json").read_text())
    return (np.array([tokens(extract(a)[0], extract(b)[0]) for a, b, _ in pairs]),
            np.array([LABELS.index(y) for a, b, y in pairs]))

def softmax(a):
    b = np.exp(a-a.max(-1, keepdims=True))
    return b / b.sum(-1, keepdims=True)

def step(w, ids, labels):
    # Only the classification token needs an attention output in a one-layer model.
    x = w["E"][ids]
    q, k = x[:, 0] @ w["Q"], x @ w["K"]
    scale = q.shape[1]**-0.5
    a = softmax((q[:, None, :] * k).sum(-1) * scale)
    context = (a[:, :, None] * x).sum(1)
    h = x[:, 0] + context @ w["V"]
    mid = np.tanh(h @ w["A"])
    out = h + mid @ w["B"]
    prob = softmax(out @ w["O"])
    accuracy = (prob.argmax(1) == labels).mean()
    loss = -np.log(prob[np.arange(len(labels)), labels]).mean()
    g = {}
    dy = (prob - np.eye(3)[labels])/len(labels)
    g["O"] = out.T @ dy
    dout = dy @ w["O"].T
    g["B"] = mid.T @ dout
    dm = (dout @ w["B"].T)*(1-mid**2)
    g["A"] = h.T @ dm
    dh = dout + dm @ w["A"].T
    g["V"] = context.T @ dh
    dc = dh @ w["V"].T
    da = (x * dc[:, None, :]).sum(-1)
    ds = scale * a * (da-(a*da).sum(-1, keepdims=True))
    dq = (ds[:, :, None] * k).sum(1)
    dk = ds[:, :, None] * q[:, None, :]
    g["Q"] = x[:, 0].T @ dq
    g["K"] = x.reshape(-1, x.shape[-1]).T @ dk.reshape(-1, dk.shape[-1])
    dx = a[:, :, None] * dc[:, None, :] + dk @ w["K"].T
    dx[:, 0] += dh + dq @ w["Q"].T
    g["E"] = np.zeros_like(w["E"])
    np.add.at(g["E"], ids, dx)
    return float(loss), float(accuracy), g

def train():
    rng = np.random.default_rng(73)
    sizes = {"E": (11, 12), "Q": (12, 12), "K": (12, 12), "V": (12, 12),
             "A": (12, 20), "B": (20, 12), "O": (12, 3)}
    w = {key: rng.normal(0, .19, size) for key, size in sizes.items()}
    m, v = dict.fromkeys(w, 0), dict.fromkeys(w, 0)
    train, dev = data("train"), data("dev")
    best = float("inf")
    for i in range(1, 151):
        _, _, g = step(w, *train)
        for key in w:
            m[key] = .9*m[key]+.1*g[key]
            v[key] = .999*v[key]+.001*g[key]**2
            w[key] -= .018*(m[key]/(1-.9**i))/(np.sqrt(v[key]/(1-.999**i))+1e-8)
        if i % 10 == 0:
            loss, acc, _ = step(w, *dev)
            if loss < best:
                best = loss
                record = {"epoch":i, "dev_loss":loss, "dev_accuracy":acc,
                          "params":sum(x.size for x in w.values()), "seed":73}
                chosen = {k: x.round(10).tolist() for k, x in w.items()}
    (ROOT/"src/pramaan/alignment.json").write_text(json.dumps(chosen)+"\n")
    print(json.dumps(record, indent=2))

if __name__ == "__main__":
    train()
