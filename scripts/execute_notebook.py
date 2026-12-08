"""Execute notebook/A2.ipynb in place (offline, from results/*.jsonl) so it ships with outputs.

    python scripts/execute_notebook.py            # ~2-3 minutes (bootstrap CIs)
"""
import argparse
import os
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--notebook", default="notebook/A2.ipynb")
    ap.add_argument("--timeout", type=int, default=900, help="per-cell timeout in seconds")
    args = ap.parse_args()
    root = Path(__file__).resolve().parents[1]
    os.environ["PYTHONPATH"] = str(root / "src") + os.pathsep + os.environ.get("PYTHONPATH", "")
    nb = nbformat.read(root / args.notebook, as_version=4)
    NotebookClient(nb, timeout=args.timeout, kernel_name="python3",
                   resources={"metadata": {"path": str(root)}}).execute()
    nbformat.write(nb, root / args.notebook)
    print("executed", args.notebook)
    sys.exit(0)
