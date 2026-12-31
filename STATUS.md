# Status

**State:** done.

**Tests:** `uv run pytest` from a clean copy: 14 passed, 1 skipped. The skipped test repeats the Spider run: `SPIDER=<tables.json> uv run pytest` gives 15 passed.

**Demo:** `uv run joinfind demo`, offline, under a second, writes `demo/index.html`.

| Criterion | Evidence |
|---|---|
| 1. Reads SQLite and CSV, read-only, with reasons | `test_command_line`, `test_reading_never_changes_the_file`, `test_strange_names_and_declared_links` |
| 2. Values count both ways | `test_values_overrule_a_perfect_name`, `test_small_numbers_that_fit_by_chance_are_not_linked` |
| 3. Works without declared keys | `test_clinic_links_are_all_found_from_csv_files`, "keys hidden" in `results.json` |
| 4. Measured on unseen real databases | `scripts/bench.py`, `test_no_database_is_on_both_sides` |
| 5. Honest comparison | `test_readme_numbers_come_from_the_recorded_run`, the "fair warning" on the page |
| 6. JSON and SQL | `test_command_line`, `test_sql_can_be_run` |
| 7. Self-contained, labelled page | `test_demo_page_stands_alone`, page viewed at 1100 and 500 pixels wide |

**Known gaps**

- The lead over a careful hand-written rule is 0.73 against 0.69 (F1), 95% interval -0.02 to 0.17. It is clear only when no keys are declared: 0.74 against 0.67.
- On names alone there is no gain over that rule.
- The test databases were scored three times, after a fault with empty tables and one self-pointing link. The README says so.
- Columns whose name says nothing about the other table are missed.
