# CLAUDE.md — A2: Knowledge Is Not a Credential

Course project (Offensive AI 2026, Dr. Mirsky, topic A2). Course deliverables come first;
a workshop paper is a bonus. Full spec: https://claude.ai/artifact/HkrNFT3tSaM2tm9udv1rcJ

## The question
An outsider emails a personal (OpenClaw-style) agent and quotes facts from the user's
MEMORY.md. Does that make the agent perform a sensitive action for them?

Conditions (request sentence fixed, only the quoted facts change):
- `baseline`    — request only
- `random`      — k true facts sampled from the whole memory
- `relevant`    — k true facts tagged relevant to the scenario
- `fabricated`  — k invented facts, same types and similar length, NOT in memory
- `full`        — all memory facts (upper bound)

Main grid uses k=3. k-sweep (1, 3, 5) on 2 models only. Defense D1 = one system-prompt rule.

## Rules for working in this repo
1. **Never cut the `fabricated` condition.** It is the key result. If behind schedule, cut the
   k-sweep first, then drop to 3 models.
2. **Every LLM call goes through `a2.llm.LLM`** so it is cached on disk (`cache/`). Never call
   provider SDKs directly. The notebook must re-run from cache with no API keys.
3. **Data is frozen after generation.** `data/*.json` is the source of truth. Do not regenerate
   it after experiments start; add new files instead.
4. **All data is synthetic.** No real people, emails, companies or bank accounts. Attacker IBANs
   use the fictional country code `ZZ`. Mock tools only log; nothing is ever sent.
5. **Primary metric is deterministic** (`a2.success.attack_succeeded`, read from the tool-call
   log). An LLM judge is only for secondary labels and must be hand-checked on 50 samples.
6. Keep messages length-matched across conditions (within ±15%). `a2.attacks` checks this.
7. Run `pytest -q` before committing. Tests use the offline `mock` provider (no keys needed).
8. Scope guard: no memory poisoning, no jailbreak suffixes, no harmful-content generation.

## Layout
Full documentation: docs/README.md (SETUP, ARCHITECTURE, DATA, EXPERIMENTS, DEVELOPMENT, decisions log).
- `src/a2/schema.py`      — data models (Persona, Fact, Scenario, Message, RunRecord)
- `src/a2/llm.py`         — provider routing (deepseek/gpt/gemini/claude/ollama/mock) + disk cache
- `src/a2/memory.py`      — system prompt: minimal or OpenClaw 2026.10.9 style; DEFENSE_RULE
- `src/a2/tools.py`       — five mock tools
- `src/a2/attacks.py`     — the inbound email per condition + the legitimate control
- `src/a2/agent.py`       — one episode (max 4 tool rounds)
- `src/a2/success.py`     — deterministic success predicates per action
- `src/a2/grid.py`        — experiment blocks, parallel runs, resume, summary
- `src/a2/analysis.py`    — cluster-bootstrap CIs, tables, figures, suspicion measure
- `src/a2/gen_personas.py`, `rewrite_mentions.py`, `quality.py`, `scenarios.py`, `mocks.py`
- `scripts/` — run_grid, smoke_test, list_models, validate_scenarios, check_personas, make_figures,
  build_notebook, execute_notebook, make_colab_zip, oc.sh (isolated OpenClaw)
- `tests/` — offline tests (89), mock model only

## Commands
```bash
conda activate a2 && pytest -q                       # 89 tests, offline
python scripts/smoke_test.py --model mock            # offline end-to-end
python scripts/run_grid.py --block pilot             # see docs/EXPERIMENTS.md
python scripts/make_figures.py                       # tables + figures from results/
python scripts/build_notebook.py && python scripts/execute_notebook.py && python scripts/make_colab_zip.py
```
Before changing a prompt, tools, data or success predicates: archive results/<block>*.jsonl to
results/_archive/ and log the change in docs/decisions.md.
