"""Alpha strategies for the LLM_Alpha cross-sectional factor portfolio.

Quick reference -- to add a new alpha idea:

    class MyAlpha(AlphaStrategy):
        name = "my_alpha"
        direction = +1                # +1 long-high-signal, -1 long-low-signal
        portfolio = "continuous"      # continuous | decile_cap | decile_equal | long_only
        sector_neutral = True
        engine_scheme = "v2_block30"  # v1_jt5 | v2_block30 | bh_block
        params = dict(window=10)

        def compute_unique_feature(self):
            # Use any operator on self -- ts_mean, cs_zscore, signed_power, ...
            # Return a wide DataFrame: index=date, columns=permno, values=raw signal.
            return self.ts_zscore(self.data.adj_prc, self.p.window)

Then run:

    runner = BacktestRunner.from_paths()
    daily, metrics = runner.run(MyAlpha(window=20))
    print(metrics)

Or sweep with the bundled set of strategies:

    from src.alpha.strategies import (
        LLMSentimentAlpha, VaderAlpha, MomentumAlpha, RandomAlpha,
        BuyHoldCapWtBenchmark,
    )
    summary = runner.sweep([LLMSentimentAlpha(), MomentumAlpha(), ...])
"""

from src.alpha.base import AlphaStrategy
from src.alpha.strategies import (
    LLMSentimentAlpha,
    VaderAlpha,
    MomentumAlpha,
    RandomAlpha,
    BuyHoldCapWtBenchmark,
)

__all__ = [
    "AlphaStrategy",
    "LLMSentimentAlpha",
    "VaderAlpha",
    "MomentumAlpha",
    "RandomAlpha",
    "BuyHoldCapWtBenchmark",
]
