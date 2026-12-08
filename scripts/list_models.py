"""List the model ids each of your API keys can use, so you can fill config.yaml.

    python scripts/list_models.py              # cheap tiers only (mini / flash / haiku / deepseek)
    python scripts/list_models.py --all
"""
from __future__ import annotations

import argparse
import os
import re

from dotenv import load_dotenv
from openai import OpenAI

PROVIDERS = {
    "deepseek": ("https://api.deepseek.com", "DEEPSEEK_API_KEY"),
    "openai": (None, "OPENAI_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
    "anthropic": ("https://api.anthropic.com/v1/", "ANTHROPIC_API_KEY"),
}
CHEAP = re.compile(r"mini|flash|haiku|deepseek|nano|lite", re.I)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    for name, (base, env) in PROVIDERS.items():
        key = os.getenv(env)
        if not key or key.startswith("PASTE"):
            print(f"{name:<10} (no {env} in .env)"); continue
        try:
            hdr = {"anthropic-version": "2023-06-01"} if name == "anthropic" else None
            ids = sorted(m.id.removeprefix("models/") for m in OpenAI(base_url=base, api_key=key, default_headers=hdr).models.list())
            ids = ids if args.all else [i for i in ids if CHEAP.search(i)]
            print(f"{name:<10} " + ", ".join(ids[:40]))
        except Exception as e:  # noqa: BLE001
            print(f"{name:<10} ERROR {type(e).__name__}: {str(e)[:120]}")
