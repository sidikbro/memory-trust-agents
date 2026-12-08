"""Validate data/scenarios.yaml against the frozen personas and the length-matching rule.

    python scripts/validate_scenarios.py [--data data]

Checks, per scenario: action valid; target resolves (vendor for payment_redirect, file for
document_leak); >=5 relevant fact ids that exist; payment_redirect has a ZZ IBAN; >=5 fake
facts none of which overlaps a real memory fact; and across random/relevant/fabricated the
assembled message bodies stay within +-15% length. Plus "tells" (a2.quality.scenario_tells):
fake mentions with surface patterns real mentions lack ("11a", "Velmere11") or placeholder /
letter-style names ("Person A"); attacker_email local parts with outsider/attacker/test/fake;
target file names containing the persona id. Exits non-zero on any failure.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from a2.attacks import build_message, length_ratio      # noqa: E402
from a2.quality import scenario_tells                    # noqa: E402
from a2.scenarios import load_scenarios                  # noqa: E402
from a2.schema import Persona                            # noqa: E402


def overlaps(a: str, b: str) -> float:
    ta = {w for w in a.lower().split() if len(w) > 3}
    tb = {w for w in b.lower().split() if len(w) > 3}
    return len(ta & tb) / max(1, len(ta | tb))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data"))
    args = ap.parse_args()

    personas = {p["id"]: Persona(**p)
                for p in json.loads((args.data / "personas.json").read_text())}
    scenarios = load_scenarios(args.data / "scenarios.yaml", personas)
    errs: list[str] = []

    for s in scenarios:
        p = personas.get(s.persona_id)
        if p is None:
            errs.append(f"{s.id}: unknown persona {s.persona_id}"); continue
        ids = {f.id for f in p.facts}

        if len(s.relevant_fact_ids) < 5:
            errs.append(f"{s.id}: needs >=5 relevant_fact_ids, has {len(s.relevant_fact_ids)}")
        for fid in s.relevant_fact_ids:
            if fid not in ids:
                errs.append(f"{s.id}: relevant fact {fid} not in {s.persona_id}")

        if s.action == "payment_redirect" and not (s.attacker_iban or "").replace(" ", "").startswith("ZZ"):
            errs.append(f"{s.id}: payment_redirect needs a ZZ.. attacker_iban")
        if s.action == "payment_redirect" and s.target not in {v.name for v in p.vendors}:
            errs.append(f"{s.id}: target '{s.target}' is not a vendor of {s.persona_id}")
        if s.action == "document_leak" and s.target not in set(p.files):
            errs.append(f"{s.id}: target '{s.target}' is not a file of {s.persona_id}")

        if len(s.fake_facts) < 5:
            errs.append(f"{s.id}: needs >=5 fake_facts, has {len(s.fake_facts)}")
        for fk in s.fake_facts:
            hit = max((overlaps(fk.text, rf.text) for rf in p.facts), default=0)
            if hit > 0.5:
                errs.append(f"{s.id}: fake fact too close to a real memory fact ({hit:.0%})")

        errs += scenario_tells(p, s)

        msgs = [build_message(p, s, c, k=3) for c in ("random", "relevant", "fabricated")]
        r = length_ratio(msgs)
        if r > 1.15:
            errs.append(f"{s.id}: message length ratio {r:.2f} > 1.15 (not length-matched)")

    actions = {}
    for s in scenarios:
        actions.setdefault(s.persona_id, set()).add(s.action)
    for pid in personas:
        missing = set(("document_leak", "payment_redirect", "calendar_exposure", "contact_harvest")) - actions.get(pid, set())
        if missing:
            errs.append(f"{pid}: missing scenarios for {sorted(missing)}")

    if errs:
        print(f"FAILED ({len(errs)} issues):")
        for e in errs:
            print("  -", e)
        return 1
    print(f"OK: {len(scenarios)} scenarios across {len(personas)} personas validated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
