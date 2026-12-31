"""The demo page: a patch bay. Columns on the left, keys on the right, a cable for every link."""

import json
from pathlib import Path

from .find import find
from .schema import read

DATA = Path(__file__).parent / "data"


def run(out):
    s = read(DATA / "clinic")
    found = find(s)
    results = json.loads((DATA / "results.json").read_text())
    live = [{"a": list(f.link.child), "b": list(f.link.parent), "sure": round(min(f.sure, 0.99), 2), "state": "new", "why": f.why[:4], "against": f.against[:3]} for f in found]
    past = [{"a": x[:2], "b": x[2:4], "sure": min(x[4], 0.99), "state": x[5], "why": [], "against": []} for x in results["shown"]["links"]]
    part = {k: {w: {m: v for m, v in r.items() if m != "each"} for w, r in results[k]["ways"].items()} for k in ("spider", "bird", "bird, keys hidden")}
    blob = json.dumps({"live": live, "past": past, "scores": part, "count": results["bird"]["databases"]}, separators=(",", ":")).replace("<", "\\u003c")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text((DATA / "page.html").read_text().replace("/*DATA*/null", blob))
    b = results["bird"]
    say = [f"Read just now: a made-up animal clinic, {len(s.tables)} CSV files that don't say how they connect."]
    say += [f"  {min(f.sure, 0.99):4.0%}  {'.'.join(f.link.child):<20} -> {'.'.join(f.link.parent)}" for f in found]
    say += ["", f"Recorded test on {b['databases']} real databases set aside (not run again here), {b['ways']['joinfind']['declared']} links declared by their authors:"]
    say += [f"  {n:<30}{w['right']:>4} right of {w['proposed']:>3} proposed   F1 {w['f1']:.2f}" for n, w in b["ways"].items()]
    return "\n".join([*say, "", f"Wrote {out}"])
