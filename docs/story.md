# How big a lead is safe, and is it still safe?

Almost every broadcast eventually asks whether a lead is safe. We can answer
that question by looking at the score at fixed moments of every
regular-season game since the late 1990s. This includes 35,492 NBA games
from 1996-97 to 2025-26 and 6,469 WNBA games from 1997 to 2026. We want to
see how often the trailing team still wins, by lead and time left, and
whether that has changed across six five-season eras. In the NBA, a lead of
10 to 14 entering the fourth quarter is lost more often. It happened 10.1%
of the time in the last five seasons compared to 5.8% in the first five.
Score margins also swing more than before. In the WNBA, the samples are too
small to say either way.

<div class="tiles">
<div class="tile"><div class="label">Fourth-quarter comebacks</div>
<div class="value">5.8% to 10.1%</div>
<div class="sub">NBA teams trailing by 10 to 14 entering the fourth quarter who won: 1996-97 to 2000-01 against 2021-22 to 2025-26.</div></div>
<div class="tile"><div class="label">The change</div>
<div class="value">+4.3 points</div>
<div class="sub">95% interval +2.0 to +6.5; +1.0 to +7.6 after adjusting for all 12 comparisons.</div></div>
<div class="tile"><div class="label">Margin volatility</div>
<div class="value">2.43 to 2.78</div>
<div class="sub">NBA sigma, in points per square-root minute, first era against last. The two 95% intervals do not overlap.</div></div>
<div class="tile"><div class="label">Last-minute leads</div>
<div class="value">4.1 times</div>
<div class="sub">How much more often NBA leads of 7 to 10 with a minute left are lost than the random-walk model predicts, one reading per game (95% interval 2.8 to 5.5, with sigma held at its fit). Per score reading over the final minute it is 6.2 times (4.2 to 8.6), but those comebacks come from only 45 games.</div></div>
</div>

<div class="eyebrow beat">The question</div>

## Two ways to measure a safe lead

The study defines a lead as safe when the trailing team comes back to win
1% of the time or less. It reads the score every five seconds over the last
two minutes of regulation and every 30 seconds before that. The study
answers in two ways, each with its own claim.

{{svg:dg1_reading_a_game|One game read the way the study reads every game: New Orleans against Cleveland on March 21, 2026. Each dot is a checkpoint, where the study records who leads and by how much. New Orleans entered the fourth quarter up 12, inside the 10 to 14 band the era comparison uses, and Cleveland won, so this game counts as one comeback in that situation.}}

The first is a count. For each lead, time left, and era, it takes the share
of games the trailing team went on to win, overtime included. These rates
are smoothed so that a bigger lead is never less safe than a smaller one,
and each comes with a 95% Wilson interval. To compare eras, the study uses
six fixed game situations where the data are dense. An example is a 10 to 14
point lead at the start of the fourth quarter. It puts a Newcombe interval
on each change. It also uses a Bonferroni adjustment for running 12
comparisons at once. The safe leads, and the model's error ratios below, get
95% intervals from resampling games, so that a game's many correlated score
readings move together.

The second is a model. Hal Stern's 1994 Brownian-motion model treats the
score margin as a random walk with one volatility, sigma, per era or season.
The model turns any lead and time left into a win chance. It provides a
smooth safe-lead curve. It makes the change in volatility one number with an
interval.

Games are included only if their play-by-play final matches the league's
game log. The running score must never jump by more than one basket on a
single row. We leave out 55 NBA and 27 WNBA games: 38 and 22 fail these
checks, and 17 and 5 have no play-by-play or game-log record. Every table was computed twice, in Python and in R, and the two
agree on every cell. The one exception is the ends of the intervals from
resampling games: each language draws its own random games, so those ends
agree within the tolerances the reconciliation states.

<div class="eyebrow beat">Then and now</div>

## A double-digit lead entering the fourth is less safe than it was

In the NBA, teams that trailed by 10 to 14 entering the fourth quarter won
5.8% of the time from 1996-97 to 2000-01 (62 of 1,064 games) and 10.1% from
2021-22 to 2025-26 (118 of 1,167). The change is 4.3 percentage points, with
a 95% interval of 2.0 to 6.5. After the adjustment for multiple comparisons,
the interval stays above zero, 1.0 to 7.6.

{{fig:fig1_q4_comebacks_py|How often the team down 10 to 14 entering the fourth quarter wins, by era, with 95% Wilson intervals. Every later NBA era sits above the first; whether the rate climbed steadily or in one step, these games cannot tell. The WNBA intervals are wide and show no trend.}}

The data show that the rate rose, not how. Across the six eras, a steady
trend fits these 6,816 games far better than no change (a likelihood-ratio
test gives p < 0.001). The largest single move between neighboring eras
was into 2016-17 to 2020-21, from 7.8% to 10.2%, and its 95% interval,
+0.03 to +4.8 points, only just excludes zero. That step is the largest of
five, picked after looking, and it would not survive an adjustment for that
choice: the adjusted interval is -0.7 to +5.5 points. The first move, into
2001-02
to 2005-06, was nearly as large: +1.8 points (-0.3 to +4.0). One step fits
no better than the steady trend, and a separate rate for each era is no
clear gain over either (p = 0.57 against the trend). So these games cannot
tell a step from a steady rise.

The rise does not hinge on the exact moment or lead band. The six
situations were picked after a first look at the data, so the study also
moved this comparison to every combination of five times, 14:00 to 10:00
left, and four lead bands (8 to 12, 9 to 15, 10 to 14, and 12 to 16). All 20 comparisons
show a rise whose 95% interval is above zero. The smallest is +2.4 points
(+0.6 to +4.2) and the largest +5.5 (+3.1 to +7.9).

Across the six NBA situations, three show a rise whose interval excludes
zero: the start of the fourth quarter up 10 to 14, 6:00 left up 10 to 14,
and 1:00 left up 5 or 6. After the adjustment, only the fourth-quarter one
remains. This study does not test why the rate rose.

The WNBA shows no clear change. None of its six situations has an interval
that excludes zero. For example, entering the fourth up 10 to 14, the
trailing team won 3.5% of the time in 1997 to 2001. It won 3.7% in 2022 to
2026. The change is +0.2 points. The interval is -4.1 to +3.9. The WNBA
samples in these situations are 18% the size of the NBA's. That unadjusted
interval just excludes a rise as large as the NBA's +4.3, but the adjusted
one, -6.8 to +5.9, does not. In each of the other five situations, the WNBA
interval contains the NBA's change in that same situation.

<div class="eyebrow beat">Safe leads</div>

## Entering an NBA fourth quarter, about 20 points is safe, give or take a few

Counting comebacks directly, the 1% safe lead at the start of the fourth
quarter was 21 points in 1996-97 to 2000-01, with a 95% interval of 17 to
21 from resampling games. It was 20 points in 2021-22 to 2025-26 (18 to
23). With 6:00 left, it was 15 (13 to 17) and then 17 (13 to 17). The
intervals overlap, so the observed safe lead itself has not detectably
moved; the era comparison above is the sharper test. Each estimate moves in
whole points and can sit at one end of its interval, and one game more or
less in the 1% tail can shift it.

{{svg:dg3_comeback_grid|How often the NBA team trailing in the fourth quarter goes on to win, by lead (rows) and minutes left (columns), smoothed so a bigger lead is never less safe. Above the red line, leads were lost 1% of the time or less. In the recent era the darker cells reach higher in most columns: the same lead is lost more often. The boxed cells are the 10 to 14 point leads entering the fourth.}}

{{fig:fig3_safe_lead_curve_py|The NBA's 1% safe lead by minutes left, first era against last. Dots are observed safe leads; dotted lines are the Brownian model's. The model's curve for the recent era sits above the early one at every time left. The title's range is the 95% interval from resampling games.}}

These single cells are noisy. The 1% tail rests on a few hundred games per
cell. This is why a lead can read safer at 6:00 than at 3:00 in some eras.
It is also why the era comparison above uses the denser middle of the
distribution instead of the safe lead itself.

<div class="eyebrow beat">The random-walk model</div>

## The margin swings more than it used to

The model provides a cleaner view of the same change. NBA sigma rose from
2.43 (95% interval 2.34 to 2.53) in 1996-97 to 2000-01. It reached 2.78
(2.68 to 2.88) in 2021-22 to 2025-26. The two intervals do not overlap.
Much of that rise came between neighboring eras: sigma was 2.55 (2.47 to
2.65) in 2011-12 to 2015-16 and 2.81 (2.71 to 2.92) in 2016-17 to 2020-21,
and those intervals do not overlap either. The model's 1% safe lead entering
the fourth quarter moved from 19.6 points (18.8 to 20.4) to 22.4 (21.6 to
23.2). Those intervals cover only the sampling error in sigma. The model
also overstates comebacks from big leads with time left (below). Era by era
(point estimates only), it does so in every era from 2001-02 to 2005-06 on,
so its safe leads for those eras likely read high; in 1996-97 to 2000-01 it
was close. In the WNBA, sigma went from 2.14 (1.96 to
2.34) to 2.44 (2.27 to 2.64), and those intervals overlap.

Sigma is measured per square-root minute, so a faster pace alone raises it:
more possessions per minute means more scoring chances per minute. This
study does not measure pace, so it cannot say how much of the rise is pace
and how much is more variance per possession.

{{fig:fig2_sigma_by_season_py|Score-margin volatility, sigma, fitted season by season with 95% intervals. NBA seasons from 2016-17 on sit at or above the top of the earlier range (the season intervals overlap), while the WNBA's seasons move up and down inside much wider intervals with no clear trend.}}

In this model, sigma links the two findings. With no drift, the model
spreads the margin over the remaining minutes in proportion to sigma. A
wider spread leaves more outcomes below zero at the buzzer. From a 12-point
lead entering the fourth quarter, the model gives the trailing team a 7.7%
chance with the first era's sigma and 10.6% with the last era's. The
observed rates for leads of 10 to 14 moved from 5.8% to 10.1%, in the same
direction.

{{svg:dg2_sigma_fan|The model's view of the fourth quarter from a 12-point NBA lead. The shaded fan is where the margin is likely to be as the quarter plays out; the curve at the buzzer is the margin's final spread, and its red tail is the share of games the trailing team wins. The recent era's sigma widens the fan (the dashed line is the first era's edge) and enlarges the red tail.}}

<div class="eyebrow beat">Where the model breaks</div>

## A random walk has no term for fouling or team strength

The model is a smooth summary, not a calculator for the endgame. In the
NBA's last minute, leads of 7 to 10 are lost at 0.17% of score readings,
against the model's 0.03%, or 6.2 times as often. The 95% interval from
resampling games is 4.2 to 8.6. The score is read every five seconds there,
so these 137 lost readings come from only 45 of 11,811 games. Counted once
per game at 1:00 left, 36 of 6,010 leads of 7 to 10 were lost, 0.60%
against the model's 0.15%: 4.1 times as often (2.8 to 5.5). The likely
reasons are late-game fouling, three-point attempts, and timeouts, which add
variance that a constant-rate random walk has no room for. The error runs
the other way for big leads with time left. With 6 to 12 minutes to play,
leads of 16 or more are lost 0.54% of the time. This is compared to 0.79%
predicted, a ratio of 0.69 (0.57 to 0.82). These ratio intervals hold
sigma at its era fit, so they cover only the game-to-game variation in the
comebacks, not the sampling error in sigma. Big leads
belong disproportionately to better teams, and the model has no term for
team strength (an interpretation, not tested here). For the endgame, the
observed counts are the better guide.

{{fig:fig4_calibration_py|How far the model is off, by time left and lead (NBA, all eras pooled): observed comebacks divided by the model's prediction, on a log scale. On the dotted line at 1 the model is right. Points where the model expects fewer than five comebacks are left out.}}

<div class="eyebrow beat">Limits</div>

## What this does not show

These are regular-season games only; the playoffs are a different
population. The term "safe" is unconditional: a strong team's 10-point lead
is safer than these tables say, and a weak team's lead is less safe. The
running score comes from the league's play-by-play score stamps, and a stamp
wrong by exactly two or three points would pass both data checks. The eras
are fixed five-season blocks chosen before any result was seen, not fitted
break points, and the six comparison situations were picked after a first
look at comeback rates by era, so they are reported with both plain and
adjusted intervals, whatever they show, and the fourth-quarter result is
checked against nearby situations. The WNBA played two 20-minute halves
through 2005 and four 10-minute quarters from 2006, so its first-era
"start of the fourth quarter" is 10:00 left in the second half. Finally, the
study measures that the NBA's fourth-quarter leads got less safe; it does
not test why.

For a team, these tables are a league-wide baseline, not a game plan. They
do not know who is playing, and the study does not test any tactic, such as
when to rest starters or when to foul. An analyst would adjust them for the
matchup, for example with the pregame spread, before they inform a decision.