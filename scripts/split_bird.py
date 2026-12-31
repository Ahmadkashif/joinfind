"""Set half of BIRD's smaller training databases aside. Any that share a table design with a fitting database are left out."""

import hashlib
import json
import sys
from pathlib import Path

from joinfind.schema import from_spider, from_sqlite


def designs(s):
    return {frozenset(c.lower() for c in cols) for cols in s.tables.values() if len(cols) >= 3}


if __name__ == "__main__":
    spider, dev, train = sys.argv[1:]
    here = Path(__file__).parent
    aside = set(json.loads((here / "test_databases.json").read_text()))
    used = set()
    for s in from_spider(spider):
        if s.name not in aside:
            used |= designs(s)
    for f in Path(dev).glob("*.sqlite"):
        used |= designs(from_sqlite(f, values=False))
    fit, test, out = [], [], []
    names = {f.stem: designs(from_sqlite(f, values=False)) for f in sorted(Path(train).glob("*.sqlite"))}
    links = {f.stem: len(from_sqlite(f, values=False).links) for f in sorted(Path(train).glob("*.sqlite"))}
    for n in names:
        if int(hashlib.sha256(n.encode()).hexdigest(), 16) % 2:
            fit.append(n)
            used |= names[n]
    for n in names:
        if n not in fit:
            (out if names[n] & used else test).append(n)
    fit, test = [n for n in fit if links[n]], [n for n in test if links[n]]
    json.dump({"fit": fit, "test": test, "left out": out, "no declared links": [n for n in links if not links[n]]}, open(here / "bird_databases.json", "w"), indent=1)
    print(len(fit), "fit", sum(links[n] for n in fit), "links;", len(test), "test", sum(links[n] for n in test), "links; left out", out)
