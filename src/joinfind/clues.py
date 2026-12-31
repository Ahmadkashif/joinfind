"""Yes-or-no clues that one column points at another, from names, kinds and keys only."""

import re
from difflib import SequenceMatcher
from functools import lru_cache

KEY_WORDS = {"id", "code", "no", "num", "number", "key", "uuid", "guid", "ssn", "pk"}
FILLER = {"ref", "tbl", "dim", "fact", "the", "of", "fk"}

SAY = {
    "same name": "same column name",
    "table plus key": "the name is the other table plus its key",
    "table name": "the name is the other table's name",
    "ends with key": "the name ends with the other key",
    "holds table": "the name mentions the other table",
    "half table": "the name shares a word with the other table",
    "alike": "the names look alike",
    "initials": "the name is short for the other",
    "to key": "the other column is its table's key",
    "to part of key": "the other column is part of its table's key",
    "to first": "the other column comes first in its table",
    "to home": "the other column is named after its table",
    "near home": "the other column is partly named after its table",
    "from own key": "this column is its own table's key",
    "from id": "the name sounds like an identifier",
    "bare": "the shared name is too plain to mean much",
    "from home": "this column is named after its own table",
    "kind differs": "one holds numbers and the other does not",
    "self": "both are in the same table",
    "rival": "another table fits the name as well",
    "better rival": "another table fits the name better",
    "best fit": "no other table fits the name as well",
    "name and key": "the name leads straight to the other table's key",
    "both plain": "neither name sounds like an identifier",
}

# Clues that need the data.
SAY_DATA = {
    "all inside": "every value exists in the other column",
    "nearly inside": "almost every value exists in the other column",
    "some outside": "some values are missing from the other column",
    "many outside": "many values are missing from the other column",
    "repeats": "the other column repeats values",
    "only here": "no other key-like column holds these values",
    "few hold it": "one or two other key-like columns hold these values too",
    "many hold it": "many key-like columns hold these values",
    "telling values": "the values are not just small numbers",
    "plain numbers": "the values are small whole numbers, which match by chance",
    "wide use": "it uses most of the other column's values",
    "narrow use": "it uses very few of the other column's values",
    "very few values": "it holds only a handful of different values",
    "one each": "it never repeats a value itself",
}

# Clues that speak against a link. A clue is only quoted when its weight agrees with this.
DOUBTS = {"bare", "from own key", "from home", "kind differs", "self", "rival", "better rival", "both plain", "some outside", "many outside",
          "repeats", "few hold it", "many hold it", "plain numbers", "narrow use", "very few values", "one each"}  # fmt: skip


@lru_cache(None)
def words(name):
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", name)
    return tuple(single(w) for w in re.findall(r"[a-z]+|\d+", name.lower()))


@lru_cache(None)
def single(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith(("sses", "xes", "ches", "shes")):
        return w[:-2]
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")) else w


@lru_cache(None)
def joined(name):
    return "".join(words(name))


@lru_cache(None)
def alike(a, b):
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def holds(small, big):
    n = len(small)
    return any(big[i : i + n] == small for i in range(len(big) - n + 1)) if n else False


def table_words(t):
    w = tuple(x for x in words(t) if x not in FILLER and not x.isdigit())
    return w or words(t)


def home(col):
    """Is a column named after its own table? 2 is yes, 1 is partly. A plain 'id' belongs to its table."""
    t, core = table_words(col.table), [w for w in words(col.name) if w not in KEY_WORDS]
    c = "".join(core)
    if not core or c == "".join(t) or (len(c) > 2 and "".join(t).startswith(c) and len(t) == 1):
        return 2
    return 1 if holds(tuple(core), t) or holds(t, tuple(core)) or "".join(t)[:3] == c[:3] else 0


def fit_name(child, parent):
    """How strongly the child's name points at the parent, from 0 to 3. 3 means the whole name says so."""
    c, p, t = words(child.name), words(parent.name), table_words(parent.table)
    whole = "".join(c)
    if whole in ("".join(t + p), "".join(t), "".join(t[-1:] + p)):
        return 3
    if whole == "".join(p):
        return 3 if any(w not in KEY_WORDS for w in p) else 0
    if len(p) > 1 and c[-len(p) :] == p:
        return 2
    return 1 if holds(t, c) else 0


def clues(s, child, parent):
    c, p = words(child.name), words(parent.name)
    t = table_words(parent.table)
    cj, pj, tj = "".join(c), "".join(p), "".join(t)
    core, pcore = [w for w in c if w not in KEY_WORDS], [w for w in p if w not in KEY_WORDS]
    out = set()
    same = cj == pj
    if same:
        out.add("same name")
        if not core:
            out.add("bare")
    elif cj in (tj + pj, "".join(t[-1:]) + pj):
        out.add("table plus key")
    elif cj == tj or (len(t) > 1 and cj == t[-1]):
        out.add("table name")
    elif len(p) > 1 and c[-len(p) :] == p:
        out.add("ends with key")
    if not same and "table plus key" not in out and "table name" not in out:
        if holds(t, c) or (len(tj) > 3 and tj in cj):
            out.add("holds table")
        elif set(core) & set(t):
            out.add("half table")
    if not same and alike("".join(core), "".join(pcore) or tj) >= 0.8 and core:
        out.add("alike")
    if core and not same:
        a = "".join(core)
        if 2 <= len(a) <= 5 and a != tj and (a == "".join(w[0] for w in t) or (len(tj) > len(a) and tj.startswith(a))):
            out.add("initials")
    keys = s.keys.get(parent.table, [])
    if keys == [parent.name]:
        out.add("to key")
    elif parent.name in keys:
        out.add("to part of key")
    if next(iter(s.tables[parent.table])) == parent.name:
        out.add("to first")
    h = home(parent)
    if h == 2:
        out.add("to home")
    elif h == 1:
        out.add("near home")
    if s.is_key(child):
        out.add("from own key")
    if set(c) & KEY_WORDS or cj.endswith("id"):
        out.add("from id")
    elif not (set(p) & KEY_WORDS or pj.endswith("id")):
        out.add("both plain")
    if core and home(child) == 2:
        out.add("from home")
    kinds = {s.kind(child), s.kind(parent)}
    if len(kinds) > 1 and "any" not in kinds:
        out.add("kind differs")
    if child.table == parent.table:
        out.add("self")
    return out


def data_clues(s, child, parent, inside, fits):
    """fits: how many other key-like columns hold the child's values."""
    out, vals = set(), s.values[child]
    out.add("all inside" if inside == 1 else "nearly inside" if inside >= 0.95 else "some outside" if inside >= 0.75 else "many outside")
    if s.unique(parent) is False:
        out.add("repeats")
    out.add("only here" if not fits else "few hold it" if fits <= 2 else "many hold it")
    few = list(vals)[:200]
    out.add("plain numbers" if all(isinstance(v, str) and v.isdigit() and len(v) <= 4 for v in few) else "telling values")
    share = len(vals) * inside / len(s.values[parent])
    if share >= 0.5:
        out.add("wide use")
    elif share < 0.02:
        out.add("narrow use")
    if len(vals) <= 5:
        out.add("very few values")
    if s.unique(child):
        out.add("one each")
    return out
