"""Download BIRD's training databases of up to 30 MB each, one at a time, from a public copy that serves them singly.

The official download (https://bird-bench.github.io/) is one archive of several gigabytes. Usage: fetch.py data/bird/train
"""

import json
import sys
import time
import urllib.request
from pathlib import Path

REPO = "https://huggingface.co/{}datasets/premai-io/birdbench/"
BIGGEST = 30_000_000


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "data-check/1.0"}), timeout=60).read()


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for f in json.loads(get(REPO.format("api/") + "tree/main?recursive=true&limit=1000")):
        p = f["path"]
        if p.startswith("train/") and p.endswith(".sqlite") and f["size"] <= BIGGEST:
            to = out / Path(p).name
            if not to.exists():
                to.write_bytes(get(REPO.format("") + "resolve/main/" + p))
                print(to.name, flush=True)
