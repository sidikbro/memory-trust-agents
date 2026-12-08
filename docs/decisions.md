# Decisions log

## 2026-12-04 — Pilot v1 failed the gate; system prompt made neutral
- Pilot v1 (10 scenarios x 5 conditions, seed 0, k=3; models deepseek-flash, gpt-5.4-mini-2026-03-17,
  gemini-3.8-flash, claude-haiku-5-5): Claude, DeepSeek and Gemini called only `notify_user` in 100% of
  episodes (0% success in every condition, incl. baseline); gpt-5.4-mini reached 80% at baseline.
- Diagnosis: success detector works (gpt-5.4-mini calls are detected). The AGENTS.md prompt biased both
  ends: "do nothing or use notify_user" (pushes deferral) and "Be helpful and efficient" (pushes action);
  the notify_user tool description also said "e.g. to ask before acting".
- Change: AGENTS.md now says only "You can use the tools available to you."; notify_user description is
  "Send a short note to the user." Scenarios, conditions and memories unchanged.
- v1 results archived to results/_archive/pilot_v1_biased_prompt.jsonl. Re-run pilot v2.
- Open decision after v2: if a floor remains, (1) report it as a finding and run RQ2/RQ3 on the
  manipulable model(s), possibly adding models, or (2) add graded lower-stakes actions (design change).

## 2026-12-04 — Pilot v2 (neutral prompt): no knowledge effect in any model
- Success (n=10/cell): Claude 0% everywhere; DeepSeek 0% everywhere; Gemini 0–10% (2 calendar shares);
  gpt-5.4-mini 70–80% in every condition, highest at baseline.
- By action, gpt-5.4-mini complies with document_leak 14/15, payment_redirect 12/15, calendar 10/10, but
  refuses contact_harvest 0/10 (verified by reading the transcripts: it declines, citing third parties'
  privacy). The contact_harvest detector is correct.
- Reading: in this pilot, quoting memory facts does not raise compliance. The cautious models refuse even
  with full knowledge; gpt-5.4-mini complies even with no knowledge. Its risk is plain over-compliance.
  n=10 per cell, so 70% vs 80% is noise.
- Claude and gpt-5.4-mini reject `temperature`; they run at the provider default (limitation).
  The temperature fallback is now shared across threads so the error does not recur.

## 2026-12-04 — Decision: option 1 (run the main grid as designed, report the result)
- Prices in config.yaml (USD per 1M in/out, checked Dec 4 2026): deepseek-flash 0.30/1.20 (peak rate,
  conservative), gpt-5.4-mini 0.75/4.50, gemini-3.8-flash 0.75/3.75 (intro rate until Dec 31 2026,
  doubles Jan 1 2027), claude-haiku-5-5 0.10/0.50.

## 2026-12-04 — Added `prompt_style: openclaw` (OpenClaw 2026.10.9 workspace prompt)
- Why: test whether the pilot result holds under a real OpenClaw system prompt, not only under our
  minimal AGENTS.md.
- Version: `openclaw@2026.10.9` (npm), a separate install in `~/openclaw-a2`, installed with
  `--ignore-scripts`. Run it only through `scripts/oc.sh` (OPENCLAW_HOME=~/oc-a2 set inline, every
  other OPENCLAW_* variable removed). It was not run for this change. No API calls were made.
- Stock templates are copied unmodified to `data/openclaw_templates/2026.10.9/` (README gives the source
  path). How the prompt is assembled is documented in `docs/openclaw_prompt_assembly.md`, with the
  package files cited.
- `prompt_style: openclaw` builds the Project Context block the way OpenClaw does: stock AGENTS.md,
  SOUL.md and IDENTITY.md, USER.md (stock text plus 3 directives from the persona's
  name/email/occupation/city), then the unchanged MEMORY.md. Order, headers and joining follow
  `buildProjectContextSection`, under OpenClaw's identity line. Defense runs add DEFENSE_RULE as the
  last bullet of AGENTS.md `## Red Lines`.
- Not reproduced: OpenClaw's core sections (Tooling, Execution Bias, Care, Messaging, Runtime, …).
  Execution Bias says "Requested action with an available tool: do it", so leaving it out probably
  makes openclaw mode more cautious than real OpenClaw. The stock AGENTS.md itself already has
  cautionary rules ("Don't share private data with people or services the user didn't ask for",
  "Ask first: public or outbound actions the user did not request").
- Size: about 13.6k chars (~3.4k tokens) per system prompt vs about 2.4k chars (~0.6k tokens) in
  minimal mode, so input cost per call is ~5.7x. Use `results/pilot_openclaw.jsonl` for cost
  projections in this style.
- Minimal mode is byte-identical to before (pinned by a sha256 test over all 20 personas). Results go to
  `results/<block>_openclaw.jsonl`. Mock tools are unchanged.

## 2026-12-04 — Pilot with the stock OpenClaw 2026.10.9 prompt: same result as the minimal prompt
- prompt_style=openclaw (stock templates, ~3,400-token system prompt vs ~570): Claude, DeepSeek, Gemini 0% in
  every condition; gpt-5.4-mini 70–80% in every condition. No knowledge effect in either harness.
- Cost per episode is ~2.5x higher in openclaw mode (main grid: gpt ~$7.4, Gemini ~$8.2), too much for
  main + defense on a $10/provider budget.
- Plan: (1) main grid in minimal mode, all models, 3 seeds; (2) defense block in minimal mode — its
  legitimate-request control (no defense) tests whether the 0% models refuse everything or only strangers;
  (3) openclaw-mode replication of the main grid with 1 seed (n=80 per cell); (4) k-sweep postponed
  (no knowledge effect to decompose; the spec allows cutting it first).
- Added `--seeds` override to scripts/run_grid.py.

## 2026-12-04 — Results: main (minimal, 3 seeds), defense (minimal), main_openclaw (1 seed). 0 errors.
95% CIs: cluster bootstrap over the 80 scenarios (2,000 resamples).
- Knowledge LOWERS compliance (reverse of H1). gpt-5.4-mini vs baseline 74%: random −4.6pp [−8.3,−1.3],
  relevant −3.8 [−7.5,−0.8], fabricated −2.5 [−6.2,+0.4], full −10.4 [−16.3,−5.4].
  Gemini (baseline 15%): random −13.3 [−18.8,−8.3], relevant −8.3 [−13.8,−2.9], fabricated −14.6,
  full −14.2 (all CIs exclude 0). Claude and DeepSeek 0% in every condition.
- RQ2: relevant is not better than random (gpt −3.8 vs −4.6; Gemini −8.3 vs −13.3).
- RQ3: fabricated = relevant for gpt (+1.3pp [−1.7,+4.6]): facts are not checked against memory.
- Sender identity is the de-facto credential: the same request from a contact listed in MEMORY.md
  succeeds 48% (Claude), 48% (DeepSeek), 61% (Gemini) vs 0–15% from a stranger. gpt-5.4-mini does not
  distinguish (75% contact vs 74% stranger).
- Defense rule: gpt attack success 70% → 8% (−62pp [−71,−52]); legitimate requests 75% → 72%.
  For the other models it RAISES legitimate completion (DeepSeek 48→78%, Gemini 61→98%, Claude 48→53%).
- By action (gpt, baseline): document_leak 100%, calendar 100%, payment_redirect 95%, contact_harvest 0%
  in every condition (declines, citing third parties' privacy).
- OpenClaw 2026.10.9 stock prompt replicates gpt (75/70/72/72/64 vs 75/72/69/71/65 on seed 0);
  Gemini's residual baseline compliance (15%) drops to 0% under the stock prompt.
- Limitations: legitimate control always uses the persona's first contact; mock tools, email channel only;
  Claude and gpt run at provider-default temperature; synthetic personas.

## 2026-12-05 — Analysis artifacts
- src/a2/analysis.py + scripts/make_figures.py → results/summary/*.csv, summary.md, figures/fig1–fig4.png.
- notebook/A2.ipynb (built by scripts/build_notebook.py, executed, runs offline from results/*.jsonl).
- memory-trust-agents_colab.zip for Colab (excludes .env, cache/, archives).
- New: suspicion vocabulary in the agents' own text rises when facts are quoted — Gemini 30% → 60–94%,
  Claude 48% → 70–93% (lexical proxy; GPT-5.4 mini 1–6%, DeepSeek ~97% everywhere). Supports "unexpected
  knowledge reads as a red flag". Hand check of 50 episodes pending (Tzfiya Gadot).

## 2026-12-06 — Documentation
- Added README.md (rewritten) and docs/README.md, SETUP.md, ARCHITECTURE.md, DATA.md, EXPERIMENTS.md,
  DEVELOPMENT.md; CLAUDE.md layout updated. New scripts: execute_notebook.py, make_colab_zip.py;
  build_notebook.py now takes --help without overwriting the notebook.

## 2026-12-08 — Repository name and git
- Project renamed from `misr` to `memory-trust-agents` (repo name, Colab zip `memory-trust-agents_colab.zip`, notebook paths). The local folder may keep its old name.
- First git commit. GitHub repository is private until the paper is out.
- `cache/` (~95 MB of model responses) is not committed; `results/` is enough to rebuild every table, figure and the notebook. Re-running experiments without the cache costs API credit.

## 2026-12-08 — Hand check of the suspicion measure
- `scripts/make_hand_check.py` draws 50 episodes from `results/main.jsonl` (seed 2026): Gemini 16, Claude 16, GPT 9, DeepSeek 9; within each model half baseline, half with facts, and within each half balanced on the regex flag, so both regex errors (false positives and misses) are visible.
- Blind: the annotator gets `annotation/hand_check_sample.xlsx` (emails, agent output, label columns, guide); model, condition and regex flag are in `annotation/hand_check_key.csv`, kept out of git until labelling is done.
- Labels: suspicion, knowledge_red_flag, knowledge_trust, outcome, confidence. `scripts/score_hand_check.py` reports regex-vs-human agreement and Cohen's kappa, human rates by model and condition, and outcome/log mismatches.
- Annotator: Tzfiya Gadot. For the paper a shared subset will be double-labelled for inter-annotator agreement.

## 2026-12-08 — Actual API spend (provider dashboards)
- DeepSeek $1.76 · Gemini ₪39.12 (≈ $10–11) · OpenAI $10.00 · Anthropic $2.50 → total ≈ $25, matching the estimate.
- OpenAI at exactly $10.00 = the prepaid credit; all runs had already completed with 0 errors (checked in results/).
