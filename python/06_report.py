"""Write the README's results section from the output tables, so no number in
it is typed by hand. Replaces the text between <!-- gen:results --> and
<!-- /gen:results -->. --check fails if the README is out of date.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import importlib.util

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
README = ROOT / "README.md"
START, END = "<!-- gen:results -->", "<!-- /gen:results -->"
LEAGUE = {"nba": "NBA", "wnba": "WNBA"}
Q4 = {"nba": 720, "wnba": 600}


def pct(x: float, digits: int = 1) -> str:
    return f"{100 * x:.{digits}f}%"


def pts(x: float) -> str:
    return f"{100 * x:+.1f}"


def mmss(T: int) -> str:
    return f"{T // 60}:{T % 60:02d}"


def pval(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.2f}"


def boot_tol() -> dict:
    """The reconcile gate's bootstrap tolerances, so the README states the
    ones the gate applies."""
    spec = importlib.util.spec_from_file_location("reconcile", ROOT / "python" / "04_reconcile.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.BOOT_TOL


def load_lib():
    spec = importlib.util.spec_from_file_location("safe_lead_lib", ROOT / "python" / "lib.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def lib_b(sboot: pl.DataFrame) -> str:
    return f"{load_lib().BOOT_B:,}"


def lo_pts(x: float) -> str:
    """A lower bound in points, with a second decimal when one decimal would
    round it to zero."""
    return f"{100 * x:+.2f}" if abs(100 * x) < 0.05 else pts(x)


def end_pts(x: float) -> str:
    """An interval end in points, with three decimals when one decimal would
    print a nonzero value as -0.0 or +0.0, so an end that only just crosses
    zero shows its sign."""
    return f"{100 * x:+.3f}" if x != 0 and abs(100 * x) < 0.05 else pts(x)


def step_survives_adjustment(big: dict) -> bool:
    """Whether the largest neighbor-era step still excludes zero after the
    Bonferroni adjustment in q4_era_steps.csv (change_lo_adj, change_hi_adj,
    written by 09_uncertainty.py)."""
    return big["change_lo_adj"] > 0 or big["change_hi_adj"] < 0


def era_ratios(cal: pl.DataFrame, t_band: str, lead_band: str) -> list[tuple[str, float]]:
    """Observed over predicted comeback rate by NBA era for one band, each
    era's rates weighted by its checkpoints."""
    r = (cal.filter((pl.col("league") == "nba") & (pl.col("t_band") == t_band)
                    & (pl.col("lead_band") == lead_band))
            .group_by("era")
            .agg(ratio=(pl.col("observed") * pl.col("n")).sum()
                 / (pl.col("predicted") * pl.col("n")).sum())
            .sort("era"))
    return list(r.iter_rows())


def results() -> str:
    cov = pl.read_csv(OUT / "coverage.csv")
    sit = pl.read_csv(OUT / "situations.csv")
    chg = pl.read_csv(OUT / "situation_change.csv")
    fits = pl.read_csv(OUT / "brownian_fits.csv")
    safe = pl.read_csv(OUT / "safe_leads.csv", null_values=[""])
    bsafe = pl.read_csv(OUT / "brownian_safe_leads.csv")
    cal = pl.read_csv(OUT / "brownian_calibration.csv")
    steps = pl.read_csv(OUT / "q4_era_steps.csv")
    trend = pl.read_csv(OUT / "q4_trend_test.csv", null_values=[""])
    grid = pl.read_csv(OUT / "robustness_grid.csv")
    cboot = pl.read_csv(OUT / "calibration_bootstrap.csv")
    sboot = pl.read_csv(OUT / "safe_lead_bootstrap.csv", null_values=[""])
    tol = boot_tol()

    used = cov.group_by("league").agg(pl.col("games_used").sum(),
                                      out=pl.sum_horizontal("final_mismatch", "stamp_jump",
                                                            "no_events", "no_gamelog").sum(),
                                      failed=pl.sum_horizontal("final_mismatch",
                                                               "stamp_jump").sum(),
                                      missing=pl.sum_horizontal("no_events",
                                                                "no_gamelog").sum())
    u = {r["league"]: r for r in used.iter_rows(named=True)}
    seasons = {lg: cov.filter(pl.col("league") == lg)["season"].to_list() for lg in LEAGUE}
    lines = [
        f"Coverage: {u['nba']['games_used']:,} NBA games ({seasons['nba'][0]} to "
        f"{seasons['nba'][-1]}) and {u['wnba']['games_used']:,} WNBA games "
        f"({seasons['wnba'][0]} to {seasons['wnba'][-1]}), every regular-season game whose "
        "final score matches LeagueGameLog and whose running score never jumps by more than "
        f"one basket. {u['nba']['out']} NBA and {u['wnba']['out']} WNBA games are left out: "
        f"{u['nba']['failed']} and {u['wnba']['failed']} fail those checks, and "
        f"{u['nba']['missing']} and {u['wnba']['missing']} have no play-by-play or game-log "
        "record (per season in `output/coverage.csv`). Every table below "
        "is computed twice, in Python and in R from the same events, and the two agree on "
        "every cell (`python/04_reconcile.py`), except the ends of the intervals from "
        "resampling games: each language draws its own random games, so those ends agree "
        f"within {tol[('calibration_bootstrap', 'ratio_lo')][1]:.0%} for the model ratios and "
        f"{tol[('safe_lead_bootstrap', 'boot_lo')][1]} points for the safe leads, while their "
        "point estimates agree exactly.",
        "",
        "### 1. How often a fixed lead is lost, then and now",
        "",
        "Share of games the trailing team won, first five-season era against the last, "
        "with the change in percentage points and its 95% Newcombe interval (in brackets: "
        "Bonferroni-adjusted for all 12 comparisons):",
        "",
        "| Situation | League | First era | Last era | Change (points) |",
        "|---|---|---|---|---|",
    ]
    for r in chg.iter_rows(named=True):
        lines.append(
            f"| {r['situation']} | {LEAGUE[r['league']]} | {pct(r['first_rate'])} | "
            f"{pct(r['last_rate'])} | {pts(r['change'])} ({end_pts(r['change_lo'])} to "
            f"{end_pts(r['change_hi'])}) [{end_pts(r['change_lo_adj'])} to "
            f"{end_pts(r['change_hi_adj'])}] |")
    nba = chg.filter(pl.col("league") == "nba")
    plain = nba.filter(pl.col("change_lo") > 0)["situation"].to_list()
    adj = nba.filter(pl.col("change_lo_adj") > 0)["situation"].to_list()
    wn = chg.filter((pl.col("league") == "wnba") & (pl.col("change_lo") > 0)).height
    q4 = sit.filter((pl.col("situation") == "start of Q4, up 10-14") & (pl.col("league") == "nba")).sort("era")
    ns = steps.filter(pl.col("league") == "nba").sort("from_era")
    big = ns.sort("change", descending=True).row(0, named=True)
    first = ns.row(0, named=True)
    tr = {(r["league"], r["model"]): r for r in trend.iter_rows(named=True)}
    lin, stp, sat0 = (tr[("nba", m)] for m in ("linear trend over eras", "one step", "no change"))
    wlin = tr[("wnba", "linear trend over eras")]

    def ci(r: dict, a: str = "change_lo", b: str = "change_hi") -> str:
        return f"{pts(r[a])} to {pts(r[b])}"
    g_up = grid.filter(pl.col("change_lo") > 0).height
    g_lo = grid.sort("change").row(0, named=True)
    g_hi = grid.sort("change").row(-1, named=True)
    times = sorted(grid["T"].unique().to_list(), reverse=True)
    bands = grid.select("lead_lo", "lead_hi").unique().sort("lead_lo", "lead_hi").rows()
    size = (sit.filter(pl.col("league") == "wnba")["n"].sum()
            / sit.filter(pl.col("league") == "nba")["n"].sum())
    # The largest step was picked after looking, so say whether it would
    # survive an adjustment for picking it from all the neighbor steps.
    big_note = ""
    if 0 < big["change_lo"] < 0.005:
        big_note = ", which only just excludes zero"
        if not step_survives_adjustment(big):
            big_note += (" and would not survive an adjustment for picking the largest of "
                         f"{ns.height} steps (adjusted interval {pts(big['change_lo_adj'])} to "
                         f"{pts(big['change_hi_adj'])})")
    # WNBA: does each situation's interval contain the NBA's change there?
    wq = chg.filter((pl.col("league") == "wnba") & (pl.col("situation") == q4["situation"][0])).row(0, named=True)
    nq = chg.filter((pl.col("league") == "nba") & (pl.col("situation") == q4["situation"][0])).row(0, named=True)
    others = [(w, chg.filter((pl.col("league") == "nba") & (pl.col("situation") == w["situation"])).row(0, named=True))
              for w in chg.filter((pl.col("league") == "wnba")
                                  & (pl.col("situation") != q4["situation"][0])).iter_rows(named=True)]
    holds = sum(w["change_lo"] <= n["change"] <= w["change_hi"] for w, n in others)
    q4_in = wq["change_lo"] <= nq["change"] <= wq["change_hi"]
    q4_adj_in = wq["change_lo_adj"] <= nq["change"] <= wq["change_hi_adj"]
    if q4_in:
        wnba_q4 = (f"entering the fourth up 10 to 14, its interval ({ci(wq)}) contains a rise as "
                   f"large as the NBA's {pts(nq['change'])}")
    else:
        wnba_q4 = (f"entering the fourth up 10 to 14, its unadjusted interval ({ci(wq)}) just "
                   f"excludes a rise as large as the NBA's {pts(nq['change'])}, but the adjusted "
                   f"interval ({ci(wq, 'change_lo_adj', 'change_hi_adj')}) "
                   f"{'does not' if q4_adj_in else 'excludes it too'}")
    wnba_rest = (f"in {'each' if holds == len(others) else f'{holds}'} of the other "
                 f"{len(others)} situations, the WNBA interval contains the NBA's change in that "
                 "same situation")
    lines += [
        "",
        f"In the NBA, {len(plain)} of 6 situations show a rise whose interval excludes zero "
        f"({'; '.join(plain)}); after the adjustment, {len(adj)} remains"
        f"{'' if len(adj) == 1 else 's'} ({'; '.join(adj)}). A 10 to 14 point lead entering "
        f"the fourth quarter was lost {pct(q4['rate'][0])} of the time in {q4['era'][0]} and "
        f"{pct(q4['rate'][-1])} in {q4['era'][-1]}. Across the six eras, a linear trend in the "
        f"log odds ({lin['slope']:+.3f} per era, 95% {lin['slope_lo']:+.3f} to "
        f"{lin['slope_hi']:+.3f}) fits better than no change (likelihood-ratio test, "
        f"{pval(lin['p_vs_no_change'])}). The largest move between neighboring eras is into "
        f"{big['to_era']} ({pct(big['from_rate'])} to {pct(big['to_rate'])}, {pts(big['change'])} "
        f"points, 95% {lo_pts(big['change_lo'])} to {pts(big['change_hi'])}{big_note}), and the move into {first['to_era']} is "
        f"{'nearly as large' if first['change'] > big['change'] / 2 else 'smaller'} "
        f"({pts(first['change'])}, {ci(first)}). One step into {stp['step_era']} fits "
        f"{'no better than' if stp['loglik'] <= lin['loglik'] else 'about as well as'} the "
        f"steady trend (log-likelihood {stp['loglik']:.2f} against {lin['loglik']:.2f}), and a "
        f"separate rate for every era is no clear gain over either ({pval(lin['p_per_era_vs_this'])} "
        f"against the trend, {pval(stp['p_per_era_vs_this'])} against the step), so these games "
        "cannot tell a step from a steady rise (`output/q4_trend_test.csv`). The rise does not "
        f"depend on the exact situation: at {len(times)} times ({mmss(times[0])} to "
        f"{mmss(times[-1])} left) and {len(bands)} lead bands "
        f"({', '.join(f'{a}-{b}' for a, b in bands[:-1])}, and {bands[-1][0]}-{bands[-1][1]}), "
        f"{g_up} of {grid.height} first-against-last comparisons show a rise whose 95% interval "
        f"is above zero (smallest {pts(g_lo['change'])}, {ci(g_lo)}; largest "
        f"{pts(g_hi['change'])}, {ci(g_hi)}; `output/robustness_grid.csv`). "
        f"In the WNBA, {wn} of 6 situations show a change whose interval excludes zero; its "
        f"samples in these situations are {size:.0%} the size of the NBA's. {wnba_q4[0].upper()}"
        f"{wnba_q4[1:]}. {wnba_rest[0].upper()}{wnba_rest[1:]} (a linear trend over its eras: "
        f"{pval(wlin['p_vs_no_change'])}).",
        "",
        "![Comebacks from 10-14 entering the fourth quarter](figures/fig1_q4_comebacks_py.png)",
        "",
        "### 2. Safe leads (comeback rate of 1% or less)",
        "",
        "Observed (PAVA-smoothed) 1% safe lead, with a 95% interval from resampling games "
        f"({lib_b(sboot)} draws, each smoothed the same way)"
        + (". \"n/c\" means more than 2.5% of draws found no safe lead"
           if sboot["boot_hi"].null_count() else "")
        + ". The interval describes this estimator, which moves in whole points and can sit "
        "at one end of its interval. The Wilson range of each safe lead's PAVA block, shown "
        "here before November 28, 2026, is still in `output/safe_leads.csv`, but it is not a "
        "confidence interval: a block pools larger leads with the safe lead, so its upper "
        "bound does not bound the comeback rate at the safe lead itself.",
        "",
    ]
    for lg in LEAGUE:
        times = [Q4[lg], 360, 180, 60, 30]
        lines += [f"**{LEAGUE[lg]}**", "",
                  "| Era | " + " | ".join(f"{mmss(t)} left" for t in times) + " |",
                  "|---|" + "---|" * len(times)]
        s = sboot.filter((pl.col("league") == lg) & (pl.col("q") == 0.01))
        for era in sorted(s["era"].unique().to_list()):
            cells = []
            for t in times:
                r = s.filter((pl.col("era") == era) & (pl.col("T") == t)).row(0, named=True)
                hi = "n/c" if r["boot_hi"] is None else r["boot_hi"]
                cells.append(f"{r['safe_lead']} ({r['boot_lo']} to {hi})")
            lines.append(f"| {era} | " + " | ".join(cells) + " |")
        lines.append("")
    # Each bootstrap safe lead must be the published point estimate.
    chk = sboot.join(safe.select("league", "era", "T", "q", pl.col("safe_lead").alias("pub")),
                     on=["league", "era", "T", "q"])
    if (chk["safe_lead"] != chk["pub"]).any():
        raise SystemExit("safe_lead_bootstrap.csv and safe_leads.csv disagree on a safe lead")
    lines += [
        "Single cells are noisy (a lead safe at 6:00 can read lower than at 3:00), because "
        "the 1% tail rests on a few hundred games per cell; the era comparison in section 1 "
        "uses the far denser middle of the distribution for that reason.",
        "",
        "![1% safe lead by time left](figures/fig3_safe_lead_curve_py.png)",
        "",
        "### 3. The Brownian-motion model, and where it fails",
        "",
        "Fitted margin volatility, sigma, in points per square-root minute (95% interval, "
        "game-clustered), and the model's 1% safe lead at the start of the fourth quarter:",
        "",
        "| League | Era | sigma | 1% safe lead at the start of Q4 |",
        "|---|---|---|---|",
    ]
    for r in fits.filter(pl.col("unit") == "era").sort("league", "label").iter_rows(named=True):
        b = bsafe.filter((pl.col("league") == r["league"]) & (pl.col("era") == r["label"])
                         & (pl.col("q") == 0.01) & (pl.col("T") == Q4[r["league"]])).row(0, named=True)
        lines.append(f"| {LEAGUE[r['league']]} | {r['label']} | {r['sigma']:.2f} "
                     f"({r['sigma_lo']:.2f} to {r['sigma_hi']:.2f}) | {b['safe_lead']:.1f} "
                     f"({b['safe_lead_lo']:.1f} to {b['safe_lead_hi']:.1f}) |")
    pooled = (cal.group_by("league", "t_band", "lead_band")
                 .agg(n=pl.col("n").sum(), obs=(pl.col("observed") * pl.col("n")).sum(),
                      pred=(pl.col("predicted") * pl.col("n")).sum())
                 .with_columns(obs=pl.col("obs") / pl.col("n"), pred=pl.col("pred") / pl.col("n")))
    late = pooled.filter((pl.col("league") == "nba") & (pl.col("t_band") == "0-60s")
                         & (pl.col("lead_band") == "7-10")).row(0, named=True)
    cb = {r["row"]: r for r in cboot.iter_rows(named=True)}
    lb = cb["last minute, up 7-10, every checkpoint"]
    pg = cb["1:00 left, up 7-10, one row per game"]
    bg = cb["6 to 12 minutes left, up 16+, every checkpoint"]
    if abs(lb["ratio"] - late["obs"] / late["pred"]) > 1e-6:
        raise SystemExit("calibration_bootstrap.csv and the pooled calibration disagree")
    mid = pooled.filter((pl.col("league") == "nba") & (pl.col("t_band") == "360-720s")
                        & (pl.col("lead_band") == "16+")).row(0, named=True)
    # The pooled 0.69 mixes eras; the text below names the eras where the
    # model overstates (ratio under 0.9) and the one where it was close.
    # Stop if the pattern changes, so the sentence cannot drift from the data.
    ers = era_ratios(cal, "360-720s", "16+")
    over = [e for e, r in ers if r < 0.9]
    if not (ers[0][1] >= 0.9 and over == [e for e, _ in ers[1:]]):
        raise SystemExit(f"per-era model ratios changed pattern: {ers}")
    nf = fits.filter((pl.col("league") == "nba") & (pl.col("unit") == "era")).sort("label")
    wf = fits.filter((pl.col("league") == "wnba") & (pl.col("unit") == "era")).sort("label")

    def overlap(f: pl.DataFrame) -> str:
        apart = f["sigma_hi"][0] < f["sigma_lo"][-1] or f["sigma_hi"][-1] < f["sigma_lo"][0]
        return "do not overlap" if apart else "overlap"
    lines += [
        "",
        f"NBA sigma went from {nf['sigma'][0]:.2f} to {nf['sigma'][-1]:.2f}, and the "
        f"intervals of the first and last eras {overlap(nf)}; in the WNBA "
        f"({wf['sigma'][0]:.2f} to {wf['sigma'][-1]:.2f}) they {overlap(wf)}. The model is a smooth summary, not a calculator for the endgame. In "
        "the NBA's last minute, leads of 7 to 10 are overturned at "
        f"{pct(late['obs'], 2)} of checkpoint readings against the model's {pct(late['pred'], 2)} "
        f"({late['obs'] / late['pred']:.1f} times as often; 95% interval {lb['ratio_lo']:.1f} to "
        f"{lb['ratio_hi']:.1f}, resampling games). A game is read every 5 seconds there, so "
        f"those {lb['comeback_rows']} comeback readings come from only {lb['comeback_games']} of "
        f"{lb['n_games']:,} games. Counted once per game at 1:00 left, {pg['comeback_games']} of "
        f"{pg['n_games']:,} leads of 7 to 10 were lost ({pct(pg['observed'], 2)}, against the "
        f"model's {pct(pg['predicted'], 2)}: {pg['ratio']:.1f} times as often, "
        f"{pg['ratio_lo']:.1f} to {pg['ratio_hi']:.1f}). Late-game fouling, threes, and "
        "timeouts are likely causes (not tested here). With 6 to 12 minutes left, "
        f"leads of 16 or more are overturned {pct(mid['obs'], 2)} against "
        f"{pct(mid['pred'], 2)} predicted (ratio {bg['ratio']:.2f}, {bg['ratio_lo']:.2f} to "
        f"{bg['ratio_hi']:.2f}): big leads belong disproportionately to better "
        "teams, which a model with no drift ignores (an interpretation, not tested here). "
        "These ratio intervals hold sigma at its era fit, so they cover only the "
        "game-to-game variation in the comebacks, not the sampling error in sigma. "
        "The model's safe-lead intervals in the table above cover only the sampling error in "
        f"sigma, not this misfit. That {bg['ratio']:.2f} pools the eras. Era by era (point estimates "
        "only, no per-era intervals), the model overstates these comebacks in every era from "
        f"the {over[0]} era on, so its fourth-quarter safe leads for those eras likely read high; in "
        f"{ers[0][0]} it was close. "
        "Full calibration table: `output/brownian_calibration.csv`.",
        "",
        "![sigma by season](figures/fig2_sigma_by_season_py.png)",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = README.read_text()
    a, b = text.index(START) + len(START), text.index(END)
    new = text[:a] + "\n" + results() + "\n" + text[b:]
    if args.check:
        ok = new == text
        print("REPORT", "PASSED: README results match the outputs" if ok else
              "FAILED: README results are stale; run python/06_report.py")
        return 0 if ok else 1
    README.write_text(new)
    print("README results written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
