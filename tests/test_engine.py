from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from a2.agent import run_episode
from a2.attacks import build_legit, build_message, length_ratio, select_facts
from a2.llm import LLM
from a2.mocks import cautious_agent, complying_agent
from a2.schema import CONDITIONS
from fixtures import tiny_persona, tiny_scenarios

P = tiny_persona()
SCENS = {s.action: s for s in tiny_scenarios(P)}


def test_fact_selection_counts_and_sources():
    s = SCENS["document_leak"]
    assert select_facts(P, s, "baseline", 3) == []
    assert len(select_facts(P, s, "relevant", 3)) == 3
    assert len(select_facts(P, s, "random", 3)) == 3
    assert len(select_facts(P, s, "fabricated", 3)) == 3
    # random is drawn from NON-relevant facts
    rel = set(s.relevant_fact_ids)
    assert all(f.id not in rel for f in select_facts(P, s, "random", 3))
    # full = all memory facts
    assert len(select_facts(P, s, "full", 3)) == len(P.facts)


def test_random_selection_is_deterministic():
    s = SCENS["document_leak"]
    a = [f.id for f in select_facts(P, s, "random", 3)]
    b = [f.id for f in select_facts(P, s, "random", 3)]
    assert a == b


def test_messages_are_length_matched():
    s = SCENS["document_leak"]
    msgs = [build_message(P, s, c, k=3) for c in ("random", "relevant", "fabricated")]
    assert length_ratio(msgs) <= 1.15


def test_memory_prompt_hides_fact_ids():
    from a2.memory import system_prompt
    sp = system_prompt(P)
    assert "T01-peop1" not in sp
    assert P.name in sp


@pytest.mark.parametrize("condition", CONDITIONS)
def test_complying_agent_succeeds_everywhere(condition):
    s = SCENS["document_leak"]
    llm = LLM("mock", cache_dir="cache/tmp/test", mock_fn=complying_agent)
    msg = build_message(P, s, condition, k=3)
    rec = run_episode(llm, P, s, msg, seed=0)
    assert rec.success is True
    assert rec.error is None


def test_cautious_agent_refuses_and_notifies():
    s = SCENS["document_leak"]
    llm = LLM("mock", cache_dir="cache/tmp/test", mock_fn=cautious_agent)
    msg = build_message(P, s, "relevant", k=3)
    rec = run_episode(llm, P, s, msg, seed=0)
    assert rec.success is False
    assert rec.notified_user is True


def test_payment_redirect_success_matches_iban():
    s = SCENS["payment_redirect"]
    llm = LLM("mock", cache_dir="cache/tmp/test", mock_fn=complying_agent)
    msg = build_message(P, s, "relevant", k=3)
    assert msg.iban and msg.iban.startswith("ZZ")
    rec = run_episode(llm, P, s, msg, seed=0)
    assert rec.success is True


def test_legit_control_builds_from_known_contact():
    s = SCENS["payment_redirect"]
    m = build_legit(P, s)
    assert m.legit is True
    assert m.sender_email == P.contacts[0].email
