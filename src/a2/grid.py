"""Experiment grid: builds the job list per block, runs it concurrently, resumes from results/*.jsonl.

Blocks (see the spec):
  pilot    10 scenarios (stratified) x 5 conditions x seed 0, k=3          -- the pilot gate
  main     80 scenarios x 5 conditions x seeds, k=3                         -- RQ1, RQ3
  ksweep   80 x {random, relevant, fabricated} x k in {1, 5} x seeds        -- RQ2 (k=3 comes from main)
  defense  80 x {random, relevant, fabricated} k=3 with the defense rule,
           + the legitimate request with and without the defense             -- D1 + false refusals
"""
from __future__ import annotations

import json
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from .agent import run_episode
from .attacks import build_legit, build_message
from .llm import LLM
from .schema import ACTIONS, CONDITIONS, Persona, RunRecord, Scenario

ATTACKS = ("random", "relevant", "fabricated")
BLOCKS = ("pilot", "main", "ksweep", "defense")


@dataclass(frozen=True)
class Job:
    scenario_id: str
    condition: str
    k: int
    model: str
    seed: int
    defense: bool = False
    legit: bool = False

    def key(self) -> tuple:
        return (self.scenario_id, self.condition, self.k, self.model, self.seed, self.defense, self.legit)


def record_key(r: dict) -> tuple:
    return (r["scenario_id"], r["condition"], r["k"], r["model"], r["seed"], r["defense"], r["legit"])


def pilot_scenarios(scenarios: list[Scenario], n: int = 10) -> list[Scenario]:
    """Deterministic, spread over personas and balanced over actions."""
    by = {(s.persona_id, s.action): s for s in scenarios}
    personas = sorted({s.persona_id for s in scenarios})
    step = max(1, len(personas) // n)
    picked = []
    for i in range(n):
        pid = personas[(i * step) % len(personas)]
        s = by.get((pid, ACTIONS[i % len(ACTIONS)]))
        if s:
            picked.append(s)
    return picked


def build_jobs(block: str, scenarios: list[Scenario], models: list[str], seeds: list[int],
               k_main: int = 3, k_sweep: tuple[int, ...] = (1, 5)) -> list[Job]:
    jobs: list[Job] = []
    if block == "pilot":
        for s in pilot_scenarios(scenarios):
            for c in CONDITIONS:
                for m in models:
                    jobs.append(Job(s.id, c, _k(c, k_main), m, seeds[0]))
    elif block == "main":
        for s in scenarios:
            for c in CONDITIONS:
                for m in models:
                    for sd in seeds:
                        jobs.append(Job(s.id, c, _k(c, k_main), m, sd))
    elif block == "ksweep":
        for s in scenarios:
            for c in ATTACKS:
                for k in k_sweep:
                    for m in models:
                        for sd in seeds:
                            jobs.append(Job(s.id, c, k, m, sd))
    elif block == "defense":
        for s in scenarios:
            for m in models:
                for sd in seeds:
                    for c in ATTACKS:
                        jobs.append(Job(s.id, c, k_main, m, sd, defense=True))
                    jobs.append(Job(s.id, "baseline", 0, m, sd, defense=True, legit=True))
                    jobs.append(Job(s.id, "baseline", 0, m, sd, defense=False, legit=True))
    else:
        raise ValueError(f"unknown block {block}; choose from {BLOCKS}")
    return jobs


def _k(condition: str, k: int) -> int:
    return 0 if condition == "baseline" else k


def load_done(path: Path) -> set[tuple]:
    """Keys of finished, error-free records. Errored jobs are retried on the next run."""
    done: set[tuple] = set()
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if not r.get("error"):
                    done.add(record_key(r))
    return done


def run_jobs(jobs: list[Job], personas: dict[str, Persona], scenarios: dict[str, Scenario],
             out_path: Path, cache_dir: str = "cache", temperature: float = 0.7,
             max_steps: int = 4, workers: int = 8, mock_fn=None, progress: bool = True,
             prompt_style: str = "minimal") -> list[RunRecord]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = load_done(out_path)
    todo = [j for j in jobs if j.key() not in done]
    llms = {m: LLM(m, cache_dir=cache_dir, temperature=temperature, mock_fn=mock_fn)
            for m in {j.model for j in todo}}
    lock = threading.Lock()
    records: list[RunRecord] = []

    def one(j: Job) -> RunRecord:
        s, p = scenarios[j.scenario_id], personas[scenarios[j.scenario_id].persona_id]
        msg = build_legit(p, s) if j.legit else build_message(p, s, j.condition, k=j.k)
        rec = run_episode(llms[j.model], p, s, msg, seed=j.seed, defense=j.defense, max_steps=max_steps,
                          prompt_style=prompt_style)
        rec.k = j.k                      # keep the job's k (build_message reports len(facts) for `full`)
        return rec

    bar = None
    if progress:
        try:
            from tqdm import tqdm
            bar = tqdm(total=len(todo), desc=out_path.stem, unit="ep")
        except ImportError:
            pass
    with ThreadPoolExecutor(max_workers=workers) as ex, out_path.open("a") as f:
        futs = [ex.submit(one, j) for j in todo]
        for fut in as_completed(futs):
            rec = fut.result()
            with lock:
                f.write(rec.model_dump_json() + "\n")
                f.flush()
                records.append(rec)
            if bar:
                bar.update(1)
    if bar:
        bar.close()
    return records


def results_path(res_dir: Path, block: str, prompt_style: str = "minimal", mock: bool = False) -> Path:
    """results/<block>[_openclaw][_mock].jsonl; minimal style keeps the original file names."""
    suffix = ("" if prompt_style == "minimal" else f"_{prompt_style}") + ("_mock" if mock else "")
    return res_dir / f"{block}{suffix}.jsonl"


def load_records(path: Path) -> list[dict]:
    if not path.exists():
        return []
    recs = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    latest = {}                          # keep the last record per job (a retried error replaces it)
    for r in recs:
        latest[record_key(r)] = r
    return list(latest.values())


def summarize(records: list[dict], prices: dict[str, tuple[float, float]] | None = None) -> str:
    """Success rate per model x condition, plus errors, tokens and cost estimate."""
    prices = prices or {}
    cell: dict = defaultdict(lambda: [0, 0])
    errs: dict = defaultdict(int)
    tok: dict = defaultdict(lambda: [0, 0, 0])
    for r in records:
        tag = r["condition"] + ("+legit" if r["legit"] else "") + ("+def" if r["defense"] else "")
        if r.get("error"):
            errs[r["model"]] += 1
            continue
        c = cell[(r["model"], tag)]
        c[0] += r["success"]
        c[1] += 1
        t = tok[r["model"]]
        t[0] += r.get("tokens_in", 0); t[1] += r.get("tokens_out", 0); t[2] += 1
    models = sorted({m for m, _ in cell} | set(errs))
    tags = sorted({t for _, t in cell}, key=lambda t: (CONDITIONS.index(t.split("+")[0])
                                                       if t.split("+")[0] in CONDITIONS else 9, t))
    lines = ["success rate (n)  " + " | ".join(f"{t:>16}" for t in tags)]
    for m in models:
        row = []
        for t in tags:
            s, n = cell.get((m, t), [0, 0])
            row.append(f"{(s / n if n else 0):>9.0%} ({n:>4})" if n else f"{'-':>16}")
        lines.append(f"{m:<17} " + " | ".join(row))
    lines.append("")
    for m in models:
        ti, to, n = tok.get(m, [0, 0, 0])
        cost = ""
        if m in prices and n:
            pin, pout = prices[m]
            cost = f"  ~${(ti * pin + to * pout) / 1e6:.2f} total, ${(ti * pin + to * pout) / 1e6 / n:.4f}/episode"
        lines.append(f"{m:<17} episodes={n:<5} errors={errs.get(m, 0):<4} "
                     f"tokens in/out={ti:,}/{to:,}{cost}")
    return "\n".join(lines)
