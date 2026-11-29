"""Python against R, every committed output, cell by cell.

R/safe_lead.R rebuilds the checkpoints from the shared prepared events and
recomputes every table. Each pair must have the same rows (after sorting on
its key columns) and agree within 1e-9 on every numeric cell and exactly on
every text and integer cell; a missing value must be missing in both.

Bootstrap interval endpoints are the exception (python/09_uncertainty.py and
its R twin draw different random numbers, so they cannot match draw for
draw). Their point estimates are held to 1e-9 like every other cell; their
endpoints are held to the tolerances in BOOT_TOL, set from the spread
between five Python reruns with other seeds (November 28, 2026: calibration
ratio endpoints moved by up to 3.0% relative, safe-lead endpoints by up to
2 points). Exit status 1 on any difference.
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
TOL = 1e-9

PAIRS = {
    "checkpoint_summary": ["league", "year"],
    "comeback_counts": ["league", "era", "T", "lead"],
    "safe_leads": ["league", "era", "T", "q"],
    "situations": ["league", "situation", "era"],
    "situation_change": ["league", "situation"],
    "brownian_fits": ["league", "unit", "label"],
    "brownian_safe_leads": ["league", "era", "T", "q"],
    "brownian_calibration": ["league", "era", "t_band", "lead_band"],
    "brownian_q4_fan": ["league", "era"],
    "brownian_calibration_pooled": ["league", "t_band", "lead_band"],
    "q4_era_steps": ["league", "from_era"],
    "q4_trend_test": ["league", "model"],
    "robustness_grid": ["league", "T", "lead_lo", "lead_hi"],
    "calibration_bootstrap": ["league", "row"],
    "safe_lead_bootstrap": ["league", "era", "T", "q"],
}
# (table, column): ("rel" or "abs", tolerance) for bootstrap endpoints.
BOOT_TOL = {
    ("calibration_bootstrap", "ratio_lo"): ("rel", 0.05),
    ("calibration_bootstrap", "ratio_hi"): ("rel", 0.05),
    ("safe_lead_bootstrap", "boot_lo"): ("abs", 3),
    ("safe_lead_bootstrap", "boot_hi"): ("abs", 3),
    ("safe_lead_bootstrap", "share_no_safe_lead"): ("abs", 0.01),
}


def compare(name: str, keys: list[str]) -> list[str]:
    py = pl.read_csv(OUT / f"{name}.csv", infer_schema_length=None)
    r = pl.read_csv(OUT / f"{name}_r.csv", infer_schema_length=None, null_values=["NA"])
    if py.columns != r.columns:
        return [f"{name}: columns differ: {py.columns} vs {r.columns}"]
    if py.height != r.height:
        return [f"{name}: {py.height} rows vs {r.height}"]
    py = py.sort(keys, nulls_last=True)
    r = r.sort(keys, nulls_last=True)
    fails = []
    for c in py.columns:
        a, b = py[c], r[c]
        if (a.is_null() != b.is_null()).any():
            fails.append(f"{name}.{c}: missing in one language only")
            continue
        if (name, c) in BOOT_TOL:
            kind, tol = BOOT_TOL[(name, c)]
            a, b = a.cast(pl.Float64), b.cast(pl.Float64)
            d = (a - b).abs() / (b.abs() if kind == "rel" else 1)
            worst = d.max()
            if worst is not None and worst > tol:
                fails.append(f"{name}.{c}: bootstrap endpoint differs by {worst:.3g} "
                             f"({kind}, tolerance {tol})")
            continue
        if a.dtype.is_float() or b.dtype.is_float():
            d = (a.cast(pl.Float64) - b.cast(pl.Float64)).abs().max()
            if d is not None and d > TOL:
                fails.append(f"{name}.{c}: max difference {d:.3g}")
        elif not (a.cast(pl.Utf8) == b.cast(pl.Utf8)).fill_null(True).all():
            fails.append(f"{name}.{c}: values differ")
    return fails


def main() -> int:
    fails = []
    cells = 0
    for name, keys in PAIRS.items():
        fails += compare(name, keys)
        df = pl.read_csv(OUT / f"{name}.csv")
        cells += df.height * df.width
    for f in fails:
        print("FAIL", f)
    print("RECONCILE", "FAILED" if fails else f"PASSED: {len(PAIRS)} tables, {cells:,} cells")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
