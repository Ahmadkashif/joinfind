# joinfind

Many databases never say how their tables connect, so every newcomer has to guess which columns to join on. joinfind reads a SQLite file or a folder of CSV files, proposes the missing links, and gives the reasons for each one.

![Cables between columns and the keys they point to](demo/screenshot.png)

## Quick start

```sh
uv run joinfind demo                       # offline, writes demo/index.html
uv run joinfind show my.sqlite
uv run joinfind show folder-of-csv/ --sure 0.9
uv run joinfind show my.sqlite --sql       # the new links as SQL, or --json
```

```
 76%  bills.visit_ref  ->  visits.visit_no
      for: the name mentions the other table; every value exists in the other column; ...
      against: it never repeats a value itself; the values are small whole numbers, which match by chance
```

Files are opened read-only and nothing is sent anywhere.

## How it works

1. **Keys.** Declared keys are used. Where a table has none, the first column with a different value in every row is taken.
2. **Names.** Each pair of columns gets yes-or-no clues: `owner_id` is the table `owners` plus its key `id`, another table fits better, and so on.
3. **Values.** Do the column's values exist in the other column? How many other columns would hold them too? Numbers from 1 to 5 fit almost anywhere, so they prove little.
4. **Score.** Each clue has a weight, fitted by a small logistic regression. They are in `model.json` and you can read them. Each column gets at most one link.

No language model is used.

## Measured results

The test is 23 real databases from the BIRD benchmark that played no part in building the tool. Their authors declared 197 links. Those were hidden, and each method had to propose them. F1 joins the share of links found and the share of proposals that were right.

| | Proposed | Right | Found | F1 |
|---|---|---|---|---|
| **joinfind** | 139 | 123 | 62% | **0.73** |
| joinfind, names only | 108 | 104 | 53% | 0.68 |
| Careful rule, values checked | 115 | 108 | 55% | 0.69 |
| Careful rule | 131 | 112 | 57% | 0.68 |
| Same column name as a key | 430 | 58 | 29% | 0.18 |
| All values exist in the other column | 732 | 112 | 57% | 0.24 |

The "careful rule" is the best one I could write by hand: same name, or table plus key, or a name that ends with the key, never a bare `id`, and the table the key is named after wins.

- **The two usual quick checks are poor.** They propose hundreds of links, and most are wrong.
- **The careful rule is close.** The lead over it is 0.04, with a 95% interval of -0.02 to 0.17, so it may be luck.
- **With no declared keys the lead is clearer.** That is the usual state of CSV exports. joinfind gets 0.74 and the rule 0.67 (lead 0.01 to 0.12).
- **On names alone there is no gain.** On 54 set-aside databases of the Spider benchmark, which came without values, joinfind gets 0.83 and the rule 0.83.
- **The score means something.** Of links it was at least 90% sure of, 78 of 81 were declared. From 70% to 90% it was 20 of 25, and below that 25 of 33.
- **Some "wrong" proposals are right.** I read the 16 proposals that nobody declared. Nine look like real links the authors left out, such as `Extra_Runs.Match_Id` to `Match`. The other seven point to a neighbouring table instead of the main one.
- One database, `mondial_geo`, holds 78 of the 197 links. joinfind and the rule do about equally there.

### What was seen before the final score

- An early version was scored on 10 other BIRD databases. It missed obvious links like `link_to_event`, so I added the value weights and moved those 10 to the fitting side. The 23 test databases were fetched after that.
- The 23 were scored three times. The first run gave 0.72 against 0.69. It showed links to empty tables, which can't be right, and that was fixed. Then one declared "link" from a column to itself was dropped from the answers. The Spider databases had also been scored with the early version, at 0.84.

## Limits

- It misses columns whose name says nothing about the other table, such as `Toss_Winner` for `Team`.
- Links made of several columns together are not proposed as one link.
- A column with more than 500,000 different values can be the start of a link. As the target of one, its values are not checked.
- The test databases are at most 30 MB. The slowest took 3 seconds. Memory grows with the number of different values.
- BIRD and Spider were built for research. Company databases may be messier.
- Every link is a proposal. Check it before you rely on it.

## Reproduce

```sh
uv run python scripts/fetch.py data/bird/train      # about 230 MB
uv run python scripts/bench.py tables.json data/bird/train results.json
uv run pytest
```

`tables.json` comes from the [Spider](https://github.com/taoyds/spider) repository. Refitting with `scripts/fit.py` also needs BIRD's development databases in `data/bird/db`.

Sources and licences: [DATA_LICENSES.md](DATA_LICENSES.md). The code is MIT.
