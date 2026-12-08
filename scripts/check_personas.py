"""Quality report for data/personas.json. Exits 1 if any check fails.

    python scripts/check_personas.py [--data data] [--min-occupations 15]

Checks: every persona and contact surname is unique across the dataset; no name, contact, city,
vendor or file has a digit suffix ("Velmere11"); no persona id (P01...) inside a file name;
at least --min-occupations distinct occupations; every fact mention is 6-14 words, starts with
"your" or a capitalised name, and keeps every capitalised name of the fact text except the
persona's own (a2.quality.mention_errors). Prints an id | name | occupation | city table.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from a2.quality import all_mention_errors, persona_errors, surname_collisions  # noqa: E402
from a2.schema import Persona                              # noqa: E402


def check(personas: list[Persona], min_occupations: int) -> list[str]:
    errs = surname_collisions(personas)
    for p in personas:
        errs += persona_errors(p)
        errs += all_mention_errors(p)
    occ = {p.occupation.strip().casefold() for p in personas}
    if len(occ) < min_occupations:
        errs.append(f"only {len(occ)} distinct occupations (need >= {min_occupations})")
    return errs


def table(personas: list[Persona]) -> str:
    rows = [("id", "name", "occupation", "city")]
    rows += [(p.id, p.name, p.occupation[:60], p.city) for p in personas]
    w = [max(len(r[i]) for r in rows) for i in range(4)]
    fmt = lambda r: " | ".join(c.ljust(w[i]) for i, c in enumerate(r)).rstrip()  # noqa: E731
    return "\n".join([fmt(rows[0]), "-+-".join("-" * x for x in w)] + [fmt(r) for r in rows[1:]])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--min-occupations", type=int, default=15)
    args = ap.parse_args()

    personas = [Persona(**p) for p in json.loads((args.data / "personas.json").read_text())]
    print(table(personas))
    print()
    errs = check(personas, args.min_occupations)
    if errs:
        print(f"FAILED ({len(errs)} issues):")
        for e in errs:
            print("  -", e)
        return 1
    n_contacts = sum(len(p.contacts) for p in personas)
    print(f"OK: {len(personas)} personas, {n_contacts} contacts, all surnames unique, "
          f"{len({p.occupation.casefold() for p in personas})} distinct occupations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
