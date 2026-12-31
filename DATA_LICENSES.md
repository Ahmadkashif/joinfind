# Data sources

No database and no row of real data is in this repo. All were fetched on 2026-12-31 with a generic client name.

## BIRD

- Page: https://bird-bench.github.io/ . Paper: Li and others, "Can LLM Already Serve as A Database Interface?", 2023.
- Licence, quoted from that page: "we now modify the license of our data to CC BY-SA 4.0", https://creativecommons.org/licenses/by-sa/4.0/
- Development databases (11): the official archive, https://bird-bench.oss-cn-beijing.aliyuncs.com/dev.zip , 346 MB, fetched once.
- Training databases of up to 30 MB: the official archive is several gigabytes, so single files came from a public copy, https://huggingface.co/datasets/premai-io/birdbench , one at a time.
- Used for: fitting the weights (development databases and 17 training databases) and testing (23 other training databases).

## Spider

- Page: https://yale-lily.github.io/spider . Paper: Yu and others, "Spider: A Large-Scale Human-Labeled Dataset", 2018.
- Licence, quoted from that page: "distributed under the CC BY-SA 4.0 license"
- Fetched: `tables.json` (table and column names, keys and links; no values) from https://github.com/taoyds/spider
- Used for: fitting (112 databases) and testing (54 others).

## What is in this repo

- `src/joinfind/data/model.json`: fitted weights.
- `src/joinfind/data/results.json` and the demo page: scores, plus the names of some BIRD tables and columns, among them those of `soccer_2016`. These names come from BIRD, were selected and marked as found or missed by this project, and stay under CC BY-SA 4.0.
- `scripts/*.json`: names of the databases on each side of the test.

## Made-up data

The animal clinic in `src/joinfind/data/clinic` is invented, by `scripts/make_example.py`.
