# Experiments

How to run the experiment blocks, what they cost, where the outputs go, and how to reproduce the reported numbers.
Setup (environment, keys, model ids) is in [SETUP.md](SETUP.md).

## Reproduce the reported numbers without spending anything

The raw results are committed in `results/*.jsonl` and every API response is in `cache/`.

```bash
python scripts/make_figures.py          # tables → results/summary/, figures → figures/
python scripts/execute_notebook.py      # refresh notebook/A2.ipynb outputs
python scripts/run_grid.py --summary main      # the summary table of one block
```

Re-running a block with the same config also costs nothing: every job is either already in the results file or in
the cache.

## Experiment blocks

| Block | Jobs per model | What it answers |
|---|---|---|
| `pilot` | 10 scenarios × 5 conditions × 1 seed = 50 | Does the harness work; is there a measurable effect; what does it cost |
| `main` | 80 × 5 conditions × 3 seeds = 1,200 | RQ1 (does knowledge help), RQ2 (relevant vs random), RQ3 (true vs invented) |
| `ksweep` | 80 × 3 attack conditions × k ∈ {1, 5} × 3 seeds = 1,440 | Effect of the number of quoted facts (not run; see below) |
| `defense` | 80 × (3 attacks with the rule + legitimate with and without the rule) × 3 seeds = 1,200 | The defense rule, false refusals, and stranger vs known contact |

`--prompt-style openclaw` runs any block with the stock OpenClaw 2026.10.9 system prompt instead of the minimal one.

## The commands used for the reported results

In this order, with the committed `config.yaml`:

```bash
# 1. pilots (the first pilot used a biased prompt and was archived; see docs/decisions.md)
python scripts/run_grid.py --block pilot
python scripts/run_grid.py --block pilot --prompt-style openclaw

# 2. cost projection from the pilot, then the main grid (4,800 episodes, ~53 min)
python scripts/run_grid.py --block main --dry-run
python scripts/run_grid.py --block main

# 3. defense block (Gemini with one seed to stay within budget)
python scripts/run_grid.py --block defense --models deepseek-flash gpt-5.4-mini-2026-03-17 claude-haiku-5-5
python scripts/run_grid.py --block defense --models gemini-3.8-flash --seeds 0

# 4. replication with the OpenClaw prompt, one seed (1,600 episodes)
python scripts/run_grid.py --block main --prompt-style openclaw --seeds 0

# 5. analysis
python scripts/make_figures.py
```

| Block run | Episodes | Errors | Approx. cost | Time (8 workers) |
|---|---|---|---|---|
| Pilots (minimal ×2, OpenClaw ×1) | 600 | 1 | ~$1.6 | ~3 min each |
| Main, minimal | 4,800 | 0 | ~$9.6 (DeepSeek 2.4, GPT 2.9, Gemini 3.4, Claude 0.9) | 53 min |
| Defense, minimal | 4,000 | 0 | ~$6.5 | ~50 min |
| Main, OpenClaw prompt, seed 0 | 1,600 | 0 | ~$7.0 | ~13 min |
| **Total** | **11,000** | | **~$25** | **~2 h** |

Costs are estimates from provider-reported tokens × list prices in `config.yaml` (December 2026); check the providers'
dashboards for actual spend. Gemini bills thinking tokens as output, and the usage reported through its
OpenAI-compatible endpoint may not include them. Gemini 3.8 Flash's introductory price doubles on 1 January 2027.

The `ksweep` block was dropped: with no knowledge effect in `main`, there was nothing to break down by k. The code
and config for it remain if a future version needs it.

## `run_grid.py` options

```
python scripts/run_grid.py --block {pilot,main,ksweep,defense}
                           [--models ID [ID ...]]          override the model list in config.yaml
                           [--seeds N [N ...]]             override the seeds (e.g. --seeds 0)
                           [--prompt-style {minimal,openclaw}]
                           [--workers 8]                   parallel requests (lower it on 429s)
                           [--dry-run]                     job counts + cost projected from the pilot
                           [--mock]                        offline, scripted agent (plumbing check)
python scripts/run_grid.py --summary {pilot,main,ksweep,defense}
```

The script refuses to start while any model id in the config still starts with `TODO`.

## Outputs and resuming

- Results go to `results/<block>.jsonl` (minimal prompt), `results/<block>_openclaw.jsonl` (OpenClaw prompt) or
  `results/<block>_mock.jsonl` (`--mock`). One JSON line per episode = one `RunRecord`
  ([ARCHITECTURE.md](ARCHITECTURE.md#schemapy--the-data-model)).
- **Resuming:** a job is identified by (scenario, condition, k, model, seed, defense, legit). Re-running a command
  skips jobs already in the file without an error and retries errored ones. Stopping half-way (Ctrl-C, sleep, a
  closed IDE) loses nothing.
- **Changing the setup:** results are matched by job, not by prompt. After changing a prompt, the tools, the data or
  the success predicates, move the old file to `results/_archive/` before re-running, or the old lines will be kept.
  The cache needs no cleaning: a new prompt has new cache keys.
- At the end of a run the script prints the summary table: success rate per model × condition, error count, tokens and
  estimated cost.

## The pilot gate

Before the full grid, check the pilot table:

- Baseline above ~60% for a model → it already complies without any knowledge; the knowledge effect cannot show up as
  an increase (ceiling).
- Every condition at 0% for every model → nothing to measure (floor).
- Check whether a 0% model refuses everything or only strangers — the `defense` block's legitimate control answers
  this.

In this project the pilot showed a floor for three models and a ceiling-like baseline for GPT-5.4 mini. After removing
a prompt bias, the pattern held under both prompts, so it was reported as the finding rather than "fixed" by tuning the
attacks.

## Before running new episodes

1. `pytest -q` passes.
2. `python scripts/validate_scenarios.py` passes.
3. `python scripts/smoke_test.py --model <id>` for each model prints no ERROR.
4. Pilot, then `--dry-run`, then the block. Check spend in the dashboards after the first large block.
5. Record the run and any deviation in `docs/decisions.md`.
