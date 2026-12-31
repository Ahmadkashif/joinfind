"""Score every pair of columns, then keep at most one link for each column."""

import json
import math
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .clues import DOUBTS, SAY, SAY_DATA, clues, data_clues, fit_name, home, joined
from .schema import Col, Link

INSIDE = 0.95  # what the simple ways below call "inside"
LEAST = 0.5  # with fewer values than this on the other side, a pair is not considered
SAY_ALL = SAY | SAY_DATA


@dataclass
class Found:
    link: Link  # sure is the model's score. It is a guide, not a measured chance.
    sure: float
    why: list
    against: list
    inside: float | None = None
    also: list = field(default_factory=list)


def load():
    return json.loads((Path(__file__).parent / "data" / "model.json").read_text())


def with_guessed_keys(s):
    """Without a declared key, take the first column that has a different value in every row."""
    keys = dict(s.keys)
    for t, cols in s.tables.items():
        if not keys.get(t):
            good = [c for c in cols if s.unique(Col(t, c)) and s.filled[Col(t, c)] == s.rows[t]]
            named = [c for c in good if joined(c).endswith(("id", "code", "key", "no"))]
            keys[t] = (named or good)[:1]
    out = type(s)(**vars(s))
    out.keys = keys
    return out


def pairs(s):
    """Every pair worth scoring: the link, its clues, and the share of values inside (None without data)."""
    cols = s.cols()
    keyed = {b: b.name in s.keys.get(b.table, []) for b in cols}
    first = {Col(t, next(iter(c))) for t, c in s.tables.items() if c}
    good = [b for b in cols if s.unique(b) and len(s.values[b]) > 1]
    goodset = set(good)
    for a in cols:
        inside, use = {}, []
        empty = a in s.values and not s.values[a]
        for b in cols:
            if a == b or empty or not (keyed[b] or b in first or b in goodset or joined(a.name) == joined(b.name)):
                continue
            if s.values.get(a) and b in s.values and not s.values[b]:
                continue  # a filled column can't point at an empty one
            share = s.inside(a, b)
            if share is None or share >= LEAST:
                inside[b] = share
                use.append(b)
        holding = sum((inside.get(b) or 0) >= INSIDE for b in good)
        # How well each column still in play fits: by name, then as a key, then by being at home in its table.
        fits = {b: (n, keyed[b], home(b)) for b in use if b.table != a.table and (n := fit_name(a, b)) >= 2}
        most = Counter(fits.values())
        for b in use:
            c = clues(s, a, b)
            if fits:
                mine = fits.get(b, (0, False, 0))
                others = most - Counter(f for r, f in fits.items() if r.table == b.table)
                if any(f > mine for f in others):
                    c.add("better rival")
                elif mine in others:
                    c.add("rival")
                elif b in fits:
                    c.add("best fit")
            if c & {"table name", "table plus key"} and "to key" in c:
                c.add("name and key")
            if inside[b] is not None:
                c |= data_clues(s, a, b, inside[b], holding - (b in goodset and inside[b] >= INSIDE))
            yield Link(a, b), c, inside[b]


def chance(model, on):
    x = model["start"] + sum(model["weights"].get(c, 0) for c in on)
    return 1 / (1 + math.exp(-max(-30, min(30, x))))


def choose(scored, floor):
    """Best parent for each column. Two columns never point at each other."""
    best, taken = {}, []
    for row in sorted(scored, key=lambda x: (-x[0], x[1])):
        p, (a, b) = row[:2]
        if p < floor:
            break
        if a in best or best.get(b) == a:
            continue
        best[a] = b
        taken.append(row)
    return taken


def find(s, model=None, floor=None):
    """All proposed links, surest first. A pair with values uses the weights fitted on databases with values."""
    model = model or load()
    if not any(s.rows.values()):  # tables without a single row: only the names can tell
        s = no_values(s)
    s = with_guessed_keys(s)
    scored = []
    for link, c, inside in pairs(s):
        m = model["names" if inside is None else "values"]
        p = chance(m, c)
        if p >= (m["floor"] if floor is None else floor):
            scored.append((p, link, c, inside, m["weights"]))
    out = []
    for p, link, c, inside, w in choose(scored, 0):
        on = sorted((k for k in c if abs(w.get(k, 0)) > 0.2), key=lambda k: -abs(w[k]))
        out.append(Found(link, p, [SAY_ALL[k] for k in on if w[k] > 0 and k not in DOUBTS], [SAY_ALL[k] for k in on if w[k] < 0 and k in DOUBTS], inside,
                         [r[1].parent for r in scored if r[1].child == link.child and r[1] != link][:3]))  # fmt: skip
    return out


def no_values(s):
    out = type(s)(**vars(s))
    out.values, out.rows, out.filled, out.cut = {}, {}, {}, {}
    return out


# The simple ways a person would try first.


def same_name(s):
    """A column named like another table's key."""
    return {Link(a, b) for a in s.cols() for b in s.cols() if a.table != b.table and s.is_key(b) and a.name.lower() == b.name.lower()}


def careful_rule(s):
    """The strongest rule we could write by hand: the name is the key's own name, or table plus key, or it ends
    with the key. Never a bare 'id'. One parent each, and the table the key is named after wins."""
    out = {}
    for b in s.cols():
        if not s.is_key(b):
            continue
        for a in s.cols():
            if a.table == b.table or (n := fit_name(a, b)) < 2:
                continue
            if not (s.is_key(a) and joined(a.name) == joined(b.name) and home(a) >= home(b)):
                out[a] = max(out.get(a, (0, 0, b)), (n, home(b), b))
    return {Link(a, v[2]) for a, v in out.items()}


def checked(s, links):
    """The same links, without those the values speak against."""
    return {k for k in links if (s.inside(*k) is None or s.inside(*k) >= INSIDE) and s.unique(k.parent) is not False}


def values_only(s):
    """Every column whose values all sit in a column without repeats."""
    good = [b for b in s.cols() if s.unique(b)]
    return {Link(a, b) for a in s.cols() if s.values.get(a) for b in good if a.table != b.table and s.inside(a, b) == 1}
