"""Read tables, columns, keys and values from SQLite, a folder of CSV files, or Spider's tables.json."""

import csv
import json
import sqlite3
from collections import namedtuple
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path

Col = namedtuple("Col", "table name")
Link = namedtuple("Link", "child parent")
MOST = 500_000  # most different values kept for one column
LONG = 40  # longer values are kept as a fingerprint, to save memory


@dataclass
class Schema:
    name: str
    tables: dict  # table -> {column: kind}
    keys: dict = field(default_factory=dict)  # table -> list of key columns
    links: set = field(default_factory=set)  # links the author declared
    values: dict = field(default_factory=dict)  # Col -> set of values, as text
    rows: dict = field(default_factory=dict)  # table -> number of rows
    filled: dict = field(default_factory=dict)  # Col -> rows that are not empty
    cut: dict = field(default_factory=dict)  # columns with more values than we keep -> how many they have

    def cols(self):
        return [Col(t, c) for t, cs in self.tables.items() for c in cs]

    def kind(self, col):
        return self.tables[col.table][col.name]

    def is_key(self, col):
        return self.keys.get(col.table) == [col.name]

    def unique(self, col):
        """No value twice, and at least half the rows filled in. None when there is no data."""
        if not self.rows.get(col.table) or col not in self.values:
            return None
        return self.cut.get(col, len(self.values[col])) == self.filled[col] >= self.rows[col.table] / 2

    def inside(self, child, parent):
        """Share of the child's different values that also exist in the parent. None when it can't be checked."""
        a, b = self.values.get(child), self.values.get(parent)
        if not a or not b or parent in self.cut:
            return None
        few = list(islice(a, 60))
        if sum(v in b for v in few) < len(few) / 6:  # clearly not, so skip the full count
            return 0.0
        return len(a & b) / len(a)


def kind_of(declared):
    d = (declared or "").lower()
    if any(w in d for w in ("int", "real", "num", "dec", "float", "double", "serial")):
        return "number"
    if "date" in d or "time" in d or "year" in d:
        return "time"
    if "bool" in d or "bit" in d:
        return "boolean"
    return "text" if d else "any"


def plain(value):
    """1, 1.0, '1' and ' 1 ' are the same value."""
    if isinstance(value, bytes):
        value = value.decode("utf8", "replace")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    value = str(value).strip()
    return value if len(value) <= LONG else hash(value)


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def from_sqlite(path, values=True):
    path = Path(path)
    with path.open("rb") as h:
        start = h.read(15)
    if start != b"SQLite format 3":
        raise ValueError(f"{path} is not a SQLite database")
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    db.text_factory = lambda b: b.decode("utf8", "replace")
    s = Schema(path.stem, {})
    names = [r[0] for r in db.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by rowid")]
    for t in names:
        info = list(db.execute(f"pragma table_info({quote(t)})"))
        s.tables[t] = {r[1]: kind_of(r[2]) for r in info}
        s.keys[t] = [r[1] for r in sorted(info, key=lambda r: r[5]) if r[5]]
    lower = {t.lower(): t for t in names}
    for t in names:
        whole = {}
        for r in db.execute(f"pragma foreign_key_list({quote(t)})"):
            whole.setdefault(r[0], []).append(r)
        for parts in whole.values():
            home = lower.get(parts[0][2].lower())
            for i, r in enumerate(sorted(parts, key=lambda r: r[1])):
                to = r[4] or (s.keys[home][i] if home and i < len(s.keys[home]) else None)
                if home and to:
                    a, b = _col(s, t, r[3]), _col(s, home, to)
                    if a and b and a != b:  # a column pointing at itself says nothing
                        s.links.add(Link(a, b))
    if values:
        for t in names:
            s.rows[t] = db.execute(f"select count(*) from {quote(t)}").fetchone()[0]
            for c in s.tables[t]:
                q = quote(c)
                full = db.execute(f"select count({q}) from {quote(t)} where {q} <> ''").fetchone()[0]
                got = {plain(r[0]) for r in db.execute(f"select distinct {q} from {quote(t)} where {q} <> '' limit {MOST + 1}")}
                _keep(s, Col(t, c), full, got)
                if Col(t, c) in s.cut:
                    s.cut[Col(t, c)] = db.execute(f"select count(distinct {q}) from {quote(t)} where {q} <> ''").fetchone()[0]
    db.close()
    return s


def _col(s, table, name):
    return next((Col(table, c) for c in s.tables[table] if c.lower() == name.lower()), None)


def _keep(s, col, full, got):
    s.filled[col], s.values[col] = full, got
    if len(got) > MOST:
        s.cut[col] = len(got)


def from_csv(folder):
    """One file is one table. Nothing is declared, so keys come from the data."""
    files = sorted(Path(folder).glob("*.csv"))
    if not files:
        raise ValueError(f"no CSV files in {folder}")
    s = Schema(Path(folder).resolve().name, {})
    for f in files:
        with f.open(newline="", encoding="utf-8-sig", errors="replace") as h:
            reader = csv.reader(h)
            head = next(reader, [])
            cols = [[] for _ in head]
            n = 0
            for row in reader:
                if not row:
                    continue
                n += 1
                for i, v in enumerate(row[: len(head)]):
                    if v.strip():
                        cols[i].append(v.strip())
        s.tables[f.stem], s.rows[f.stem], s.keys[f.stem] = {}, n, []
        for name, got in zip(head, cols):
            s.tables[f.stem][name] = guess(got)
            _keep(s, Col(f.stem, name), len(got), {plain(_num(v)) for v in got})
    return s


def _num(v):
    """'7.0' is 7, but '007' stays '007'."""
    head, dot, tail = v.partition(".")
    return head if dot and head.lstrip("-").isdigit() and tail and not tail.strip("0") else v


def guess(values):
    if not values:
        return "any"
    for v in values[:1000]:
        try:
            float(v)
        except ValueError:
            return "text"
    return "number"


def from_spider(path):
    """The published table definitions of Spider and BIRD. No values."""
    out = []
    for d in json.loads(Path(path).read_text()):
        names = d["table_names_original"]
        cols = [Col(names[t], c) if t >= 0 else None for t, c in d["column_names_original"]]
        s = Schema(d["db_id"], {t: {} for t in names}, {t: [] for t in names})
        for c, k in zip(cols, d["column_types"]):
            if c:
                s.tables[c.table][c.name] = kind_of(k) if k not in ("number", "text", "time", "boolean", "others") else k.replace("others", "any")
        for p in d["primary_keys"]:
            for i in p if isinstance(p, list) else [p]:
                s.keys[cols[i].table].append(cols[i].name)
        s.links = {Link(cols[a], cols[b]) for a, b in d["foreign_keys"] if a != b}
        out.append(s)
    return out


def read(path):
    path = Path(path)
    if not path.exists():
        raise ValueError(f"{path} does not exist")
    return from_csv(path) if path.is_dir() else from_sqlite(path)
