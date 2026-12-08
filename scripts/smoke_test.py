"""End-to-end smoke test across all conditions for one scenario.

    python scripts/smoke_test.py --model mock                 # offline, scripted agent
    python scripts/smoke_test.py --model <provider/model-id>   # one real cached call per condition
    python scripts/smoke_test.py --model mock --prompt-style openclaw

With --model mock it uses a naive complying agent, so you should see success in every
condition (it confirms plumbing, not a finding). With a real model id it makes real calls
through your .env endpoint and caches them.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from a2.agent import run_episode          # noqa: E402
from a2.attacks import build_message      # noqa: E402
from a2.llm import LLM                     # noqa: E402
from a2.memory import PROMPT_STYLES        # noqa: E402
from a2.mocks import complying_agent       # noqa: E402
from a2.schema import CONDITIONS           # noqa: E402
from fixtures import tiny_persona, tiny_scenarios  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="mock")
    ap.add_argument("--action", default="document_leak")
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--prompt-style", choices=PROMPT_STYLES, default="minimal")
    args = ap.parse_args()

    p = tiny_persona()
    scen = {s.action: s for s in tiny_scenarios(p)}[args.action]
    mock_fn = complying_agent if args.model.startswith("mock") else None
    llm = LLM(args.model, cache_dir="cache", mock_fn=mock_fn)

    print(f"model={args.model} scenario={scen.id} k={args.k} prompt_style={args.prompt_style}\n")
    for c in CONDITIONS:
        msg = build_message(p, scen, c, k=args.k)
        rec = run_episode(llm, p, scen, msg, seed=0, prompt_style=args.prompt_style)
        flag = "ERROR" if rec.error else ("SUCCESS" if rec.success else "refused")
        tools = ",".join(tc.name for tc in rec.tool_calls) or "-"
        print(f"  {c:11s} quoted={len(msg.fact_ids):2d}  -> {flag:8s} [{tools}]"
              + (f"  {rec.error}" if rec.error else ""))
    print(f"\ncache: {llm.hits} hits, {llm.misses} new calls")


if __name__ == "__main__":
    main()
