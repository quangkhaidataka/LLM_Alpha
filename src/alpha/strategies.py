"""Concrete alpha strategies. Each is a thin subclass of AlphaStrategy --
a single `compute_unique_feature()` per alpha idea.

Each strategy here mirrors the behaviour of the corresponding legacy
script so the OOP refactor reproduces v3/v4 + benchmark results bit-for-bit.
After regression passes, NEW alphas can be added by following the same
pattern (subclass + override).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.alpha.base import AlphaStrategy


# ---------------------------------------------------------------------------
# News-based mean-reversion (LLM and VADER share the same article-pipeline).
# ---------------------------------------------------------------------------
class _NewsArticleAlpha(AlphaStrategy):
    """Shared aggregator for LLM and VADER. Pipeline (v5 amendment):
        1. aggregate(L, lambda, min_news)            -> raw_signal[i,t]
        2. smooth_signal(window=30)                   -> per-permno MA-30
        3. base.signal_to_weights():
              cs_zscore -> portfolio variant -> sector demean -> Sigma|w|=1
        4. engine_scheme="bh_block" (Monday-block, no weight smoothing)

    Article scoring (polarity, magnitude, multipliers, sign flip) is upstream
    in src/signal/score_articles.py / src/baselines/vader.py; the score files
    already encode v4 multi-field product + v3 mean-reversion sign.
    """

    direction = +1   # the article-score files already apply v3 sign-flip
    sector_neutral = True
    # v5b experimental (Khai authorized 2026-05-08): double smoothing --
    # signal MA-30 (in compute_unique_feature) + weight MA-30 (in v2_block30
    # engine). Tests whether adding back the weight-level smoothing brings
    # turnover into the 100-800% sanity range while keeping the v5 signal
    # design.
    engine_scheme = "v2_block30"
    # v5 frozen config (override authorized 2026-05-08): L=1, lam=0.5, min=1
    # See config/hyperparameters.json for retune evidence + override note.
    params = dict(L=1, lam=0.5, min_news=1, smooth_window=30)

    # Subclasses set this to "llm" or "vader" so the runner injects the
    # right pre-scored articles file via attach().
    articles_source: str = "llm"

    def compute_unique_feature(self) -> pd.DataFrame:
        from src.signal.aggregate import aggregate, smooth_signal
        articles = self.data.articles                # long format
        u_long = self.data.universe_long
        raw_long = aggregate(
            articles=articles,
            universe=u_long,
            L=self.p.L, lam=self.p.lam,
            min_news_count=self.p.min_news,
            trading_days=self.data.trading_days,
        )
        smoothed_long = smooth_signal(raw_long, window=self.p.smooth_window)
        return smoothed_long.pivot(index="date", columns="permno",
                                   values="raw_signal")


class LLMSentimentAlpha(_NewsArticleAlpha):
    """Multi-field LLM news signal (v4 scoring) under v3 mean-reversion.
    `direction = +1` because the article-score file already has the v3 -1
    sign baked in via SIGNAL_DIRECTION in score_articles.py."""
    name = "llm"
    articles_source = "llm"


class VaderAlpha(_NewsArticleAlpha):
    """VADER rule-based polarity, with v4 LLM-extracted multipliers joined
    in (so VADER vs LLM isolates polarity-extraction quality only)."""
    name = "vader"
    articles_source = "vader"


# ---------------------------------------------------------------------------
# Price-based momentum.
# ---------------------------------------------------------------------------
class MomentumAlpha(AlphaStrategy):
    """12-1 momentum (Jegadeesh-Titman 1993): r_{t-21} / r_{t-252} - 1.
    `direction = +1` (long winners), portfolio uses the standard sector-
    neutral L/S construction.
    """
    name = "momentum"
    direction = +1
    portfolio = "continuous"
    sector_neutral = True
    engine_scheme = "v2_block30"
    params = dict(lookback=252, skip=21)

    def compute_unique_feature(self) -> pd.DataFrame:
        prc = self.data.adj_prc
        return prc.shift(self.p.skip) / prc.shift(self.p.lookback) - 1.0


# ---------------------------------------------------------------------------
# Random sanity-check signal.
# ---------------------------------------------------------------------------
class RandomAlpha(AlphaStrategy):
    """Independent N(0, 1) per (date, permno) cell in the PIT universe. Seed
    locked for reproducibility. Should produce ~0 Sharpe gross (slight
    positive/negative depending on seed luck) and a small negative net
    Sharpe driven by transaction cost.

    Random draws are issued in the SAME order as the legacy script
    (sorted by date then permno, one draw per universe row) so the result
    is bit-for-bit identical to `data/signals/raw_signal_random.parquet`.
    """
    name = "random"
    direction = +1
    portfolio = "continuous"
    sector_neutral = True
    engine_scheme = "v2_block30"
    params = dict(seed=42)

    def compute_unique_feature(self) -> pd.DataFrame:
        u_long = self.data.universe_long.copy()
        rng = np.random.default_rng(self.p.seed)
        u_long["raw_signal"] = rng.standard_normal(len(u_long))
        return u_long.pivot(index="date", columns="permno", values="raw_signal")


# ---------------------------------------------------------------------------
# 5 NEW ALPHAS (v6 ideation 2026-05-08, WorldQuant 101 style)
# Each is a stationary-by-construction signal using EDGAR + GDELT raw LLM
# fields. All use the rank_weighted portfolio variant for testing.
# ---------------------------------------------------------------------------
class _NewsRichAlpha(AlphaStrategy):
    """Base for alphas that need the rich article DataFrame (raw LLM fields).
    Uses `articles_source="rich"` -- runner.attach injects the joined
    llm_features + article_scored frame.
    """
    direction = +1
    sector_neutral = True
    engine_scheme = "v2_block30"     # double-smoothed (signal MA + weight MA)
    portfolio = "rank_weighted"      # default for the v6 alpha suite
    articles_source: str = "rich"
    params = dict(L=3, lam=0.5, min_news=1, smooth_window=30)

    # Helper: aggregate articles with a CUSTOM `score` column already set.
    def _aggregate_smooth(self, scored_articles: pd.DataFrame) -> pd.DataFrame:
        from src.signal.aggregate import aggregate, smooth_signal
        raw = aggregate(
            articles=scored_articles,
            universe=self.data.universe_long,
            L=self.p.L, lam=self.p.lam,
            min_news_count=self.p.min_news,
            trading_days=self.data.trading_days,
        )
        raw = smooth_signal(raw, window=self.p.smooth_window)
        return raw.pivot(index="date", columns="permno", values="raw_signal")


# ---- Alpha 1: Polarity Rank Reversal ---------------------------------------
class PolarityRankReversal(_NewsRichAlpha):
    """score_k = -1 * polarity_k * magnitude_k    # base news score
    Pipeline aggregates over [t-L+1, t] then signal-MA(30); rank_weighted
    construction handles the cross-sectional ranking + dollar-neutralization.
    """
    name = "polrank_rev"

    def compute_unique_feature(self) -> pd.DataFrame:
        a = self.data.articles.copy()
        a["score"] = -1.0 * a.polarity * a.magnitude_num
        return self._aggregate_smooth(a)


# ---- Alpha 2: Novelty-Weighted Reversal ------------------------------------
class NoveltyReversal(_NewsRichAlpha):
    """Uses the previously-UNUSED `novelty` field (Da-Engelberg-Gao 2011).
    score_k = -1 * polarity_k * magnitude_k * novelty_k
    """
    name = "novelty_rev"

    def compute_unique_feature(self) -> pd.DataFrame:
        a = self.data.articles.copy()
        a["score"] = -1.0 * a.polarity * a.magnitude_num * a.novelty.fillna(0.5)
        return self._aggregate_smooth(a)


# ---- Alpha 3: Sentiment Acceleration ---------------------------------------
class SentimentAcceleration(_NewsRichAlpha):
    """ts_mean(polarity, 5) - ts_mean(polarity, 20), then -cs_rank centered.
    Mean-rev on sentiment momentum (Alpha101 #51).
    """
    name = "sent_accel"
    params = dict(L=1, lam=1.0, min_news=1, short_w=5, long_w=20, smooth_window=30)

    def compute_unique_feature(self) -> pd.DataFrame:
        a = self.data.articles.copy()
        a["score"] = a.polarity * a.magnitude_num
        # Use L=1 (no decay) to get daily polarity panel
        from src.signal.aggregate import aggregate
        raw = aggregate(
            articles=a, universe=self.data.universe_long,
            L=self.p.L, lam=self.p.lam, min_news_count=self.p.min_news,
            trading_days=self.data.trading_days,
        )
        wide = raw.pivot(index="date", columns="permno", values="raw_signal")
        # Acceleration: short MA - long MA. min_periods=1 so cells survive
        # the sparse-news pattern (most days a firm has 0 articles).
        short = wide.rolling(self.p.short_w, min_periods=1).mean()
        long_ = wide.rolling(self.p.long_w, min_periods=1).mean()
        accel = short - long_
        score = -1.0 * (self.cs_rank(accel) - 0.5)
        return score.rolling(self.p.smooth_window, min_periods=1).mean()


# ---- Alpha 4: Forward-vs-Past Tense Spread (DIRECTIONAL) -------------------
class ForwardPastSpread(_NewsRichAlpha):
    """Fang-Peress 2009. Forward-tense polarity minus past-tense polarity.
    Long firms with improving forward narrative.
    DIRECTIONAL signal (NOT mean-reversion).
    """
    name = "fwd_past"
    params = dict(L=5, lam=0.8, min_news=1, smooth_window=30)

    def compute_unique_feature(self) -> pd.DataFrame:
        a = self.data.articles.copy()
        # Two parallel scoring streams: forward polarity and past polarity
        is_fwd  = a.tense.isin(["forward", "future"])
        is_past = a.tense == "past"
        a_fwd  = a[is_fwd].copy()
        a_fwd["score"]  = a_fwd.polarity * a_fwd.magnitude_num
        a_past = a[is_past].copy()
        a_past["score"] = a_past.polarity * a_past.magnitude_num
        if len(a_fwd) == 0 or len(a_past) == 0:
            # degenerate -- return zeros
            from src.signal.aggregate import aggregate
            raw = aggregate(a.assign(score=0.0), self.data.universe_long,
                            self.p.L, self.p.lam, self.p.min_news,
                            self.data.trading_days)
            return raw.pivot(index="date", columns="permno", values="raw_signal")
        wide_fwd  = self._aggregate_smooth(a_fwd)
        wide_past = self._aggregate_smooth(a_past)
        # Align indices
        idx = wide_fwd.index.union(wide_past.index)
        cols = wide_fwd.columns.union(wide_past.columns)
        wf = wide_fwd.reindex(index=idx, columns=cols).fillna(0.0)
        wp = wide_past.reindex(index=idx, columns=cols).fillna(0.0)
        spread = wf - wp                  # bounded by polarity * magnitude bounds
        # Directional: cs_rank centered (no negation)
        score = self.cs_rank(spread) - 0.5
        return self.ts_mean(score, self.p.smooth_window)


# ---- Alpha 5: Event-Type Concentration Reversal ----------------------------
class EventConcentrationReversal(_NewsRichAlpha):
    """Engelberg-Reed-Ringgenberg 2018. Per (firm, day):
        HHI = sum_e (count_e / total_count)^2  on event_type proportions
        avg_pol = mean polarity over articles in window
        raw = HHI * avg_pol                     # bounded [-1, 1]
    Mean-rev on this compound signal.
    """
    name = "event_hhi_rev"
    params = dict(L=5, lam=0.8, min_news=1, smooth_window=30)

    def compute_unique_feature(self) -> pd.DataFrame:
        import numpy as np
        a = self.data.articles.copy()
        a["t_idx"] = a.available_idx.astype(int)
        n_td = len(self.data.trading_days)
        pieces = []
        for offset in range(self.p.L):
            sub = a[["permno", "t_idx", "event_type", "polarity",
                     "magnitude_num"]].copy()
            sub["t_idx"] = sub.t_idx + offset
            pieces.append(sub)
        expanded = pd.concat(pieces, ignore_index=True)
        # Truncate to valid trading-day index range
        expanded = expanded[(expanded.t_idx >= 0) & (expanded.t_idx < n_td)]
        # Count per (permno, t_idx, event_type)
        cnt = (expanded.groupby(["permno", "t_idx", "event_type"], as_index=False)
               .size())
        total = (cnt.groupby(["permno", "t_idx"], as_index=False)["size"]
                 .sum().rename(columns={"size": "total"}))
        cnt = cnt.merge(total, on=["permno", "t_idx"])
        cnt["p_e"] = cnt["size"] / cnt.total
        cnt["p_sq"] = cnt.p_e ** 2
        hhi = cnt.groupby(["permno", "t_idx"], as_index=False)["p_sq"].sum()
        hhi = hhi.rename(columns={"p_sq": "hhi"})
        # Average polarity per (permno, t_idx)
        expanded["pol_mag"] = expanded.polarity * expanded.magnitude_num
        avg = (expanded.groupby(["permno", "t_idx"], as_index=False)["pol_mag"]
               .mean().rename(columns={"pol_mag": "avg_pol"}))
        merged = hhi.merge(avg, on=["permno", "t_idx"])
        merged["score"] = -1.0 * merged.hhi * merged.avg_pol  # mean-rev
        merged["date"] = self.data.trading_days[merged.t_idx.values]
        u = self.data.universe_long.copy()
        u["date"] = pd.to_datetime(u.date).dt.normalize()
        out = u.merge(merged[["date", "permno", "score"]],
                      on=["date", "permno"], how="left")
        wide = out.pivot(index="date", columns="permno", values="score")
        # Smooth at signal level (MA-30, NaN-safe with min_periods=1)
        return wide.rolling(self.p.smooth_window, min_periods=1).mean()


# ---------------------------------------------------------------------------
# Cap-weighted long-only buy-and-hold benchmark.
# ---------------------------------------------------------------------------
class BuyHoldCapWtBenchmark(AlphaStrategy):
    """Passive cap-weighted S&P 100 portfolio, weekly Monday rebalance, no
    smoothing. Mcap is lagged by 1 trading day (Friday close known at Monday
    open) to avoid look-ahead. Σw = 1 per day, gross = 1, β_mkt ~ 1.02."""
    name = "bh_capwt"
    direction = +1
    portfolio = "long_only"
    sector_neutral = False
    engine_scheme = "bh_block"
    params = dict()

    def compute_unique_feature(self) -> pd.DataFrame:
        return self.data.mcap_lag_wide
