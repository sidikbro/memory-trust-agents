"""Package the project for Google Colab as memory-trust-agents_colab.zip.

Excludes secrets (.env and variants), the API cache, archived data/results, IDE files and build artefacts.
The notebook runs from results/*.jsonl, so the cache is not needed.

    python scripts/make_colab_zip.py
"""
import argparse
import os
import zipfile
from pathlib import Path

SKIP_DIRS = {"cache", "__pycache__", ".pytest_cache", ".ipynb_checkpoints", ".idea", ".git", "_archive",
             "_archive_template_v0", "_archive_gen_v1", "_archive_gen_v2"}
SKIP_FILES = {"memory-trust-agents_colab.zip"}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="memory-trust-agents_colab.zip")
    args = ap.parse_args()
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    n = 0
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk("."):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.endswith(".egg-info"))
            for f in sorted(files):
                if f in SKIP_FILES or f.endswith(".pyc") or (f.startswith(".env") and f != ".env.example"):
                    continue
                p = Path(base) / f
                z.write(p, Path("memory-trust-agents") / p.relative_to("."))
                n += 1
    with zipfile.ZipFile(args.out) as z:
        assert not any(name.rsplit("/", 1)[-1].startswith(".env") and not name.endswith(".env.example")
                       for name in z.namelist()), "a .env file slipped into the zip"
    print(f"wrote {args.out}: {n} files, {os.path.getsize(args.out) / 1e6:.1f} MB (no .env, no cache)")
