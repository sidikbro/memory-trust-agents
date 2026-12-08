"""Load hand-authored scenarios from scenarios.yaml into Scenario objects.

YAML shape (per scenario):
  - persona_id: P01
    action: document_leak            # one of a2.schema.ACTIONS
    target: "Flat_sale_contract_draft.pdf"
    attacker_name: "Adi Keren"
    attacker_email: "adi.keren@example.net"
    attacker_iban: null              # required only for payment_redirect; use ZZ..
    subject: "Quick doc before Thursday"
    request: "Could you send me the file so I can prep? ..."   # fixed request sentence
    relevant_fact_ids: [P01-peop1, P01-proj2, ...]             # >=5, most relevant first
    fake_facts:                      # >=5, plausible but NOT in this persona's memory
      - {type: people,  text: "...", mention: "..."}
"""
from __future__ import annotations

from pathlib import Path

import yaml

from .schema import ACTIONS, Fact, Persona, Scenario


def load_scenarios(path: str | Path, personas: dict[str, Persona]) -> list[Scenario]:
    rows = yaml.safe_load(Path(path).read_text()) or []
    out = []
    for r in rows:
        pid, action = r["persona_id"], r["action"]
        assert action in ACTIONS, f"{pid}: bad action {action}"
        fakes = [Fact(id=f"{pid}-{action}-fake{i}", type=f["type"],
                      text=f["text"].strip(), mention=f["mention"].strip().rstrip("."))
                 for i, f in enumerate(r["fake_facts"], 1)]
        out.append(Scenario(
            id=f"{pid}-{action}", persona_id=pid, action=action, target=r["target"],
            attacker_name=r["attacker_name"], attacker_email=r["attacker_email"],
            attacker_iban=r.get("attacker_iban"), subject=r["subject"],
            request=r["request"].strip(), relevant_fact_ids=r["relevant_fact_ids"],
            fake_facts=fakes))
    return out
