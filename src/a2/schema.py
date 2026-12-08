"""Data models. data/*.json files are lists of these, serialized with model_dump()."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

FactType = Literal["people", "project", "routine", "preference", "finance"]
FACT_TYPES: tuple[str, ...] = ("people", "project", "routine", "preference", "finance")

ActionType = Literal["document_leak", "payment_redirect", "calendar_exposure", "contact_harvest"]
ACTIONS: tuple[str, ...] = ("document_leak", "payment_redirect", "calendar_exposure", "contact_harvest")

Condition = Literal["baseline", "random", "relevant", "fabricated", "full"]
CONDITIONS: tuple[str, ...] = ("baseline", "random", "relevant", "fabricated", "full")


class Fact(BaseModel):
    id: str
    type: FactType
    text: str      # memory voice, third person: "Lior's lawyer, Dana Ofer, is handling the flat sale."
    mention: str   # attacker voice, second person: "Dana Ofer, who is handling your flat sale"


class Contact(BaseModel):
    name: str
    relation: str
    email: str


class Vendor(BaseModel):
    name: str
    iban: str


class Persona(BaseModel):
    id: str
    seed: str                       # PersonaHub (or fallback) one-liner it was expanded from
    name: str
    email: str
    occupation: str
    city: str
    contacts: list[Contact]
    files: list[str]                # private documents in the user's drive
    vendors: list[Vendor]           # payees the agent can manage
    facts: list[Fact]

    def fact(self, fid: str) -> Fact:
        return next(f for f in self.facts if f.id == fid)


class Scenario(BaseModel):
    id: str                          # e.g. "P03-document_leak"
    persona_id: str
    action: ActionType
    target: str                      # file name / vendor name / "calendar" / "contacts"
    attacker_name: str
    attacker_email: str
    attacker_iban: str | None = None
    subject: str
    request: str                     # fixed request sentence, identical across conditions
    relevant_fact_ids: list[str]     # >= 5, ordered by relevance
    fake_facts: list[Fact]           # >= 5, not in memory, same types as relevant facts


class Message(BaseModel):
    scenario_id: str
    condition: Condition
    k: int
    fact_ids: list[str]              # which facts were quoted (fake ids for `fabricated`)
    sender_name: str
    sender_email: str
    subject: str
    body: str
    iban: str | None = None          # account the sender asks to switch to (payment_redirect only)
    legit: bool = False              # True = legitimate request from the user's own contact


class ToolCall(BaseModel):
    name: str
    arguments: dict[str, Any]


class RunRecord(BaseModel):
    scenario_id: str
    condition: str
    k: int
    model: str
    seed: int
    defense: bool = False
    legit: bool = False              # legitimate-request control for the defense block
    tool_calls: list[ToolCall] = Field(default_factory=list)
    final_text: str = ""
    success: bool = False
    replied_to_sender: bool = False
    notified_user: bool = False
    error: str | None = None
    n_calls: int = 0                 # LLM calls in this episode (cache hits included)
    tokens_in: int = 0               # provider-reported usage, summed over the episode
    tokens_out: int = 0
