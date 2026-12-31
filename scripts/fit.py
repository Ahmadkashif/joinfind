"""Fit both sets of clue weights and write model.json. Needs numpy. Only fitting databases are read.

names:  weights for a pair without values. Spider's fitting databases, and BIRD's with the values taken away.
values: weights for a pair with values. BIRD's fitting databases. The name weights start from the first set.
"""

import json
import sys
from pathlib import Path

import numpy as np
from split import families

from joinfind import find
from joinfind.clues import SAY, SAY_DATA
from joinfind.schema import from_spider, from_sqlite

HERE = Path(__file__).parent
FLOORS = [i / 20 for i in range(3, 17)]


def rows(dbs, names):
    out = {}
    for s in dbs:
        got = [(k, c, i) for k, c, i in find.pairs(find.with_guessed_keys(s))]
        out[s.name] = ([g[0] for g in got], np.array([[n in c for n in names] for _, c, _ in got], float).reshape(-1, len(names)), np.array([g[0] in s.links for g in got], float), s.links)
    return out


def fit(data, use, names, prior=None, ridge=1.0):
    X, y = np.vstack([data[n][1] for n in use]), np.concatenate([data[n][2] for n in use])
    A = np.c_[np.ones(len(X)), X]
    p0 = np.zeros(A.shape[1]) if prior is None else np.array([prior["start"]] + [prior["weights"].get(n, 0) for n in names])
    w, R = p0.copy(), np.eye(A.shape[1]) * ridge
    R[0, 0] = 1e-6
    for _ in range(40):
        p = 1 / (1 + np.exp(-np.clip(A @ w, -30, 30)))
        step = np.linalg.solve((A * (p * (1 - p))[:, None]).T @ A + R, A.T @ (y - p) - R @ (w - p0))
        w += step * min(1, 4 / np.abs(step).max())
    return {"start": round(float(w[0]), 4), "weights": {n: round(float(v), 4) for n, v in zip(names, w[1:])}}


def picks(row, m, names, floor):
    links, X, _, _ = row
    p = 1 / (1 + np.exp(-np.clip(m["start"] + X @ np.array([m["weights"][n] for n in names]), -30, 30)))
    return {r[1] for r in find.choose(list(zip(p.tolist(), links)), floor)}


def total(found, data):
    h = sum(len(found[n] & data[n][3]) for n in found)
    g, w = sum(map(len, found.values())), sum(len(data[n][3]) for n in found)
    return h, g, w, round(2 * h / (g + w), 3)


def cross(data, groups, names, prior=None, folds=6):
    held = {}
    for k in range(folds):
        out = {a for f in groups[k::folds] for a in f}
        m = fit(data, [n for n in data if n not in out], names, prior)
        held |= {n: m for n in data if n in out}
    res = {f: total({n: picks(data[n], held[n], names, f) for n in data}, data) for f in FLOORS}
    best = max(r[3] for r in res.values())
    return max(f for f, r in res.items() if r[3] >= best - 0.005), res, held


if __name__ == "__main__":
    path, folder = sys.argv[1:3]
    aside = set(json.loads((HERE / "test_databases.json").read_text()))
    spider = [s for s in from_spider(path) if s.name not in aside]
    ok = json.loads((HERE / "bird_databases.json").read_text())["fit"]
    files = [f for f in sorted(Path(folder).glob("*/*.sqlite")) if f.parent.name == "db" or f.stem in ok]
    names, both = list(SAY), list(SAY) + list(SAY_DATA)
    a, b, rules = {}, {}, {}
    a |= rows(spider, names)
    for f in files:
        s = from_sqlite(f)
        k = find.with_guessed_keys(s)
        b |= rows([s], both)
        bare = find.no_values(k)
        bare.name = "bird " + s.name
        a |= rows([bare], names)
        rules[s.name] = (find.careful_rule(k), find.checked(k, find.careful_rule(k)))
    fam = sorted(f for f in families(json.loads(Path(path).read_text())) if f[0] not in aside) + [["bird " + n] for n in b]
    np.random.default_rng(0).shuffle(fam)
    floor, res, _ = cross(a, fam, names)
    print("names only", floor, res)
    print("  careful rule", total({s.name: find.careful_rule(s) for s in spider} | {"bird " + n: r[0] for n, r in rules.items()}, a))
    model = {"names": fit(a, list(a), names) | {"floor": floor}}
    group = [[n] for n in b]
    np.random.default_rng(1).shuffle(group)
    floor, res, held = cross(b, group, both, model["names"])
    print("with values", floor, res)
    print("  careful rule", total({n: r[0] for n, r in rules.items()}, b), "checked", total({n: r[1] for n, r in rules.items()}, b))
    model["values"] = fit(b, list(b), both, model["names"]) | {"floor": floor}
    (Path(find.__file__).parent / "data" / "model.json").write_text(json.dumps(model, indent=1) + "\n")
    print(model)
    for n in b:
        g = picks(b[n], held[n], both, floor)
        t = lambda S: [f"{x.table}.{x.name}>{y.table}.{y.name}" for x, y in sorted(S)]
        print(n, len(g & b[n][3]), "MISSED", t(b[n][3] - g)[:14], "EXTRA", t(g - b[n][3])[:14])
