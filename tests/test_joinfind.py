import csv
import json
import os
import re
import sqlite3
from pathlib import Path

import pytest

from joinfind import find
from joinfind.cli import main
from joinfind.schema import Col, Link, from_csv, from_spider, from_sqlite

ROOT = Path(__file__).parent.parent
CLINIC = ROOT / "src" / "joinfind" / "data" / "clinic"


def db(path, script):
    c = sqlite3.connect(path)
    c.executescript(script)
    c.commit()
    c.close()
    return path


def link(a, b):
    return Link(Col(*a.split(".")), Col(*b.split(".")))


def got(s):
    return {f.link for f in find.find(s)}


def fill(c, table, rows):
    return "".join(f"insert into {table} values ({', '.join(map(repr, r))});" for r in rows)


def test_clinic_links_are_all_found_from_csv_files():
    assert got(from_csv(CLINIC)) == {
        link("pets.owner_id", "owners.id"), link("pets.species", "species.code"), link("visits.pet_id", "pets.id"),
        link("visits.seen_by_vet", "vets.vet_code"), link("visits.room", "rooms.room_no"), link("bills.visit_ref", "visits.visit_no"),
    }  # fmt: skip


def test_small_numbers_that_fit_by_chance_are_not_linked():
    """stars, floor and grade hold 1 to 5, which all exist in pets.id and rooms.room_no."""
    s = from_csv(CLINIC)
    assert s.inside(Col("bills", "stars"), Col("pets", "id")) == 1
    assert not {f.link.child.name for f in find.find(s)} & {"stars", "floor", "grade", "amount"}


def test_values_overrule_a_perfect_name(tmp_path):
    base = "create table customer (id integer primary key, name text); create table orders (id integer primary key, customer_id integer);"
    people = [(i, f"n{i}") for i in range(1, 60)]
    fits = db(tmp_path / "a.sqlite", base + fill(0, "customer", people) + fill(0, "orders", [(i, i % 50 + 1) for i in range(200)]))
    clash = db(tmp_path / "b.sqlite", base + fill(0, "customer", people) + fill(0, "orders", [(i, 70000 + i) for i in range(200)]))
    want = link("orders.customer_id", "customer.id")
    assert want in got(from_sqlite(fits))
    assert want not in got(from_sqlite(clash))
    assert want in got(from_sqlite(clash, values=False))


def test_an_empty_table_is_no_target_for_filled_columns(tmp_path):
    p = db(tmp_path / "a.sqlite", "create table mountain (name text primary key); create table city (name text primary key, mountain text);" + fill(0, "city", [(f"c{i}", f"m{i}") for i in range(30)]))
    assert got(from_sqlite(p)) == set()


def test_no_tables_and_no_rows(tmp_path):
    assert got(from_sqlite(db(tmp_path / "a.sqlite", "create table a (id integer primary key); drop table a;"))) == set()
    p = db(tmp_path / "b.sqlite", "create table bank (bank_id integer primary key); create table loan (loan_id integer primary key, bank_id integer);")
    assert got(from_sqlite(p)) == {link("loan.bank_id", "bank.bank_id")}


def test_one_parent_each_and_no_loops():
    for s in (from_csv(CLINIC),):
        links = [f.link for f in find.find(s, floor=0)]
        assert len({k.child for k in links}) == len(links)
        assert not {(b, a) for a, b in links} & set(links)


def test_strange_names_and_declared_links(tmp_path):
    p = db(tmp_path / "a.sqlite", """create table "my ""big"" team" ("team id" integer primary key, t text);
        create table "order" (id integer primary key, "team id" integer references "my ""big"" team", me integer references "order"(me));
        insert into "my ""big"" team" values (7, 'x'), (8, 'y'), (9, 'z'); insert into "order" values (1, 7, 1), (2, 8, 1), (3, 7, 2);""")  # fmt: skip
    s = from_sqlite(p)
    want = Link(Col("order", "team id"), Col('my "big" team', "team id"))
    assert s.links == {want}  # the implied key is followed, and a column pointing at itself is ignored
    assert want in got(s)


def test_reading_never_changes_the_file(tmp_path):
    p = db(tmp_path / "a.sqlite", "create table a (id integer primary key); insert into a values (1);")
    before = p.read_bytes()
    main(["show", str(p)])
    assert p.read_bytes() == before and sorted(x.name for x in tmp_path.iterdir()) == ["a.sqlite"]


def test_csv_values_are_compared_as_people_write_them(tmp_path):
    def write(n, rows):
        with (tmp_path / n).open("w", newline="") as h:
            csv.writer(h).writerows(rows)

    write("shop.csv", [["shop_id", "x"]] + [[i, "a"] for i in range(100, 130)])
    write("sale.csv", [["sale_id", "shop_id"]] + [[i, f"{100 + i % 30}.0"] for i in range(90)])
    write("zip.csv", [["zip"], ["007"], ["7"]])
    s = from_csv(tmp_path)
    assert link("sale.shop_id", "shop.shop_id") in got(s)
    assert s.values[Col("zip", "zip")] == {"007", "7"}


def test_command_line(tmp_path, capsys):
    assert main(["show", str(CLINIC)]) == 0
    text = capsys.readouterr().out
    assert "visits.room  ->  rooms.room_no" in text and "against:" in text and "proposals" in text
    assert main(["show", str(CLINIC), "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["links"]) == 6
    assert main(["show", str(CLINIC), "--sure", "0.9"]) == 0
    assert "visit_ref" not in capsys.readouterr().out
    for bad in ([str(tmp_path / "none")], [str(ROOT / "README.md")], [str(tmp_path)], [str(CLINIC), "--sure", "7"]):
        assert main(["show", *bad]) == 2
        assert capsys.readouterr().err.startswith("joinfind: ")


def test_sql_can_be_run(capsys):
    main(["show", str(CLINIC), "--sql"])
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 6 and lines[0].startswith('ALTER TABLE "') and "REFERENCES" in lines[0]


def test_demo_page_stands_alone(tmp_path, capsys):
    assert main(["demo", "--out", str(tmp_path / "x" / "index.html")]) == 0
    page = (tmp_path / "x" / "index.html").read_text()
    assert "/*DATA*/null" not in page and "made-up" in page
    assert not re.search(r'(src|href)=|@import|url\(', page)


def test_readme_numbers_come_from_the_recorded_run():
    r = json.loads((ROOT / "src" / "joinfind" / "data" / "results.json").read_text())
    readme = (ROOT / "README.md").read_text()
    for part in ("bird", "bird, keys hidden", "spider"):
        for w, v in r[part]["ways"].items():
            assert v["f1"] == round(2 * v["right"] / (v["proposed"] + v["declared"]), 4)
        assert f"{r[part]['ways']['joinfind']['f1']:.2f}" in readme
    for w in r["bird"]["ways"].values():
        assert f"| {w['proposed']} | {w['right']} |" in readme
    lo, hi = r["bird"]["lead interval"]
    assert f"{lo:.2f} to {hi:.2f}" in readme


def test_no_database_is_on_both_sides():
    b = json.loads((ROOT / "scripts" / "bird_databases.json").read_text())
    tested = set(json.loads((ROOT / "src" / "joinfind" / "data" / "results.json").read_text())["bird"]["ways"]["joinfind"]["each"])
    assert tested == set(b["test"]) and not tested & set(b["fit"])


@pytest.mark.skipif(not os.environ.get("SPIDER"), reason="set SPIDER to Spider's tables.json to repeat the real test")
def test_spider_result_repeats():
    aside = set(json.loads((ROOT / "scripts" / "test_databases.json").read_text()))
    right = sum(len(got(s) & s.links) for s in from_spider(os.environ["SPIDER"]) if s.name in aside)
    r = json.loads((ROOT / "src" / "joinfind" / "data" / "results.json").read_text())
    assert right == r["spider"]["ways"]["joinfind"]["right"]
