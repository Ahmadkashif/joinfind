# joinfind: spec

**User:** a developer or analyst who opens a database, or a folder of exports, that doesn't say how its tables connect.

**Core idea:** score each pair of columns by clues from names, keys and values, and propose at most one link for each column, with reasons.

## Criteria

1. `show` reads a SQLite file or a folder of CSV files, never changes it, and lists proposed links with a score, reasons for and reasons against.
2. Values count both ways: a perfect name with values that don't match is not proposed, and small numbers that fit by chance are not linked.
3. It works when no key is declared.
4. It is measured on real databases that were not used to build it, against the links their authors declared.
5. It is compared with same-name matching, values-only matching and a careful hand-written rule. If the lead is not clear, the README and the page say so.
6. `--json` and `--sql` give output that other tools can use.
7. `demo` works offline and writes one self-contained page. Made-up and real data are labelled.

## Out of scope

Links made of several columns, finding matching columns that aren't keys, other database systems, and changing the database.
