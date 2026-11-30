"""Tests and intervals added after the outside review of November 28, 2026.

1. Is the NBA's fourth-quarter rise a step or a steady climb? For the
   "start of Q4, up 10-14" situation (one row per game), logistic models of
   comeback on era: no change, a linear trend over the six eras, one step at
   the era with the largest rise over its neighbor, and one rate per era.
   Likelihood-ratio tests say which the data can tell apart. The neighbor
   steps get Newcombe intervals, and a Bonferroni-adjusted pair
   (change_lo_adj, change_hi_adj) for picking one of the league's steps
   after looking (two-sided 95%, z = qnorm(1 - 0.05 / (2 x steps))).
2. Does the rise depend on the exact situation chosen? The same first-era
   against last-era comparison at five times (14:00 to 10:00 left in the
   NBA) and four lead bands: 20 neighboring specifications.
3. The model's calibration ratios (observed comebacks over predicted)
   quoted in the README and story, with 95% intervals from resampling games,
   because one game contributes many checkpoint rows. Sigma is held at its
   era fit, so the interval covers the observed counts' game-to-game
   variation, not the fit of sigma. A per-game version, one row per game at
   1:00 left, goes with the last-minute ratio.
4. The observed 1% safe lead in each README cell, with a 95% interval from
   resampling games (one row per game at a checkpoint), each draw smoothed
   by PAVA as in 02_empirical.py. A draw in which no lead is safe counts as
   above every lead; "n/c" (upper end missing) means more than 2.5% of draws
   had no safe lead.

Bootstrap intervals use lib.BOOT_B draws, seed lib.BOOT_SEED, and the
inverted-CDF quantile (R type 1). R/safe_lead.R draws its own; the two agree
on point estimates exactly and on endpoints within the tolerances stated in
python/04_reconcile.py.

Writes (committed): output/q4_era_steps.csv, output/q4_trend_test.csv,
output/robustness_grid.csv, output/calibration_bootstrap.csv,
output/safe_lead_bootstrap.csv. --check recomputes all five and fails on any
difference.
"""
from __future__ import annotations

import argparse
import math
import sys
from statistics import NormalDist
from pathlib import Path

import numpy as np
import polars as pl
from scipy.stats import chi2

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

OUT = lib.ROOT / "output"
STEPS = OUT / "q4_era_steps.csv"
TREND = OUT / "q4_trend_test.csv"
GRID = OUT / "robustness_grid.csv"
CALBOOT = OUT / "calibration_bootstrap.csv"
SAFEBOOT = OUT / "safe_lead_bootstrap.csv"
Q4 = "start of Q4, up 10-14"
GRID_T = [840, 780, 720, 660, 600]
GRID_BANDS = [(8, 12), (9, 15), (10, 14), (12, 16)]
SAFE_T = {"nba": [720, 360, 180, 60, 30], "wnba": [600, 360, 180, 60, 30]}
# (label, league, lowest T, highest T, lowest lead, highest lead): the
# calibration rows the text quotes. T bounds follow 03_brownian.py's bands
# (lower end open).
CAL_ROWS = [
    ("last minute, up 7-10, every checkpoint", "nba", 0, 60, 7, 10),
    ("1:00 left, up 7-10, one row per game", "nba", 59, 60, 7, 10),
    ("6 to 12 minutes left, up 16+, every checkpoint", "nba", 360, 720, 16, 99),
]


def q4_games(cps: pl.DataFrame, league: str) -> pl.DataFrame:
    _, t_nba, t_wnba, a, b = next(s for s in lib.SITUATIONS if s[0] == Q4)
    T = t_nba if league == "nba" else t_wnba
    return cps.filter((pl.col("league") == league) & (pl.col("T") == T)
                      & pl.col("lead").is_between(a, b)).select("era", "comeback")


def era_steps(cps: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for league in ("nba", "wnba"):
        x = (q4_games(cps, league).group_by("era")
             .agg(n=pl.len(), k=pl.col("comeback").sum()).sort("era"))
        z_adj = NormalDist().inv_cdf(1 - 0.05 / (2 * (x.height - 1)))
        for i in range(1, x.height):
            f, t = x.row(i - 1, named=True), x.row(i, named=True)
            d, lo, hi = lib.newcombe(t["k"], t["n"], f["k"], f["n"])
            _, lo_a, hi_a = lib.newcombe(t["k"], t["n"], f["k"], f["n"], z_adj)
            rows.append({"league": league, "from_era": f["era"], "to_era": t["era"],
                         "from_rate": f["k"] / f["n"], "to_rate": t["k"] / t["n"],
                         "change": d, "change_lo": lo, "change_hi": hi,
                         "change_lo_adj": lo_a, "change_hi_adj": hi_a})
    return pl.DataFrame(rows).with_columns(pl.col(pl.Float64).round(12))


def trend_test(cps: pl.DataFrame, steps: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for league in ("nba", "wnba"):
        g = q4_games(cps, league)
        eras = sorted(g["era"].unique().to_list())
        e = g["era"].replace_strict({v: i for i, v in enumerate(eras)}).to_numpy().astype(float)
        y = g["comeback"].to_numpy().astype(float)
        one = np.ones(len(y))
        s = steps.filter(pl.col("league") == league)
        step_era = s.sort("change", descending=True)["to_era"][0]
        j = eras.index(step_era)
        designs = {
            "no change": (np.column_stack([one]), None),
            "linear trend over eras": (np.column_stack([one, e]), None),
            "one step": (np.column_stack([one, (e >= j).astype(float)]), step_era),
            "one rate per era": (np.column_stack([one] + [(e == i).astype(float)
                                                          for i in range(1, len(eras))]), None),
        }
        fitted = {}
        for name, (X, se_) in designs.items():
            beta, ll, _ = lib.logit_fit(X, y)
            fitted[name] = (X.shape[1], ll, beta, X)
        k0, ll0 = fitted["no change"][:2]
        ks, lls = fitted["one rate per era"][:2]
        for name, (k, ll, beta, X) in fitted.items():
            r = {"league": league, "model": name, "step_era": designs[name][1],
                 "n_games": len(y), "n_params": k, "loglik": ll,
                 "lr_vs_no_change": None, "p_vs_no_change": None,
                 "lr_per_era_vs_this": None, "p_per_era_vs_this": None,
                 "slope": None, "slope_lo": None, "slope_hi": None}
            if k > k0:
                r["lr_vs_no_change"] = 2 * (ll - ll0)
                r["p_vs_no_change"] = float(chi2.sf(2 * (ll - ll0), k - k0))
            if k < ks:
                r["lr_per_era_vs_this"] = 2 * (lls - ll)
                r["p_per_era_vs_this"] = float(chi2.sf(2 * (lls - ll), ks - k))
            if name == "linear trend over eras":
                p = 1 / (1 + np.exp(-(X @ beta)))
                cov = np.linalg.inv((X * (p * (1 - p))[:, None]).T @ X)
                se = math.sqrt(cov[1, 1])
                r["slope"], r["slope_lo"], r["slope_hi"] = (
                    float(beta[1]), float(beta[1] - lib.Z95 * se), float(beta[1] + lib.Z95 * se))
            rows.append(r)
    schema = {"league": pl.Utf8, "model": pl.Utf8, "step_era": pl.Utf8, "n_games": pl.Int64,
              "n_params": pl.Int64, "loglik": pl.Float64, "lr_vs_no_change": pl.Float64,
              "p_vs_no_change": pl.Float64, "lr_per_era_vs_this": pl.Float64,
              "p_per_era_vs_this": pl.Float64, "slope": pl.Float64, "slope_lo": pl.Float64,
              "slope_hi": pl.Float64}
    return pl.DataFrame(rows, schema=schema).with_columns(pl.col(pl.Float64).round(10))


def grid(cps: pl.DataFrame) -> pl.DataFrame:
    nba = cps.filter(pl.col("league") == "nba")
    eras = sorted(nba["era"].unique().to_list())
    rows = []
    for T in GRID_T:
        at = nba.filter(pl.col("T") == T)
        for a, b in GRID_BANDS:
            x = at.filter(pl.col("lead").is_between(a, b))
            f = x.filter(pl.col("era") == eras[0])
            l = x.filter(pl.col("era") == eras[-1])
            n1, k1, n2, k2 = f.height, int(f["comeback"].sum()), l.height, int(l["comeback"].sum())
            d, lo, hi = lib.newcombe(k2, n2, k1, n1)
            rows.append({"league": "nba", "T": T, "lead_lo": a, "lead_hi": b,
                         "first_n": n1, "first_k": k1, "last_n": n2, "last_k": k2,
                         "first_rate": k1 / n1, "last_rate": k2 / n2,
                         "change": d, "change_lo": lo, "change_hi": hi})
    return pl.DataFrame(rows).with_columns(pl.col(pl.Float64).round(12))


def boot_ratio(rng: np.random.Generator, k: np.ndarray, p: np.ndarray) -> np.ndarray:
    """B game-resampled values of sum(k) / sum(p); k and p are per game."""
    G, out, done = len(k), [], 0
    while done < lib.BOOT_B:
        m = min(500, lib.BOOT_B - done)
        w = rng.multinomial(G, np.full(G, 1 / G), size=m)
        out.append((w @ k) / (w @ p))
        done += m
    return np.concatenate(out)


def calibration_boot(cps: pl.DataFrame, fits: pl.DataFrame, rng: np.random.Generator) -> pl.DataFrame:
    sig = fits.filter(pl.col("unit") == "era").select(
        "league", pl.col("label").alias("era"), "sigma")
    rows = []
    for label, league, t0, t1, l0, l1 in CAL_ROWS:
        c = (cps.filter((pl.col("league") == league) & (pl.col("T") > t0) & (pl.col("T") <= t1)
                        & pl.col("lead").is_between(l0, l1))
                .join(sig, on=["league", "era"]))
        z = (c["lead"] / (c["sigma"] * (c["T"] / 60).sqrt())).to_numpy()
        c = c.with_columns(pred=pl.Series(lib.ndtr(-z)))
        g = c.group_by("gameId").agg(k=pl.col("comeback").sum(), p=pl.col("pred").sum()).sort("gameId")
        k, p = g["k"].to_numpy().astype(float), g["p"].to_numpy()
        draws = boot_ratio(rng, k, p)
        rows.append({"league": league, "row": label, "n_rows": c.height, "n_games": g.height,
                     "comeback_rows": int(c["comeback"].sum()),
                     "comeback_games": int((g["k"] > 0).sum()),
                     "observed": float(c["comeback"].mean()), "predicted": float(c["pred"].mean()),
                     "ratio": float(k.sum() / p.sum()),
                     "ratio_lo": lib.boot_quantile(draws, 0.025),
                     "ratio_hi": lib.boot_quantile(draws, 0.975)})
    return pl.DataFrame(rows).with_columns(pl.col(pl.Float64).round(10))


def safe_from_counts(leads: np.ndarray, n: np.ndarray, k: np.ndarray, q: float) -> float:
    keep = n > 0
    L, nn, kk = leads[keep], n[keep], k[keep]
    fit = lib.pava_nonincreasing((kk / nn).tolist(), nn.tolist())
    s = lib.safe_lead(L.tolist(), fit, q)
    return math.inf if s is None else float(s)


def safe_boot(cps: pl.DataFrame, rng: np.random.Generator, q: float = 0.01) -> pl.DataFrame:
    rows = []
    for league in ("nba", "wnba"):
        lg = cps.filter(pl.col("league") == league)
        for era in sorted(lg["era"].unique().to_list()):
            for T in SAFE_T[league]:
                c = (lg.filter((pl.col("era") == era) & (pl.col("T") == T))
                       .group_by("lead", "comeback").agg(m=pl.len()).sort("lead", "comeback"))
                cat_lead = c["lead"].to_numpy()
                cat_cb = c["comeback"].to_numpy()
                m = c["m"].to_numpy()
                N = int(m.sum())
                leads = np.unique(cat_lead)
                idx = np.searchsorted(leads, cat_lead)

                def per_lead(counts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
                    n = np.bincount(idx, weights=counts, minlength=len(leads))
                    k = np.bincount(idx, weights=counts * cat_cb, minlength=len(leads))
                    return n, k
                point = safe_from_counts(leads, *per_lead(m.astype(float)), q)
                w = rng.multinomial(N, m / N, size=lib.BOOT_B).astype(float)
                draws = np.array([safe_from_counts(leads, *per_lead(wi), q) for wi in w])
                lo, hi = lib.boot_quantile(draws, 0.025), lib.boot_quantile(draws, 0.975)
                rows.append({"league": league, "era": era, "T": T, "q": q, "n_games": N,
                             "safe_lead": None if math.isinf(point) else int(point),
                             "boot_lo": None if math.isinf(lo) else int(lo),
                             "boot_hi": None if math.isinf(hi) else int(hi),
                             "share_no_safe_lead": float(np.isinf(draws).mean())})
    schema = {"league": pl.Utf8, "era": pl.Utf8, "T": pl.Int64, "q": pl.Float64,
              "n_games": pl.Int64, "safe_lead": pl.Int64, "boot_lo": pl.Int64,
              "boot_hi": pl.Int64, "share_no_safe_lead": pl.Float64}
    return pl.DataFrame(rows, schema=schema)


def compute(cps: pl.DataFrame, fits: pl.DataFrame):
    rng = np.random.default_rng(lib.BOOT_SEED)
    steps = era_steps(cps)
    return {STEPS: steps, TREND: trend_test(cps, steps), GRID: grid(cps),
            CALBOOT: calibration_boot(cps, fits, rng), SAFEBOOT: safe_boot(cps, rng)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    cps = pl.read_parquet(lib.ROOT / "data" / "checkpoints.parquet")
    fits = pl.read_csv(OUT / "brownian_fits.csv")
    tables = compute(cps, fits)
    if args.check:
        fails = [p.name for p, df in tables.items()
                 if not lib.frames_match(df, pl.read_csv(p, schema_overrides=df.schema,
                                                         null_values=[""]))]
        for f in fails:
            print("FAIL", f, "differs from a fresh build")
        print("UNCERTAINTY", "FAILED" if fails else f"PASSED: {len(tables)} tables")
        return 1 if fails else 0
    for p, df in tables.items():
        df.write_csv(p)
        with pl.Config(tbl_rows=100, tbl_width_chars=250, tbl_cols=20):
            print(p.name)
            print(df)
    return 0


if __name__ == "__main__":
    sys.exit(main())
