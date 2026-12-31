"""Score joinfind and the simple ways on databases it was not fitted on. Usage: bench.py tables.json data/bird/train out.json"""

import json
import random
import sys
import time
from pathlib import Path

from joinfind import find
from joinfind.schema import from_spider, from_sqlite

HERE = Path(__file__).parent
SHOWN = "soccer_2016"  # the database drawn on the demo page


def proposed(s):
    return {f.link for f in find.find(s)}


def ways(s):
    """s is the database as the user gives it. The simple ways get the same guessed keys that joinfind uses."""
    k = find.with_guessed_keys(s)
    out = {"joinfind": proposed(s), "careful rule": find.careful_rule(k), "same name": find.same_name(k)}
    if s.values:
        out |= {"joinfind, no values": proposed(find.no_values(k)), "careful rule, values checked": find.checked(k, find.careful_rule(k)), "values only": find.values_only(k)}
    return out


def add(rows):
    h, g, w = (sum(r[i] for r in rows) for i in range(3))
    return {"right": h, "proposed": g, "declared": w, "found": round(h / w, 4), "precision": round(h / max(g, 1), 4), "f1": round(2 * h / (g + w), 4), "all right": sum(r[0] == r[1] == r[2] for r in rows)}


def lead(a, b, n=5000):
    """95% interval of the lead in F1, drawing whole databases again and again."""
    rng, dbs, got = random.Random(0), sorted(a), []
    for _ in range(n):
        pick = [rng.choice(dbs) for _ in dbs]
        got.append(add([a[d] for d in pick])["f1"] - add([b[d] for d in pick])["f1"])
    got.sort()
    return [round(got[int(n * q)], 4) for q in (0.025, 0.975)]


def summary(each, rival):
    out = {w: add(list(rows.values())) | {"each": rows} for w, rows in each.items()}
    return {"databases": len(each["joinfind"]), "ways": out, "lead over": rival, "lead interval": lead(each["joinfind"], each[rival])}


def collect(each, s, got):
    for w, g in got.items():
        each.setdefault(w, {})[s.name] = [len(g & s.links), len(g), len(s.links)]


if __name__ == "__main__":
    spider, train, to = sys.argv[1:]
    aside = set(json.loads((HERE / "test_databases.json").read_text()))
    each, shown = {}, []
    for s in from_spider(spider):
        if s.name in aside and s.links:
            collect(each, s, ways(s))
    out = {"spider": summary(each, "careful rule")}
    each, hidden, review, missed, secs, bands = {}, {}, [], [], {}, {}
    for n in json.loads((HERE / "bird_databases.json").read_text())["test"]:
        t = time.time()
        s = from_sqlite(Path(train) / f"{n}.sqlite")
        got = ways(s)
        secs[n] = round(time.time() - t, 1)
        collect(each, s, got)
        bare = type(s)(**vars(s))
        bare.keys = {t: [] for t in s.tables}
        collect(hidden, s, ways(bare))
        for f in find.find(s):
            band = bands.setdefault("0.9 and up" if f.sure >= 0.9 else "0.7 to 0.9" if f.sure >= 0.7 else "below 0.7", [0, 0])
            band[0] += f.link in s.links
            band[1] += 1
            if n == SHOWN:
                shown.append([*f.link.child, *f.link.parent, round(f.sure, 2), "found" if f.link in s.links else "new"])
            if f.link not in s.links:
                review.append([n, *f.link.child, *f.link.parent, round(f.sure, 2), round(f.inside, 3) if f.inside is not None else None])
        missed += [[n, *a, *b, s.inside(a, b)] for a, b in sorted(s.links - got["joinfind"])]
    rival = "careful rule, values checked"
    out |= {"bird": summary(each, rival), "bird, keys hidden": summary(hidden, rival), "not declared": review, "missed": missed, "seconds": secs, "declared by score": bands,
            "shown": {"name": SHOWN, "links": shown + [[*m[1:5], 0, "missed"] for m in missed if m[0] == SHOWN]}}  # fmt: skip
    Path(to).write_text(json.dumps(out, indent=1) + "\n")
    for part in ("spider", "bird", "bird, keys hidden"):
        print(part, out[part]["databases"], "databases, lead over", out[part]["lead over"], out[part]["lead interval"])
        for n, w in out[part]["ways"].items():
            print("  ", n, {k: v for k, v in w.items() if k != "each"})
