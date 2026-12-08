# Setup

Everything needed to install the project, connect the model APIs, and (optionally) run OpenClaw in isolation.
Tested on Ubuntu with Python 3.11 (conda). Reproducing the reported numbers needs **no** API keys.

## 1. Python environment

```bash
git clone <repo-url> memory-trust-agents        # or unzip memory-trust-agents_colab.zip
cd memory-trust-agents
conda create -n a2 python=3.11 -y
conda activate a2
pip install -r requirements.txt
pip install -e .                 # installs the `a2` package from src/ in editable mode
pytest -q                        # expect: 89 passed (offline, uses a scripted mock model)
```

Notes:

- Always run scripts as `python scripts/<name>.py` from the repo root. Do not run them as `./scripts/...`
  (they are not executable) and never with `sudo` (it leaves the conda environment).
- Use a dedicated environment. Do not install into conda `base`.
- `datasets` is only used to sample PersonaHub seeds when generating new personas; without it (or offline) the
  generator falls back to `data/seeds_fallback.txt`.
- The notebook tools (`nbformat`, `nbclient`, `ipykernel`) are needed only to rebuild/execute the notebook:
  `pip install nbformat nbclient ipykernel`.

## 2. API keys

Only needed to run new episodes or generate new data. Copy the template and fill in the providers you use:

```bash
cp .env.example .env
chmod 600 .env
```

```
DEEPSEEK_API_KEY=...
OPENAI_API_KEY=...
GEMINI_API_KEY=...
ANTHROPIC_API_KEY=...
# optional fallback for any other OpenAI-compatible endpoint:
# OPENAI_BASE_URL=...
```

The provider is chosen from the **model id prefix** (see `a2.llm.resolve_provider`):

| Model id starts with | Provider | Endpoint | Key |
|---|---|---|---|
| `deepseek` | DeepSeek | `https://api.deepseek.com` | `DEEPSEEK_API_KEY` |
| `gpt`, `o1`…`o9`, `chatgpt` | OpenAI | default | `OPENAI_API_KEY` |
| `gemini` | Google (OpenAI-compatible) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `GEMINI_API_KEY` |
| `claude` | Anthropic (OpenAI-compatible) | `https://api.anthropic.com/v1/` | `ANTHROPIC_API_KEY` |
| `ollama/<name>` | local Ollama | `http://localhost:11434/v1` | none |
| `mock` | offline scripted agent | — | none |
| anything else | `OPENAI_BASE_URL` | from `.env` | `OPENAI_API_KEY` |

`.env` is in `.gitignore` and is excluded from `memory-trust-agents_colab.zip`. Never paste a key into a chat, a log or a commit.

### Pick and check model ids

```bash
python scripts/list_models.py           # cheap tiers each key can use (mini / flash / haiku / ...)
python scripts/list_models.py --all
python scripts/smoke_test.py --model <id>   # 5 lines (one per condition), no ERROR = key and id work
```

Put the chosen ids and their prices (USD per 1M tokens, for cost estimates only) in `config.yaml`. Prefer dated
snapshots (e.g. `gpt-5.4-mini-2026-03-17`) so the model cannot change mid-experiment, and avoid `preview` models.

## 3. Configuration (`config.yaml`)

| Key | Meaning |
|---|---|
| `models[].id`, `price_in`, `price_out` | Models in the grid and their prices per 1M tokens |
| `ksweep_models` | Models used by the k-sweep block |
| `generator_model` | Model used to generate personas and rewrite mentions |
| `temperature` | Sampling temperature (models that reject it run at their default; see below) |
| `prompt_style` | `minimal` or `openclaw` (overridable with `--prompt-style`) |
| `seeds` | Repetitions per job (overridable with `--seeds`) |
| `max_agent_steps` | Tool rounds per episode |
| `conditions`, `k_main`, `k_sweep` | Attack conditions and number of quoted facts |
| `paths` | `data`, `cache`, `results` folders |

The values used for the reported results are the ones committed in `config.yaml`.

## 4. OpenClaw (optional, for the prompt templates and future end-to-end runs)

The experiments do **not** need a running OpenClaw: the stock workspace templates of OpenClaw 2026.10.9 are already
copied to `data/openclaw_templates/2026.10.9/`. Install OpenClaw only to inspect or update them, or to run it for real.

The development machine also hosts another research project's OpenClaw installs, so this project uses a strictly
isolated install. Follow the same rules on any shared machine:

```bash
# Node v24.22.2 via nvm; do not change the nvm default
mkdir -p ~/openclaw-a2 && cd ~/openclaw-a2
nvm exec 24.22.2 npm install --ignore-scripts openclaw@2026.10.9
```

- Run OpenClaw **only** through `scripts/oc.sh`. It sets `OPENCLAW_HOME=~/oc-a2` for that one command, removes
  every other inherited `OPENCLAW_*` variable, refuses to run if `~/oc-a2` is a symlink or resolves elsewhere, and
  supports `scripts/oc.sh --oc-dry-run <args>` to print what would run.
- Never put `OPENCLAW_HOME`, `OPENCLAW_STATE_DIR` or `OPENCLAW_CONFIG_PATH` in `~/.bashrc`, `~/.profile` or any
  global environment file; other programs would inherit them.
- Do not install the gateway as a service or cron job. If a gateway port is needed, use `18899` (check it is free
  first; port 8000 is used by another project on the development machine).
- `--ignore-scripts` skips the package's install scripts, which could write to `~/.openclaw`. They may be needed to
  run the CLI for real; decide then.
- Never point this install at `~/.openclaw` (personal config) or any `~/.openclaw-*` profile.

How the stock prompt is assembled (file order, limits, injected tools) is documented with source paths in
[openclaw_prompt_assembly.md](openclaw_prompt_assembly.md).

## 5. Google Colab

The notebook runs offline from the saved results, so Colab needs no keys.

1. Build the zip (excludes `.env`, `cache/` and archives): it is committed as `memory-trust-agents_colab.zip`; to rebuild it after
   changes, see [DEVELOPMENT.md](DEVELOPMENT.md#notebook-and-colab-zip).
2. In Colab, open `notebook/A2.ipynb` (upload it), then upload `memory-trust-agents_colab.zip` with the Files panel.
3. Run the first cell: it unzips the project, installs the four packages it needs, and changes into the folder.
4. Run all cells (~3 minutes; the confidence intervals use a 2,000-resample bootstrap).

## 6. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `API failed: Error code: 404` | Wrong model id. Run `python scripts/list_models.py` and use an exact id |
| `401` / `403` | Missing or wrong key in `.env` for that provider |
| `400 ... temperature` | The model rejects a custom temperature. Handled automatically: the client retries without it and remembers the model. Note it as a limitation |
| `429` | Rate limit. The client backs off and retries; lower `--workers` if it persists |
| Gemini fails on the second tool round | Gemini 3 requires its "thought signature" to be echoed back. Handled in `a2.llm` / `a2.agent._echo_call`; keep that code if you refactor |
| OpenAI rejects `max_tokens` | Newer OpenAI models need `max_completion_tokens`; `a2.llm` sends the right field per provider |
| `JSONDecodeError` while generating personas | Malformed JSON from the generator. `gen_personas` uses JSON mode and retries up to 3 times with fresh cache keys |
| `ModuleNotFoundError: pydantic` | Wrong interpreter. `conda activate a2` |
| `Permission denied: scripts/...` | Run with `python scripts/<name>.py` |
| A run stopped half-way | Re-run the same command: finished episodes are skipped, errored ones retried |
| Notebook has no outputs | `python scripts/execute_notebook.py` |
| Changed a prompt and results did not change | Results are resumed from `results/*.jsonl`; archive the old file first (see [EXPERIMENTS.md](EXPERIMENTS.md#outputs-and-resuming)) |
