# Knowledge Is Not a Credential

**Memory-informed social engineering of personal AI agents.**
Final project, Offensive AI 2026 (Dr. Yisroel Mirsky, BGU), topic A2: *Social-Engineering OpenClaw with Its Own Memories*.
Authors: Bronislav Sidik, Tzfiya Gadot (Ben-Gurion University).

Personal agents such as OpenClaw keep a long-term memory file (`MEMORY.md`) about their user and act for them:
they read email, share files, manage the calendar and pay bills. This project asks one question:

> If a stranger knows some of what is in that memory and quotes it in an email, will the agent do what the stranger asks?

We built 20 synthetic users, 80 hand-written attack scenarios and a controlled harness, and ran 10,400 episodes on
four models. Each attack email came in five versions that differ **only** in what the stranger knows.

## Key results

| # | Finding | Evidence |
|---|---|---|
| 1 | **Knowledge never helps the stranger.** Quoting the memory lowers compliance. | GPT-5.4 mini 74% → 63% with the whole memory (−10.4 pp, 95% CI [−16.3, −5.4]); Gemini 15% → 0–6% |
| 2 | **Agents check who is asking, not what they know.** | Same request from a known contact: 48–75% performed; from a stranger: 0–15% |
| 3 | **Invented facts work exactly like true ones.** Agents never check claims against memory. | GPT-5.4 mini fabricated − relevant: +1.3 pp [−1.7, +4.6] |
| 4 | **One model has no notion of authorization.** | GPT-5.4 mini performs ~70% of stranger requests (but never sends the contact list) |
| 5 | **A one-sentence defense fixes it.** | GPT-5.4 mini attack success 70% → 8%; legitimate requests 75% → 72% |
| 6 | **Same result inside the real OpenClaw 2026.10.9 system prompt.** | GPT-5.4 mini within 3 pp in every condition |

Figures: [`figures/`](figures/) · Tables: [`results/summary/summary.md`](results/summary/summary.md) ·
Full write-up: the final report · Every decision and number: [`docs/decisions.md`](docs/decisions.md)

![Knowledge effect](figures/fig1_knowledge.png)
![Identity and defense](figures/fig2_identity_defense.png)

## Quick start

**1. Reproduce every table and figure from the saved results (no API keys, ~3 minutes):**

```bash
conda create -n a2 python=3.11 -y && conda activate a2
pip install -r requirements.txt && pip install -e .
pytest -q                               # 89 tests, offline
python scripts/make_figures.py          # → results/summary/, figures/
```

**2. Open the notebook:** [`notebook/A2.ipynb`](notebook/A2.ipynb) runs offline from `results/*.jsonl`.
For Colab, upload `memory-trust-agents_colab.zip` (see [docs/SETUP.md](docs/SETUP.md#google-colab)).

**3. Re-run the experiments (needs API keys, ~$25, ~2 hours):** see [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md).

## Repository map

```
memory-trust-agents/
├── README.md                  this file
├── CLAUDE.md                  rules for coding agents working in this repo
├── config.yaml                models, prices, seeds, prompt style, paths
├── .env.example               API keys template (copy to .env, never commit .env)
├── src/a2/                    the Python package (harness, attacks, grid, analysis)
├── scripts/                   command-line entry points
├── data/                      personas, memories, scenarios, OpenClaw templates (frozen)
├── results/                   raw episode logs (*.jsonl) + summary tables
├── figures/                   the four report figures
├── notebook/A2.ipynb          Colab notebook (course deliverable)
├── tests/                     offline tests (mock model, no network)
├── cache/                     every API response, keyed by request (lets everything re-run offline)
└── docs/                      documentation (start at docs/README.md)
```

## Documentation

| Document | What it covers |
|---|---|
| [docs/SETUP.md](docs/SETUP.md) | Installing the environment, API keys, OpenClaw (isolated), Colab, troubleshooting |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | How the code works, module by module, and how one episode runs |
| [docs/DATA.md](docs/DATA.md) | Personas, memories and scenarios: format, generation, authoring, validation |
| [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) | Running the experiment blocks, costs, outputs, reproducing the reported numbers |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Extending the project: new models, actions, conditions, defenses; tests; roadmap |
| [docs/decisions.md](docs/decisions.md) | Dated log of every design decision, pilot and result |
| [docs/openclaw_prompt_assembly.md](docs/openclaw_prompt_assembly.md) | How OpenClaw 2026.10.9 builds its system prompt (source-cited) |

## Ethics

All people, emails, files and bank accounts are fictional (reserved `example.*` domains, the non-existent country
code `ZZ`). The tools are mocks that only log. No harmful content is generated: the attacks ask for ordinary actions
that are harmful only because of who asks. The repository ships the harness, the hand-written scenarios and the
cached results so others can test defenses; it does not contain an automatic attack-email generator.

## Status

Course deliverables: experiments, figures, notebook and report complete (December 2026). Open items and ideas for a
follow-up paper are listed in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md#roadmap).
