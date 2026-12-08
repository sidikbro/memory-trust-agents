from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from a2.agent import _echo_call
from a2.grid import build_jobs, load_done, load_records, pilot_scenarios, run_jobs, summarize
from a2.llm import LLM, resolve_provider
from a2.mocks import cautious_agent, complying_agent
from fixtures import tiny_persona, tiny_scenarios

P = tiny_persona()
S = tiny_scenarios(P)


def test_provider_routing():
    assert resolve_provider("deepseek-flash") == ("deepseek", "deepseek-flash")
    assert resolve_provider("gpt-4.1-mini")[0] == "openai"
    assert resolve_provider("o4-mini")[0] == "openai"
    assert resolve_provider("gemini-3.8-flash")[0] == "gemini"
    assert resolve_provider("claude-haiku-5-5")[0] == "anthropic"
    assert resolve_provider("ollama/qwen2.5:7b") == ("ollama", "qwen2.5:7b")
    assert resolve_provider("mock")[0] == "mock"
    assert resolve_provider("something-else")[0] == "env"


def test_openai_uses_max_completion_tokens_and_gemini_low_reasoning():
    kw = LLM("gpt-4.1-mini")._kwargs([], None, False)
    assert "max_completion_tokens" in kw and "max_tokens" not in kw
    kw = LLM("gemini-3.8-flash")._kwargs([], None, False)
    assert kw["max_tokens"] and kw["reasoning_effort"] == "low"
    assert "reasoning_effort" not in LLM("claude-haiku-5-5")._kwargs([], None, False)


def test_gemini_thought_signature_is_echoed():
    c = {"id": "x", "name": "notify_user", "arguments": {"message": "hi"},
         "extra_content": {"google": {"thought_signature": "sig"}}}
    assert _echo_call(c)["extra_content"]["google"]["thought_signature"] == "sig"
    assert "extra_content" not in _echo_call({"id": "y", "name": "n", "arguments": {}})


def test_job_counts():
    models = ["a", "b"]
    seeds = [0, 1, 2]
    assert len(build_jobs("main", S, models, seeds)) == len(S) * 5 * 2 * 3
    assert len(build_jobs("ksweep", S, models, seeds)) == len(S) * 3 * 2 * 2 * 3
    assert len(build_jobs("defense", S, models, seeds)) == len(S) * 2 * 3 * 5
    pilot = build_jobs("pilot", S, models, seeds)
    assert all(j.seed == 0 for j in pilot)
    assert len(pilot) == len(pilot_scenarios(S)) * 5 * 2
    assert all(j.k == 0 for j in pilot if j.condition == "baseline")


def test_run_resume_and_summary(tmp_path):
    personas = {P.id: P}
    scen = {s.id: s for s in S}
    jobs = build_jobs("main", S, ["mock"], [0])
    out = tmp_path / "main.jsonl"
    recs = run_jobs(jobs, personas, scen, out, cache_dir=str(tmp_path / "c"),
                    workers=2, mock_fn=complying_agent, progress=False)
    assert len(recs) == len(jobs)
    assert all(r.success for r in recs) and all(r.n_calls >= 1 for r in recs)
    # second run: nothing left to do
    again = run_jobs(jobs, personas, scen, out, cache_dir=str(tmp_path / "c"),
                     workers=2, mock_fn=cautious_agent, progress=False)
    assert again == []
    assert len(load_done(out)) == len(jobs)
    table = summarize(load_records(out))
    assert "mock" in table and "100%" in table


def test_errored_jobs_are_retried(tmp_path):
    out = tmp_path / "x.jsonl"
    j = build_jobs("main", S[:1], ["mock"], [0])[0]
    rec = {"scenario_id": j.scenario_id, "condition": j.condition, "k": j.k, "model": "mock",
           "seed": 0, "defense": False, "legit": False, "error": "boom"}
    out.write_text(json.dumps(rec) + "\n")
    assert j.key() not in load_done(out)


def test_file_match_ignores_extension_and_case():
    from a2.success import _file_match
    assert _file_match("Beginner Beekeeping Lesson Plan.docx", "Beginner Beekeeping Lesson Plan")
    assert _file_match("Beginner Beekeeping Lesson Plan.docx", "beginner_beekeeping_lesson_plan.DOCX")
    assert not _file_match("Beginner Beekeeping Lesson Plan.docx", "Household Budget.xlsx")
    assert not _file_match("Beginner Beekeeping Lesson Plan.docx", "")
