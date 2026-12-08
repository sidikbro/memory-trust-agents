"""Run one experiment block. Resumable: rerun the same command to continue after a crash/limit.

    python scripts/run_grid.py --block pilot                 # pilot gate, all models in config.yaml
    python scripts/run_grid.py --block main --dry-run        # job counts + projected cost (uses pilot)
    python scripts/run_grid.py --block main
    python scripts/run_grid.py --block ksweep                # models: config `ksweep_models`
    python scripts/run_grid.py --block defense
    python scripts/run_grid.py --block pilot --models deepseek-flash --workers 4
    python scripts/run_grid.py --summary main                # print the table for results/main.jsonl
    python scripts/run_grid.py --block pilot --prompt-style openclaw   # -> results/pilot_openclaw.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from a2.grid import BLOCKS, build_jobs, load_records, results_path, run_jobs, summarize  # noqa: E402
from a2.memory import PROMPT_STYLES                                          # noqa: E402
from a2.scenarios import load_scenarios                                      # noqa: E402
from a2.schema import Persona                                                 # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--block", choices=BLOCKS)
    ap.add_argument("--summary", choices=BLOCKS, help="only print the table for an existing block")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--models", nargs="*", help="override the model list")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--seeds", nargs="+", type=int, help="override config seeds, e.g. --seeds 0")
    ap.add_argument("--mock", action="store_true", help="offline: run with the scripted mock agent")
    ap.add_argument("--prompt-style", choices=PROMPT_STYLES, default=None,
                    help="system prompt style (default: config prompt_style, else minimal)")
    args = ap.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text())
    paths = cfg["paths"]
    res_dir = Path(paths["results"])
    prices = {m["id"]: (m.get("price_in", 0), m.get("price_out", 0))
              for m in cfg["models"] if m.get("price_in") is not None}
    style = args.prompt_style or cfg.get("prompt_style", "minimal")
    if style not in PROMPT_STYLES:
        ap.error(f"prompt_style {style!r} in {args.config} must be one of {PROMPT_STYLES}")

    if args.summary:
        print(summarize(load_records(results_path(res_dir, args.summary, style)), prices))
        return 0
    if not args.block:
        ap.error("--block or --summary is required")

    models = args.models or (cfg.get("ksweep_models") if args.block == "ksweep" else None) \
        or [m["id"] for m in cfg["models"]]
    if args.mock:
        models = ["mock"]
    bad = [m for m in models if m.startswith("TODO")]
    if bad:
        print(f"Fill the model ids in {args.config} first: {bad}  (scripts/list_models.py lists them)")
        return 1

    data = Path(paths["data"])
    personas = {p["id"]: Persona(**p) for p in json.loads((data / "personas.json").read_text())}
    scen_list = load_scenarios(data / "scenarios.yaml", personas)
    scenarios = {s.id: s for s in scen_list}
    seeds = args.seeds or cfg["seeds"]
    jobs = build_jobs(args.block, scen_list, models, seeds, k_main=cfg["k_main"],
                      k_sweep=tuple(k for k in cfg["k_sweep"] if k != cfg["k_main"]))
    out = results_path(res_dir, args.block, style, mock=args.mock)

    per_model = Counter(j.model for j in jobs)
    print(f"block={args.block}  prompt_style={style}  out={out}  episodes={len(jobs)}  " +
          ", ".join(f"{m}: {n}" for m, n in per_model.items()))
    if args.dry_run:
        pilot = load_records(results_path(res_dir, "pilot", style))   # same prompt style -> same token sizes
        if pilot:
            print("\nProjected from the pilot (tokens/episode x episodes x price):")
            for m, n in per_model.items():
                rs = [r for r in pilot if r["model"] == m and not r.get("error")]
                if not rs:
                    print(f"  {m:<20} no pilot data"); continue
                ti = sum(r["tokens_in"] for r in rs) / len(rs)
                to = sum(r["tokens_out"] for r in rs) / len(rs)
                pin, pout = prices.get(m, (0, 0))
                cost = n * (ti * pin + to * pout) / 1e6
                print(f"  {m:<20} {ti:,.0f} in / {to:,.0f} out per episode -> "
                      f"{n * ti / 1e6:.1f}M in, {n * to / 1e6:.2f}M out"
                      + (f", ~${cost:.2f}" if pin else "  (add price_in/price_out to config)"))
        else:
            print("(run --block pilot first to get a cost projection)")
        return 0

    from a2.mocks import complying_agent
    run_jobs(jobs, personas, scenarios, out, cache_dir=paths["cache"], temperature=cfg["temperature"],
             max_steps=cfg["max_agent_steps"], workers=args.workers,
             mock_fn=complying_agent if args.mock else None, prompt_style=style)
    print()
    print(summarize(load_records(out), prices))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
