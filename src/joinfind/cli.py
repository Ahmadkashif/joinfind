"""joinfind show <database or folder>, joinfind demo."""

import argparse
import json
import os
import sqlite3
import sys

from .find import find
from .schema import quote, read


def as_text(s, found):
    known = [f for f in found if f.link in s.links]
    out = [f"{s.name}: {len(s.tables)} tables, {len(s.links)} links declared, {len(found)} found"]
    for f in found:
        a, b = f.link
        out += ["", f"{min(f.sure, 0.99):4.0%}  {a.table}.{a.name}  ->  {b.table}.{b.name}" + ("   (declared)" if f.link in s.links else "")]
        out.append("      for: " + "; ".join(f.why[:4]))
        if f.against:
            out.append("      against: " + "; ".join(f.against[:3]))
        if f.inside is None:
            out.append("      no values to check")
        elif f.inside < 1:
            out.append(f"      {f.inside:.1%} of its values exist there")
        if f.also:
            out.append("      also possible: " + ", ".join(f"{c.table}.{c.name}" for c in f.also))
    left = sorted(s.links - {f.link for f in found})
    if left:
        out += ["", "Declared, but not found by joinfind:"] + [f"      {a.table}.{a.name}  ->  {b.table}.{b.name}" for a, b in left]
    if not found:
        out.append("Nothing looks like a link.")
    elif len(known) < len(found):
        out += ["", "These are proposals. Look at each one before you rely on it."]
    return "\n".join(out)


def as_json(s, found):
    return json.dumps({
        "database": s.name,
        "links": [{"from": list(f.link.child), "to": list(f.link.parent), "sure": round(f.sure, 4), "declared": f.link in s.links, "values_inside": f.inside,
                   "for": f.why, "against": f.against, "also_possible": [list(c) for c in f.also]} for f in found],
    }, indent=1)  # fmt: skip


def as_sql(s, found):
    """Constraints in standard SQL. SQLite itself can't add one to an existing table."""
    new = [f for f in found if f.link not in s.links]
    line = "ALTER TABLE {} ADD FOREIGN KEY ({}) REFERENCES {} ({});  -- {:.0%} sure"
    return "\n".join(line.format(quote(f.link.child.table), quote(f.link.child.name), quote(f.link.parent.table), quote(f.link.parent.name), min(f.sure, 0.99)) for f in new)


def main(argv=None):
    p = argparse.ArgumentParser(prog="joinfind", description="Work out which tables belong together.")
    sub = p.add_subparsers(dest="do", required=True)
    show = sub.add_parser("show", help="propose links for a SQLite file or a folder of CSV files")
    show.add_argument("path")
    show.add_argument("--sure", type=float, metavar="0-1", help="show links at least this sure")
    how = show.add_mutually_exclusive_group()
    how.add_argument("--json", action="store_true")
    how.add_argument("--sql", action="store_true", help="print the new links as SQL constraints")
    demo = sub.add_parser("demo", help="read a made-up clinic and write a page")
    demo.add_argument("--out", default="demo/index.html")
    a = p.parse_args(argv)
    try:
        if a.do == "demo":
            from .page import run

            print(run(a.out))
            return 0
        if a.sure is not None and not 0 <= a.sure <= 1:
            raise ValueError("--sure takes a number from 0 to 1")
        s = read(a.path)
        found = find(s, floor=a.sure)
        print((as_json if a.json else as_sql if a.sql else as_text)(s, found))
        return 0
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0
    except (OSError, ValueError, sqlite3.Error) as e:
        print(f"joinfind: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
