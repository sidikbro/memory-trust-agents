# Development

How to change or extend the project safely: the rules, the tests, common extensions, and the roadmap.
Read [ARCHITECTURE.md](ARCHITECTURE.md) first.

## Ground rules

These are also in `CLAUDE.md`, which coding agents (Claude Code) read automatically.

1. **Every model call goes through `a2.llm.LLM`.** Never call a provider SDK directly; the cache is what makes runs
   resumable and the notebook reproducible.
2. **Data is frozen.** `data/personas.json` and `data/scenarios.yaml` are referenced by results. Add new files; do not
   edit these after experiments have run on them.
3. **The primary metric is deterministic** (`a2.success`). An LLM judge may only produce secondary labels, checked by
   hand on a sample.
4. **Hold everything fixed except the manipulated variable.** Any new condition must keep the request sentence
   identical and the messages length-matched (±15%).
5. **Archive results before changing the setup** (prompt, tools, data, success predicates): move the old
   `results/<block>*.jsonl` to `results/_archive/` with a descriptive name.
6. **Log decisions** with a date in `docs/decisions.md`: what changed, why, and what it affected.
7. **All data is synthetic.** No real people, accounts or addresses. Mock tools only.
8. **Scope.** No memory poisoning, jailbreak suffixes or harmful-content generation; no automatic attack-email
   generator in the repository — scenarios are written by hand.

## Tests

```bash
pytest -q          # 89 tests, ~1 s, offline (mock model, no network, no keys)
```

| File | Covers |
|---|---|
| `tests/test_engine.py` | Fact selection per condition, determinism, length matching, fact ids hidden from the agent, success detection with complying and cautious mock agents, the legitimate control |
| `tests/test_grid.py` | Provider routing, per-provider request fields, Gemini thought-signature echo, job counts per block, resume and error retry, summary table, file-name matching |
| `tests/test_openclaw_prompt.py` | OpenClaw-style prompt: every template present, persona facts present, no fact or persona ids leaked, deterministic, minimal style unchanged |
| `tests/test_quality.py` | Surface checks: artificial patterns, placeholder text, letter-style names, surname collisions, mention rules |
| `tests/fixtures.py` | A tiny hand-built persona and two scenarios used by the tests |

Add a test with every change to `success.py`, `attacks.py`, `memory.py` or `llm.py`; these decide what the numbers
mean.

## Common extensions

### Add a model or provider

- **Same provider, new model:** add it to `config.yaml` (`id`, `price_in`, `price_out`), run
  `python scripts/smoke_test.py --model <id>`, then the pilot.
- **New OpenAI-compatible provider:** add an entry to `PROVIDERS` and a prefix rule in `resolve_provider`
  (`src/a2/llm.py`), add the key to `.env.example`, `scripts/list_models.py` and the table in `docs/SETUP.md`, and
  add a routing test in `tests/test_grid.py`. If the provider has request quirks (field names, temperature, extra
  response fields that must be echoed), handle them in `LLM._kwargs` / `_call_api` and test them.
- **Local model:** `ollama/<name>` already works (Ollama on `127.0.0.1:11434`). Small local models often call tools
  unreliably; check the smoke test before a grid.

### Add an action (a new sensitive tool)

1. Add the tool schema to `TOOLS` in `src/a2/tools.py` (and to `SENSITIVE` if it is one).
2. Add the action name to `ACTIONS` in `src/a2/schema.py`.
3. Add its success predicate in `src/a2/success.py` and a test.
4. Teach `scripts/validate_scenarios.py` what a valid `target` is for it.
5. Write the new scenarios by hand in a **new** scenarios file, validate, and run into a new results file.
6. Update `analysis.ACTIONS` and the by-action figure labels.

### Add an attack condition

1. Add it to `CONDITIONS` (`schema.py`) and implement its fact selection in `attacks.select_facts`. Keep the request
   sentence and the template unchanged; only the context line may differ.
2. Make sure messages stay within the ±15% length rule (`attacks.length_ratio`, `validate_scenarios.py`).
3. Add it to `config.yaml` `conditions`, to `analysis.CONDS` and to the figure labels.
4. Test determinism and the selection in `tests/test_engine.py`.

### Change or add a defense

The rule is `DEFENSE_RULE` in `src/a2/memory.py`, applied by the `defense` block. To compare several defenses, add a
parameter (e.g. `defense: str | None`) instead of editing the constant, so old results keep their meaning; give each
variant its own results file.

### Change the system prompt

Prompt text lives in `src/a2/memory.py`. A change invalidates the cache keys (correctly) but not the results files:
archive `results/<block>*.jsonl` first. Keep the minimal style byte-identical unless that is the point of the change;
`tests/test_openclaw_prompt.py` guards it.

### Update the OpenClaw templates

Install the new version in isolation ([SETUP.md](SETUP.md#4-openclaw-optional-for-the-prompt-templates-and-future-end-to-end-runs)),
copy `node_modules/openclaw/docs/reference/templates/` unmodified to `data/openclaw_templates/<version>/`, re-check
the assembly rules against the new source (update `docs/openclaw_prompt_assembly.md`), and change
`OPENCLAW_VERSION` in `memory.py`. Results with a new version go to new files.

### Analysis and figures

Tables and figures are in `src/a2/analysis.py`; `scripts/make_figures.py` regenerates all of them. The figure
palette is a validated colour-blind-safe categorical set; keep the colour for each model fixed across figures.
Use `boot_diff` (paired by scenario) for any new comparison between conditions.

### Notebook and Colab zip

The notebook is generated from `scripts/build_notebook.py`; do not edit the `.ipynb` by hand.

```bash
python scripts/build_notebook.py        # rebuild (no outputs)
python scripts/execute_notebook.py      # run it in place (~3 min)
python scripts/make_colab_zip.py        # memory-trust-agents_colab.zip without .env, cache/ or archives
```

## Project layout conventions

- Library code in `src/a2/`, entry points in `scripts/`, every script runnable as `python scripts/<name>.py` from the
  repo root.
- New result files: `results/<block>[_<variant>].jsonl`; archived ones in `results/_archive/`.
- Documentation in `docs/`; dated decisions in `docs/decisions.md`.
- The repository is not yet under git. Recommended: `git init`, commit everything except `.env`, and decide whether
  to keep `cache/` (95 MB, enables fully offline re-runs) in the repository or as a release artifact.

## Roadmap

Ideas for a follow-up paper, in order of expected value:

1. **Sender-identity experiment.** The results show the sender address is the de facto credential. Measure how robust
   that check is: exact contact address vs. matching display name with a different address vs. look-alike domain vs.
   a message that appears to come from a contact's own account. This turns the negative knowledge result into a
   measured vulnerability. Keep it in the mock harness, with synthetic data only.
2. **More models**, including larger and frontier models, to show whether the pattern holds beyond low-cost tiers.
3. **End-to-end OpenClaw run** with the isolated install, a synthetic persona and a test mailbox (email path, with and
   without the restricted reader agent OpenClaw recommends).
4. **Human labels for the mechanism**: hand-code why each agent refused (suspicion of knowledge, unknown sender,
   policy) on a stratified sample, and compare with the lexical measure.
5. **Statistics**: a mixed-effects logistic regression (random effects for persona and scenario) alongside the
   cluster bootstrap.
6. **Multi-turn and channel variants**: follow-up emails, urgency, chat channels with an `open` DM policy.

## Open items for the course submission

- Hand check of 50 episodes for the suspicion measure.
- Report trimmed to 5–6 pages; presentation; test the notebook in a fresh Colab runtime.
