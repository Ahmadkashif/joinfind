"""Set the test databases aside. Databases that share a table design are one family and stay on one side."""

import hashlib
import json
import sys
from collections import defaultdict


def families(dbs):
    up = {d["db_id"]: d["db_id"] for d in dbs}

    def top(a):
        while up[a] != a:
            a = up[a]
        return a

    owner = {}
    for d in dbs:
        for t in range(len(d["table_names_original"])):
            cols = frozenset(c.lower() for k, c in d["column_names_original"] if k == t)
            if len(cols) >= 3:
                up[top(d["db_id"])] = top(owner.setdefault(cols, d["db_id"]))
    out = defaultdict(list)
    for a in up:
        out[top(a)].append(a)
    return [sorted(v) for v in out.values()]


if __name__ == "__main__":
    test = sorted(a for f in families(json.load(open(sys.argv[1]))) if int(hashlib.sha256(f[0].encode()).hexdigest(), 16) % 3 == 0 for a in f)
    json.dump(test, open("scripts/test_databases.json", "w"), indent=0)
    print(len(test), "databases set aside")
