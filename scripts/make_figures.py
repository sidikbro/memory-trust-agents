"""Tables (results/summary/*.csv, summary.md) and figures (figures/*.png) from the result files.

    python scripts/make_figures.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib  # noqa: E402
matplotlib.use("Agg")

from a2.analysis import all_figures, load, tables, write_tables  # noqa: E402

if __name__ == "__main__":
    D = load("results")
    t = tables(D)
    write_tables(t, "results/summary")
    for p in all_figures(D, "figures"):
        print("wrote", p)
    print(Path("results/summary/summary.md").read_text())
