"""Make the made-up animal clinic in src/joinfind/data/clinic. Everything in it is invented."""

import csv
import random
from pathlib import Path

OUT = Path(__file__).parent.parent / "src" / "joinfind" / "data" / "clinic"


def write(name, head, rows):
    with (OUT / f"{name}.csv").open("w", newline="") as h:
        csv.writer(h, lineterminator="\n").writerows([head, *rows])


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    r = random.Random(4)
    town = ["Alder", "Birch", "Cedar", "Dell", "Elm"]
    owners = [[1000 + i, f"Owner {i}", r.choice(town)] for i in range(80)]
    vets = [[f"V{i:02}", f"Vet {i}", r.randint(1, 4)] for i in range(1, 9)]
    kinds = [["CAT", "Cat"], ["DOG", "Dog"], ["RAB", "Rabbit"], ["PAR", "Parrot"], ["TOR", "Tortoise"]]
    pets = [[i + 1, f"Pet {i + 1}", r.choice(kinds)[0], r.choice(owners)[0]] for i in range(120)]
    visits = [[5000 + i, r.randint(1, 120), r.choice(vets)[0], r.randint(1, 6), f"2026-{r.randint(1, 12):02}-{r.randint(1, 28):02}"] for i in range(400)]
    bills = [[90000 + i, v[0], r.choice([20, 35, 50, 80]), r.randint(1, 5)] for i, v in enumerate(r.sample(visits, 260))]
    rooms = [[i, f"Room {i}", r.randint(1, 3)] for i in range(1, 7)]
    write("owners", ["id", "full_name", "town"], owners)
    write("vets", ["vet_code", "full_name", "grade"], vets)
    write("species", ["code", "label"], kinds)
    write("pets", ["id", "name", "species", "owner_id"], pets)
    write("visits", ["visit_no", "pet_id", "seen_by_vet", "room", "day"], visits)
    write("bills", ["bill_no", "visit_ref", "amount", "stars"], bills)
    write("rooms", ["room_no", "label", "floor"], rooms)
