# The whole safe-lead pipeline in R, written from the docstrings of
# python/lib.py, 01_checkpoints.py, 02_empirical.py, and 03_brownian.py. It
# reads the shared prepared events (../.pbp-archive/events/) and the finals
# checks, rebuilds the checkpoints itself, and writes an _r twin of every
# committed output. python/04_reconcile.py compares them cell by cell.
#
# Run from the repo root:  Rscript R/safe_lead.R

suppressPackageStartupMessages({
  library(dplyr)
  library(readr)
})
source("R/functions.R")

ARCHIVE <- Sys.getenv("PBP_ARCHIVE", "../.pbp-archive")

season_checkpoints <- function(league, year) {
  reg <- regulation(league, year)
  nper <- reg[1]; plen <- reg[2]; total <- nper * plen
  fin <- read_csv(file.path(ARCHIVE, "events", sprintf("%s_%d_rs_finals.csv", league, year)),
                  col_select = c(gameId, gl_h, gl_a, status),
                  col_types = cols(gameId = col_character(), status = col_character(),
                                   gl_h = col_double(), gl_a = col_double(), .default = col_skip()),
                  progress = FALSE) |>
    filter(status == "ok") |>
    transmute(gameId, home_won = gl_h > gl_a)
  ev <- nanoparquet::read_parquet(file.path(ARCHIVE, "events", sprintf("%s_%d_rs.parquet", league, year)),
                                  col_select = c("gameId", "period", "secs_left", "seq",
                                                 "score_h", "score_a")) |>
    filter(period <= nper, gameId %in% fin$gameId) |>
    mutate(el = (period - 1) * plen + (plen - pmin(secs_left, plen)),
           margin = score_h - score_a)
  gi <- match(ev$gameId, fin$gameId)
  # One sort key per event, game first; findInterval then finds, for each
  # checkpoint, the last event at or before its moment (ties: last by seq).
  ord <- order(gi, ev$el, ev$seq)
  key <- gi[ord] * 1e5 + ev$el[ord]
  marg <- ev$margin[ord]
  game_of <- gi[ord]
  cps <- checkpoint_grid(total)
  ng <- nrow(fin)
  qg <- rep(seq_len(ng), each = length(cps))
  qT <- rep(cps, times = ng)
  qkey <- qg * 1e5 + (total - qT)
  idx <- findInterval(qkey, key)
  m <- ifelse(idx > 0 & game_of[pmax(idx, 1)] == qg, marg[pmax(idx, 1)], 0)
  lg <- league; yr <- as.integer(year); era <- era_of(league, year)
  out <- tibble(gameId = fin$gameId[qg], T = as.integer(qT), margin = m,
                home_won = fin$home_won[qg]) |>
    filter(margin != 0) |>
    mutate(lead = as.integer(abs(margin)), leader_home = margin > 0,
           comeback = as.integer(leader_home != home_won),
           league = lg, year = yr, era = era) |>
    select(gameId, T, lead, leader_home, comeback, league, year, era)
  out
}

cps <- bind_rows(lapply(names(YEARS), function(lg)
  bind_rows(lapply(YEARS[[lg]], function(y) season_checkpoints(lg, y)))))

summary_r <- cps |>
  group_by(league, year) |>
  summarise(games = n_distinct(gameId), checkpoints = n(), comebacks = sum(comeback),
            mean_lead = round(mean(lead), 6), .groups = "drop") |>
  arrange(league, year)
write_csv(summary_r, "output/checkpoint_summary_r.csv")

# Tier 1
counts <- cps |>
  group_by(league, era, T, lead) |>
  summarise(n = n(), k = sum(comeback), .groups = "drop") |>
  arrange(league, era, T, lead)
cells <- split(counts, list(counts$league, counts$era, counts$T), drop = TRUE)
sm <- list(); sf <- list()
for (cell in cells) {
  cell <- arrange(cell, lead)
  rate <- cell$k / cell$n
  pv <- pava_nonincreasing(rate, cell$n)
  bn <- tapply(cell$n, pv$block, sum)[pv$block]
  bk <- tapply(cell$k, pv$block, sum)[pv$block]
  wl <- t(mapply(wilson, bk, bn))
  cell <- cell |> mutate(rate = rate, fit = pv$fit, block_n = as.numeric(bn),
                         block_k = as.numeric(bk), lo = wl[, 1], hi = wl[, 2])
  sm[[length(sm) + 1]] <- cell
  for (q in THRESHOLDS) {
    sf[[length(sf) + 1]] <- tibble(
      league = cell$league[1], era = cell$era[1], T = cell$T[1], q = q,
      safe_lead = safe_lead(cell$lead, cell$fit, q),
      safe_lead_lo = safe_lead(cell$lead, cell$lo, q),
      safe_lead_hi = safe_lead(cell$lead, cell$hi, q))
  }
}
games <- cps |> group_by(league, era) |> summarise(n_games = n_distinct(gameId), .groups = "drop")
sm <- bind_rows(sm) |> arrange(league, era, T, lead)
sf <- bind_rows(sf) |> left_join(games, by = c("league", "era")) |> arrange(league, era, T, q)
write_csv(sm, "output/comeback_counts_r.csv")
write_csv(sf, "output/safe_leads_r.csv")

sit <- list(); chg <- list()
for (i in seq_len(nrow(SITUATIONS))) {
  s <- SITUATIONS[i, ]
  for (lg in c("nba", "wnba")) {
    Tsec <- if (lg == "nba") s$t_nba else s$t_wnba
    x <- cps |> filter(league == lg, T == Tsec, lead >= s$lo, lead <= s$hi) |>
      group_by(era) |> summarise(n = n(), k = sum(comeback), .groups = "drop") |> arrange(era)
    for (j in seq_len(nrow(x))) {
      w <- wilson(x$k[j], x$n[j])
      sit[[length(sit) + 1]] <- tibble(league = lg, situation = s$situation, era = x$era[j],
                                       n = x$n[j], k = x$k[j], rate = x$k[j] / x$n[j],
                                       lo = w[1], hi = w[2])
    }
    f <- x[1, ]; l <- x[nrow(x), ]
    d <- newcombe(l$k, l$n, f$k, f$n)
    a <- newcombe(l$k, l$n, f$k, f$n, Z_BONF12)
    chg[[length(chg) + 1]] <- tibble(league = lg, situation = s$situation, first_era = f$era,
                                     last_era = l$era, first_rate = f$k / f$n,
                                     last_rate = l$k / l$n, change = d[1], change_lo = d[2],
                                     change_hi = d[3], change_lo_adj = a[2], change_hi_adj = a[3])
  }
}
write_csv(bind_rows(sit), "output/situations_r.csv")
write_csv(bind_rows(chg), "output/situation_change_r.csv")

# Tier 2
fit_one <- function(sub) {
  cl <- sub |> group_by(T, lead) |> summarise(n = n(), k = sum(1 - comeback), .groups = "drop")
  x <- cl$lead / sqrt(cl$T / 60)
  b <- probit_slope(x, cl$n, cl$k)
  beta <- unname(b["beta"])
  se <- cluster_se(beta, sub$lead / sqrt(sub$T / 60), 1 - sub$comeback, sub$gameId)
  tibble(beta = beta, se = se, sigma = 1 / beta, sigma_lo = 1 / (beta + Z95 * se),
         sigma_hi = 1 / (beta - Z95 * se), n_checkpoints = nrow(sub),
         n_games = n_distinct(sub$gameId), iterations = as.integer(b["iterations"]))
}
fits <- bind_rows(
  cps |> group_by(league, label = era) |> group_modify(~ fit_one(.x)) |> ungroup() |>
    mutate(unit = "era"),
  cps |> group_by(league, year) |> group_modify(~ fit_one(.x)) |> ungroup() |>
    mutate(unit = "season", label = mapply(season_label, league, year)) |> select(-year)
) |> select(league, unit, label, beta, se, sigma, sigma_lo, sigma_hi, n_checkpoints,
            n_games, iterations) |> arrange(league, unit, label)
write_csv(fits, "output/brownian_fits_r.csv")

REPORT_T <- c(30, 60, 120, 180, 360, 600, 720, 1200, 1440)
ef <- fits |> filter(unit == "era")
bsafe <- bind_rows(lapply(seq_len(nrow(ef)), function(i) {
  r <- ef[i, ]
  bind_rows(lapply(REPORT_T, function(Tsec) bind_rows(lapply(THRESHOLDS, function(q) tibble(
    league = r$league, era = r$label, T = Tsec, q = q,
    safe_lead = brownian_safe_lead(r$sigma, Tsec, q),
    safe_lead_lo = brownian_safe_lead(r$sigma_lo, Tsec, q),
    safe_lead_hi = brownian_safe_lead(r$sigma_hi, Tsec, q))))))
}))
write_csv(bsafe, "output/brownian_safe_leads_r.csv")

T_BANDS <- list(c(0, 60), c(60, 180), c(180, 360), c(360, 720), c(720, 1440), c(1440, 2880))
LEAD_BANDS <- list(c(1, 3), c(4, 6), c(7, 10), c(11, 15), c(16, 99))
band <- function(v, bands, fmt, lower_open) {
  out <- rep(NA_character_, length(v))
  for (b in bands) {
    inb <- if (lower_open) v > b[1] & v <= b[2] else v >= b[1] & v <= b[2]
    out[inb] <- fmt(b)
  }
  out
}
calib <- cps |>
  left_join(ef |> select(league, era = label, sigma), by = c("league", "era")) |>
  mutate(pred = pnorm(-lead / (sigma * sqrt(T / 60))),
         t_band = band(T, T_BANDS, function(b) sprintf("%d-%ds", b[1], b[2]), TRUE),
         lead_band = band(lead, LEAD_BANDS, function(b)
           if (b[2] < 99) sprintf("%d-%d", b[1], b[2]) else sprintf("%d+", b[1]), FALSE)) |>
  group_by(league, era, t_band, lead_band) |>
  summarise(n = n(), observed = mean(comeback), predicted = mean(pred), .groups = "drop") |>
  arrange(league, era, t_band, lead_band)
write_csv(calib, "output/brownian_calibration_r.csv")

# All eras pooled: each era's rates weighted by its checkpoints.
pooled <- calib |>
  group_by(league, t_band, lead_band) |>
  summarise(obs = sum(observed * n), pred = sum(predicted * n), n = sum(n),
            .groups = "drop") |>
  mutate(observed = obs / n, predicted = pred / n) |>
  select(league, t_band, lead_band, n, observed, predicted) |>
  arrange(league, t_band, lead_band)
write_csv(pooled, "output/brownian_calibration_pooled_r.csv")

# Fourth-quarter fan: the model's comeback chance for the middle lead of the
# "start of Q4, up 10-14" situation at the start of the fourth quarter.
fs <- SITUATIONS[SITUATIONS$situation == "start of Q4, up 10-14", ]
fan_lead <- (fs$lo + fs$hi) / 2
fan <- ef |>
  transmute(league, era = label, T = ifelse(league == "nba", fs$t_nba, fs$t_wnba),
            lead = fan_lead, sigma,
            p_comeback = pnorm(-lead / (sigma * sqrt(T / 60))),
            p_comeback_lo = pnorm(-lead / (sigma_lo * sqrt(T / 60))),
            p_comeback_hi = pnorm(-lead / (sigma_hi * sqrt(T / 60))))
write_csv(fan, "output/brownian_q4_fan_r.csv")

# Tests and intervals added after the November 28, 2026 review (the twin of
# python/09_uncertainty.py, written from its docstring).
q4 <- SITUATIONS[SITUATIONS$situation == "start of Q4, up 10-14", ]
q4_games <- function(lg) {
  cps |>
    filter(league == lg, T == if (lg == "nba") q4$t_nba else q4$t_wnba,
           lead >= q4$lo, lead <= q4$hi) |>
    select(era, comeback)
}

# 1. Neighbor steps and the step-or-trend test.
steps <- bind_rows(lapply(c("nba", "wnba"), function(lg) {
  x <- q4_games(lg) |> group_by(era) |> summarise(n = n(), k = sum(comeback)) |> arrange(era)
  # Bonferroni for picking one of the league's neighbor steps after looking.
  z_adj <- qnorm(1 - 0.05 / (2 * (nrow(x) - 1)))
  x |>
    mutate(from_era = lag(era), from_rate = lag(k / n), to_rate = k / n,
           d = purrr::pmap(list(k, n, lag(k), lag(n)), function(k2, n2, k1, n1)
             if (is.na(k1)) c(NA, NA, NA) else newcombe(k2, n2, k1, n1)),
           da = purrr::pmap(list(k, n, lag(k), lag(n)), function(k2, n2, k1, n1)
             if (is.na(k1)) c(NA, NA, NA) else newcombe(k2, n2, k1, n1, z_adj))) |>
    filter(!is.na(from_era)) |>
    transmute(league = lg, from_era, to_era = era, from_rate, to_rate,
              change = purrr::map_dbl(d, 1), change_lo = purrr::map_dbl(d, 2),
              change_hi = purrr::map_dbl(d, 3), change_lo_adj = purrr::map_dbl(da, 2),
              change_hi_adj = purrr::map_dbl(da, 3))
}))
write_csv(steps, "output/q4_era_steps_r.csv")

trend <- bind_rows(lapply(c("nba", "wnba"), function(lg) {
  g <- q4_games(lg)
  eras <- sort(unique(g$era))
  step_era <- steps |> filter(league == lg) |> slice_max(change, n = 1) |> pull(to_era)
  g <- g |> mutate(e = match(era, eras) - 1,
                   after = as.numeric(e >= match(step_era, eras) - 1),
                   era_f = factor(era, levels = eras))
  # Relative deviance change of 1e-12 (about 4e-9 in deviance here); 1e-14
  # is below what double precision can reach and does not converge.
  ctl <- glm.control(epsilon = 1e-12, maxit = 100)
  fits <- list(
    "no change" = glm(comeback ~ 1, binomial, g, control = ctl),
    "linear trend over eras" = glm(comeback ~ e, binomial, g, control = ctl),
    "one step" = glm(comeback ~ after, binomial, g, control = ctl),
    "one rate per era" = glm(comeback ~ era_f, binomial, g, control = ctl))
  ll <- vapply(fits, function(f) as.numeric(logLik(f)), numeric(1))
  k <- vapply(fits, function(f) length(coef(f)), integer(1))
  lin <- fits[["linear trend over eras"]]
  # Fisher information at the final coefficients (vcov() uses the weights of
  # glm's last iteration, which differ in the ninth decimal).
  X <- model.matrix(lin); w <- fitted(lin) * (1 - fitted(lin))
  slope <- unname(coef(lin)["e"]); slope_se <- sqrt(solve(crossprod(X, X * w))[2, 2])
  tibble(league = lg, model = names(fits),
         step_era = if_else(names(fits) == "one step", step_era, NA_character_),
         n_games = nrow(g), n_params = k, loglik = unname(ll)) |>
    mutate(lr_vs_no_change = if_else(n_params > 1, 2 * (loglik - ll[1]), NA_real_),
           p_vs_no_change = pchisq(lr_vs_no_change, n_params - 1, lower.tail = FALSE),
           lr_per_era_vs_this = if_else(n_params < max(k), 2 * (ll[4] - loglik), NA_real_),
           p_per_era_vs_this = pchisq(lr_per_era_vs_this, max(k) - n_params, lower.tail = FALSE),
           is_lin = model == "linear trend over eras",
           slope = if_else(is_lin, slope, NA_real_),
           slope_lo = if_else(is_lin, slope - Z95 * slope_se, NA_real_),
           slope_hi = if_else(is_lin, slope + Z95 * slope_se, NA_real_)) |>
    select(-is_lin)
}))
write_csv(trend, "output/q4_trend_test_r.csv")

# 2. Twenty neighboring specifications, first era against last (NBA).
nba_eras <- sort(unique(cps$era[cps$league == "nba"]))
grid_r <- tidyr::expand_grid(T = c(840L, 780L, 720L, 660L, 600L),
                             tibble(lead_lo = c(8L, 9L, 10L, 12L), lead_hi = c(12L, 15L, 14L, 16L))) |>
  purrr::pmap(function(T, lead_lo, lead_hi) {
    x <- cps |> filter(league == "nba", .env$T == .data$T, lead >= lead_lo, lead <= lead_hi)
    f <- x |> filter(era == nba_eras[1])
    l <- x |> filter(era == nba_eras[length(nba_eras)])
    d <- newcombe(sum(l$comeback), nrow(l), sum(f$comeback), nrow(f))
    tibble(league = "nba", T = T, lead_lo = lead_lo, lead_hi = lead_hi,
           first_n = nrow(f), first_k = sum(f$comeback), last_n = nrow(l),
           last_k = sum(l$comeback), first_rate = mean(f$comeback),
           last_rate = mean(l$comeback), change = d[1], change_lo = d[2], change_hi = d[3])
  }) |>
  bind_rows()
write_csv(grid_r, "output/robustness_grid_r.csv")

# 3. Calibration ratios with game-resampled intervals, then 4. safe-lead
# intervals, from one random stream.
set.seed(BOOT_SEED)
boot_ratio <- function(k, p) {
  G <- length(k)
  chunks <- split(seq_len(BOOT_B), ceiling(seq_len(BOOT_B) / 500))
  unlist(lapply(chunks, function(ix) {
    w <- rmultinom(length(ix), G, rep(1 / G, G))
    colSums(w * k) / colSums(w * p)
  }), use.names = FALSE)
}
cal_rows <- tribble(
  ~row, ~league, ~t0, ~t1, ~l0, ~l1,
  "last minute, up 7-10, every checkpoint", "nba", 0, 60, 7, 10,
  "1:00 left, up 7-10, one row per game", "nba", 59, 60, 7, 10,
  "6 to 12 minutes left, up 16+, every checkpoint", "nba", 360, 720, 16, 99)
calboot <- cal_rows |>
  purrr::pmap(function(row, league, t0, t1, l0, l1) {
    lg <- league
    c <- cps |>
      filter(.data$league == lg, T > t0, T <= t1, lead >= l0, lead <= l1) |>
      left_join(ef |> select(league, era = label, sigma), by = c("league", "era")) |>
      mutate(pred = pnorm(-lead / (sigma * sqrt(T / 60))))
    g <- c |> group_by(gameId) |> summarise(k = sum(comeback), p = sum(pred)) |> arrange(gameId)
    draws <- boot_ratio(g$k, g$p)
    tibble(league = lg, row = row, n_rows = nrow(c), n_games = nrow(g),
           comeback_rows = sum(c$comeback), comeback_games = sum(g$k > 0),
           observed = mean(c$comeback), predicted = mean(c$pred),
           ratio = sum(g$k) / sum(g$p),
           ratio_lo = boot_quantile(draws, 0.025), ratio_hi = boot_quantile(draws, 0.975))
  }) |>
  bind_rows()
write_csv(calboot, "output/calibration_bootstrap_r.csv")

safe_from_counts <- function(leads, n, k, q = 0.01) {
  keep <- n > 0
  fit <- pava_nonincreasing(k[keep] / n[keep], n[keep])$fit
  s <- safe_lead(leads[keep], fit, q)
  if (is.na(s)) Inf else s
}
safe_t <- list(nba = c(720L, 360L, 180L, 60L, 30L), wnba = c(600L, 360L, 180L, 60L, 30L))
safe_cells <- bind_rows(lapply(names(safe_t), function(lg) tidyr::expand_grid(
  league = lg, era = sort(unique(cps$era[cps$league == lg])), T = safe_t[[lg]])))
safeboot <- safe_cells |>
  purrr::pmap(function(league, era, T) {
    lg <- league; er <- era; Tsec <- T
    cats <- cps |>
      filter(.data$league == lg, .data$era == er, .data$T == Tsec) |>
      count(lead, comeback, name = "m") |>
      arrange(lead, comeback)
    leads <- sort(unique(cats$lead))
    idx <- match(cats$lead, leads)
    from_weights <- function(w) safe_from_counts(leads, as.numeric(rowsum(w, idx)),
                                                 as.numeric(rowsum(w * cats$comeback, idx)))
    pt <- from_weights(cats$m)
    N <- sum(cats$m)
    draws <- apply(rmultinom(BOOT_B, N, cats$m / N), 2, from_weights)
    lo <- boot_quantile(draws, 0.025); hi <- boot_quantile(draws, 0.975)
    na_inf <- function(v) if (is.infinite(v)) NA_integer_ else as.integer(v)
    tibble(league = lg, era = er, T = Tsec, q = 0.01, n_games = N, safe_lead = na_inf(pt),
           boot_lo = na_inf(lo), boot_hi = na_inf(hi),
           share_no_safe_lead = mean(is.infinite(draws)))
  }) |>
  bind_rows()
write_csv(safeboot, "output/safe_lead_bootstrap_r.csv")

cat("R pipeline: ", nrow(cps), " checkpoints, ", nrow(sm), " cells, ", nrow(fits), " fits\n", sep = "")
