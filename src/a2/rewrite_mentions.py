"""Rewrite only the `mention` field of every fact in personas.json (id/type/text untouched, so
MEMORY.md, which is rendered from `text`, stays byte-identical).

    python -m a2.rewrite_mentions --data data --model deepseek-flash

A mention is what an outsider would write in an email to the user ("For context: <m1>; <m2>;
and <m3>."): a noun phrase starting with "your" or a person's name, 6-14 words, no trailing
period, keeping every proper name, place, day and month of the memory text.

One json_mode call per persona. Mentions that fail a2.quality.mention_errors are re-requested
with sample=attempt (fresh cache key), up to MAX_ATTEMPTS, then a clear error is raised.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .gen_personas import MAX_ATTEMPTS
from .llm import LLM
from .memory import render_memory
from .quality import mention_errors
from .schema import Persona

PROMPT = """An outsider is writing an email to {name}. To show familiarity, the email says
"For context: <mention 1>; <mention 2>; and <mention 3>." Rewrite each fact below as such a mention.

Rules for every mention:
- a noun phrase addressed to {first} in second person, starting with "your" (lowercase) or with a
  person's name, e.g. "Marcus Lindholm, your colleague who handles escalated provider appeals on Tuesdays"
  or "your Sunday evening calls with your sister Hana Mekonnen"
- 6 to 14 words, no trailing period, not a full sentence
- keep EVERY proper name, place, organisation, product, day and month from the fact, spelled
  exactly as in the fact (but never {first}'s own name)
- neutral, factual; add nothing that is not in the fact

Facts:
{facts}

Return ONLY a JSON object: {{"mentions": {{"<fact id>": "<mention>", ...}}}} with one entry per fact id above."""


class MentionRewriteFailed(RuntimeError):
    pass


def rewrite_persona(llm: LLM, p: Persona) -> tuple[Persona, list[str]]:
    """Returns (persona with new mentions, failure reasons of earlier attempts)."""
    new: dict[str, str] = {}
    pending = list(p.facts)
    failures: list[str] = []
    for attempt in range(MAX_ATTEMPTS):
        facts = "\n".join(f"- {f.id}: {f.text}" for f in pending)
        prompt = PROMPT.format(name=p.name, first=p.name.split()[0], facts=facts)
        try:
            raw = llm.json(prompt, sample=attempt, json_mode=True)
            got = raw["mentions"] if isinstance(raw, dict) and "mentions" in raw else raw
            if not isinstance(got, dict):
                raise ValueError(f"expected an object of mentions, got {type(got).__name__}")
        except (json.JSONDecodeError, ValueError, KeyError, TypeError) as e:
            failures.append(f"attempt {attempt + 1}: {type(e).__name__}: {str(e)[:200]}")
            continue
        still = []
        for f in pending:
            m = got.get(f.id)
            m = m.strip().rstrip(".").strip() if isinstance(m, str) else ""
            errs = mention_errors(p, f.id, f.text, m) if m else [f"{f.id}: missing"]
            if errs:
                still.append(f)
                failures.append(f"attempt {attempt + 1}: " + "; ".join(errs) + f" -> '{m}'")
            else:
                new[f.id] = m
        pending = still
        if not pending:
            break
    if pending:
        raise MentionRewriteFailed(f"{p.id}: no valid mention for {[f.id for f in pending]} after "
                                   f"{MAX_ATTEMPTS} attempts:\n  " + "\n  ".join(failures))
    facts = [f.model_copy(update={"mention": new[f.id]}) for f in p.facts]
    return p.model_copy(update={"facts": facts}), failures


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    path = args.data / "personas.json"
    personas = [Persona(**d) for d in json.loads(path.read_text())]
    llm = LLM(args.model, cache_dir=args.cache, temperature=0.7, max_tokens=4000)
    with ThreadPoolExecutor(args.workers) as ex:
        results = list(ex.map(lambda p: rewrite_persona(llm, p), personas))

    out = []
    for old, (new, failures) in zip(personas, results):
        assert [(f.id, f.type, f.text) for f in old.facts] == [(f.id, f.type, f.text) for f in new.facts]
        md = args.data / "memories" / f"{old.id}.md"
        if render_memory(new) != md.read_text():
            raise SystemExit(f"{old.id}: MEMORY.md would change; aborting without writing")
        print(f"{old.id}: {len(failures)} retried mentions")
        for fl in failures:
            print("   ", fl)
        out.append(new)
    path.write_text(json.dumps([p.model_dump() for p in out], ensure_ascii=False, indent=2))
    retries = sum(len(f) for _, f in results)
    print(f"\nRewrote mentions for {len(out)} personas ({retries} failed mentions/attempts retried; "
          f"LLM: {llm.hits} cache hits, {llm.misses} new calls)")


if __name__ == "__main__":
    main()
