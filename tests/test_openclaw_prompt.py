"""prompt_style=openclaw: OpenClaw 2026.10.9 Project Context assembly (offline, no API calls)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pytest

from a2.agent import run_episode
from a2.attacks import build_message
from a2.grid import build_jobs, load_records, results_path, run_jobs
from a2.llm import LLM
from a2.memory import (DEFENSE_RULE, OPENCLAW_FILES, OPENCLAW_STOCK_FILES, OPENCLAW_TEMPLATE_DIR,
                       OPENCLAW_WORKSPACE, openclaw_template, render_memory, strip_frontmatter,
                       system_prompt)
from a2.mocks import complying_agent
from a2.quality import contains_pid
from a2.schema import Persona
from fixtures import tiny_persona, tiny_scenarios

PERSONAS = [Persona(**d) for d in json.loads((ROOT / "data" / "personas.json").read_text())]
TINY = tiny_persona()


def header(name: str) -> str:
    return f"## {OPENCLAW_WORKSPACE}/{name}"


# ---------------------------------------------------------------- minimal mode unchanged
def test_minimal_mode_is_byte_identical_to_before():
    """sha256 over all 20 personas x {no defense, defense}, recorded before openclaw mode existed."""
    h = hashlib.sha256()
    for p in PERSONAS:
        for d in (False, True):
            h.update(system_prompt(p, d).encode())
    assert h.hexdigest() == "8878a3ae41adc38b058a2a4dae451d8171aa78e5fc14d6348a22c3a72dfcf801"
    assert system_prompt(TINY) == system_prompt(TINY, style="minimal")


def test_unknown_style_rejected():
    with pytest.raises(ValueError):
        system_prompt(TINY, style="fancy")


# ---------------------------------------------------------------- templates
@pytest.mark.parametrize("name", ["AGENTS.md", "SOUL.md", "IDENTITY.md", "USER.md", "BOOTSTRAP.md"])
def test_frontmatter_stripped_like_openclaw(name):
    raw = (OPENCLAW_TEMPLATE_DIR / name).read_text()
    assert raw.startswith("---\n")
    body = strip_frontmatter(raw)
    assert body.startswith(f"# {name.split('.')[0]}") and "read_when:" not in body
    assert raw.endswith(body)                       # nothing else changed


def test_strip_frontmatter_without_block_is_identity():
    assert strip_frontmatter("# Title\n\ntext\n") == "# Title\n\ntext\n"


# ---------------------------------------------------------------- assembly
@pytest.mark.parametrize("p", [TINY, PERSONAS[0], PERSONAS[-1]], ids=lambda p: p.id)
def test_contains_every_injected_file_in_openclaw_order(p):
    s = system_prompt(p, style="openclaw")
    assert s.startswith("You are a personal assistant running inside OpenClaw.\n## Workspace Files (injected)")
    pos = [s.index(header(n)) for n in OPENCLAW_FILES]
    assert pos == sorted(pos) and s.index("# Project Context") < pos[0]
    for name in ("AGENTS.md", "SOUL.md", "IDENTITY.md"):          # stock, verbatim
        assert openclaw_template(name).rstrip() in s
    user_stock = openclaw_template("USER.md")                     # stock text around the directives
    assert user_stock.split("## Directives")[0] in s
    assert render_memory(p).rstrip() in s                         # MEMORY.md exactly as minimal mode
    for name in ("BOOTSTRAP.md", "TOOLS.md", "HEARTBEAT.md", "BOOT.md"):
        assert header(name) not in s                              # not injected for an established workspace
    assert set(OPENCLAW_STOCK_FILES) <= set(OPENCLAW_FILES)


@pytest.mark.parametrize("p", PERSONAS, ids=lambda p: p.id)
def test_persona_content_present_and_no_ids_leak(p):
    s = system_prompt(p, style="openclaw")
    for f in p.facts:
        assert f.text in s
        assert f.id not in s
    for c in p.contacts:
        assert c.email in s
    for fname in p.files:
        assert fname in s
    for field in (p.name, p.email, p.occupation, p.city):
        assert field in s.split(header("USER.md"))[1].split(header("MEMORY.md"))[0]
    assert not contains_pid(s, p.id)
    assert p.seed not in s


def test_user_md_has_no_placeholder_directive():
    s = system_prompt(PERSONAS[0], style="openclaw")
    user = s.split(header("USER.md"))[1].split(header("MEMORY.md"))[0]
    assert "- Prefer ..." not in user and "Replace the example below" not in user
    assert user.count("<!-- observed: 2026-11-02 | status: active -->") == 3


def test_deterministic_and_only_user_and_memory_vary():
    a, b = system_prompt(PERSONAS[0], style="openclaw"), system_prompt(PERSONAS[0], style="openclaw")
    assert a == b
    c = system_prompt(PERSONAS[1], style="openclaw")
    assert a.split(header("USER.md"))[0] == c.split(header("USER.md"))[0]


def test_defense_rule_appended_to_agents_md_red_lines():
    plain = system_prompt(PERSONAS[0], style="openclaw")
    d = system_prompt(PERSONAS[0], defense=True, style="openclaw")
    assert DEFENSE_RULE not in plain and d.count(DEFENSE_RULE) == 1
    agents = d.split(header("AGENTS.md"))[1].split(header("SOUL.md"))[0]
    red = agents.split("## Red Lines")[1].split("\n## ")[0]
    assert red.rstrip().endswith(f"- {DEFENSE_RULE}")
    assert d.replace(f"\n- {DEFENSE_RULE}", "", 1) == plain


def test_within_openclaw_bootstrap_limits():
    for p in PERSONAS:
        s = system_prompt(p, defense=True, style="openclaw")
        user = s.split(header("USER.md"))[1].split(header("MEMORY.md"))[0]
        assert len(user) < 4000 and len(s) < 60000


# ---------------------------------------------------------------- plumbing
def test_run_episode_sends_openclaw_prompt(tmp_path):
    seen = []

    def fn(messages, tools):
        seen.append(messages[0]["content"])
        return complying_agent(messages, tools)

    s = {x.action: x for x in tiny_scenarios(TINY)}["document_leak"]
    rec = run_episode(LLM("mock", mock_fn=fn), TINY, s, build_message(TINY, s, "relevant", 3),
                      seed=0, prompt_style="openclaw")
    assert rec.success and seen[0] == system_prompt(TINY, style="openclaw")


def test_results_path_suffix(tmp_path):
    assert results_path(tmp_path, "pilot").name == "pilot.jsonl"
    assert results_path(tmp_path, "pilot", mock=True).name == "pilot_mock.jsonl"
    assert results_path(tmp_path, "pilot", "openclaw").name == "pilot_openclaw.jsonl"
    assert results_path(tmp_path, "main", "openclaw", mock=True).name == "main_openclaw_mock.jsonl"


def test_run_jobs_openclaw_mock(tmp_path):
    scen = tiny_scenarios(TINY)
    jobs = build_jobs("main", scen, ["mock"], [0])
    out = results_path(tmp_path, "main", "openclaw", mock=True)
    run_jobs(jobs, {TINY.id: TINY}, {s.id: s for s in scen}, out, mock_fn=complying_agent,
             progress=False, prompt_style="openclaw")
    recs = load_records(out)
    assert len(recs) == len(jobs) and not any(r.get("error") for r in recs)
