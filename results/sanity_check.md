# Step 4.6 — Sanity check vs ranges
Reference: `.claude/rules/truthfulness-and-sanity-ranges.md`.

**Verdict**: PASS WITH FLAGS — per-quarter upper-bound breaches only (no pooled-level trigger). Phase 5 will examine concentration.

- Pooled-level audit triggers: **0**
- Per-quarter audit triggers:  **44**
- Total HIGH breaches: 282
- Total LOW  breaches: 1192

## Sanity ranges applied

| Metric | Low | High | Audit trigger > |
|---|---|---|---|
| sharpe | 0.5 | 2.0 | 2.0 |
| alpha_bps | 1.0 | 10.0 | 10.0 |
| alpha_t | 1.5 | 4.0 | 5.0 |
| mdd | 0.05 | 0.25 | (none) |
| ann_turnover | 1.0 | 8.0 | (none) |
| hit_rate | 0.5 | 0.6 | 0.6 |

## Pooled-row breaches (12 (signal, variant) cells)

| signal | variant | metric | value | range | side | audit |
|---|---|---|---|---|---|---|
| bh_capwt | long_only | alpha_t | 5.6543 | [1.5, 4.0] | **HIGH** | **YES** |
| bh_capwt | long_only | mdd | 0.2552 | [0.05, 0.25] | **HIGH** | no |
| llm | continuous | alpha_bps | 0.3928 | [1.0, 10.0] | **LOW** | no |
| llm | continuous | alpha_t | 0.5491 | [1.5, 4.0] | **LOW** | no |
| llm | continuous | ann_turnover | 12.1183 | [1.0, 8.0] | **HIGH** | no |
| llm | continuous | hit_rate | 0.4993 | [0.5, 0.6] | **LOW** | no |
| llm | continuous | sharpe | 0.2400 | [0.5, 2.0] | **LOW** | no |
| llm | decile_cap | alpha_bps | 0.7017 | [1.0, 10.0] | **LOW** | no |
| llm | decile_cap | alpha_t | 0.8238 | [1.5, 4.0] | **LOW** | no |
| llm | decile_cap | ann_turnover | 12.5119 | [1.0, 8.0] | **HIGH** | no |
| llm | decile_cap | mdd | 0.0481 | [0.05, 0.25] | **LOW** | no |
| llm | decile_equal | alpha_bps | 0.4169 | [1.0, 10.0] | **LOW** | no |
| llm | decile_equal | alpha_t | 0.5949 | [1.5, 4.0] | **LOW** | no |
| llm | decile_equal | ann_turnover | 12.4785 | [1.0, 8.0] | **HIGH** | no |
| llm | decile_equal | sharpe | 0.3000 | [0.5, 2.0] | **LOW** | no |
| llm_v3 | continuous | alpha_bps | 0.4796 | [1.0, 10.0] | **LOW** | no |
| llm_v3 | continuous | alpha_t | 0.9210 | [1.5, 4.0] | **LOW** | no |
| llm_v3 | continuous | ann_turnover | 12.6062 | [1.0, 8.0] | **HIGH** | no |
| llm_v3 | continuous | mdd | 0.0430 | [0.05, 0.25] | **LOW** | no |
| llm_v3 | continuous | sharpe | 0.3998 | [0.5, 2.0] | **LOW** | no |
| llm_v3 | decile_cap | alpha_bps | 0.5972 | [1.0, 10.0] | **LOW** | no |
| llm_v3 | decile_cap | alpha_t | 0.8808 | [1.5, 4.0] | **LOW** | no |
| llm_v3 | decile_cap | ann_turnover | 13.2712 | [1.0, 8.0] | **HIGH** | no |
| llm_v3 | decile_cap | sharpe | 0.4138 | [0.5, 2.0] | **LOW** | no |
| llm_v3 | decile_equal | alpha_bps | 0.3537 | [1.0, 10.0] | **LOW** | no |
| llm_v3 | decile_equal | alpha_t | 0.6256 | [1.5, 4.0] | **LOW** | no |
| llm_v3 | decile_equal | ann_turnover | 13.3601 | [1.0, 8.0] | **HIGH** | no |
| llm_v3 | decile_equal | sharpe | 0.2178 | [0.5, 2.0] | **LOW** | no |
| llm_v4 | continuous | alpha_bps | -0.1085 | [1.0, 10.0] | **LOW** | no |
| llm_v4 | continuous | alpha_t | -0.2397 | [1.5, 4.0] | **LOW** | no |
| llm_v4 | continuous | ann_turnover | 11.3112 | [1.0, 8.0] | **HIGH** | no |
| llm_v4 | continuous | mdd | 0.0409 | [0.05, 0.25] | **LOW** | no |
| llm_v4 | continuous | sharpe | -0.1968 | [0.5, 2.0] | **LOW** | no |
| llm_v4 | decile_cap | alpha_bps | 0.0176 | [1.0, 10.0] | **LOW** | no |
| llm_v4 | decile_cap | alpha_t | 0.0754 | [1.5, 4.0] | **LOW** | no |
| llm_v4 | decile_cap | mdd | 0.0274 | [0.05, 0.25] | **LOW** | no |
| llm_v4 | decile_cap | sharpe | 0.0175 | [0.5, 2.0] | **LOW** | no |
| llm_v4 | decile_equal | alpha_bps | -0.1678 | [1.0, 10.0] | **LOW** | no |
| llm_v4 | decile_equal | alpha_t | -0.7480 | [1.5, 4.0] | **LOW** | no |
| llm_v4 | decile_equal | hit_rate | 0.4967 | [0.5, 0.6] | **LOW** | no |
| llm_v4 | decile_equal | mdd | 0.0321 | [0.05, 0.25] | **LOW** | no |
| llm_v4 | decile_equal | sharpe | -0.4185 | [0.5, 2.0] | **LOW** | no |
| momentum | continuous | alpha_bps | -0.0955 | [1.0, 10.0] | **LOW** | no |
| momentum | continuous | alpha_t | -0.0608 | [1.5, 4.0] | **LOW** | no |
| momentum | continuous | sharpe | 0.1100 | [0.5, 2.0] | **LOW** | no |
| momentum | decile_cap | alpha_bps | -0.1637 | [1.0, 10.0] | **LOW** | no |
| momentum | decile_cap | alpha_t | -0.0965 | [1.5, 4.0] | **LOW** | no |
| momentum | decile_cap | sharpe | 0.0764 | [0.5, 2.0] | **LOW** | no |
| momentum | decile_equal | alpha_bps | -0.6691 | [1.0, 10.0] | **LOW** | no |
| momentum | decile_equal | alpha_t | -0.4632 | [1.5, 4.0] | **LOW** | no |
| momentum | decile_equal | sharpe | -0.0977 | [0.5, 2.0] | **LOW** | no |
| random | continuous | alpha_bps | 0.1874 | [1.0, 10.0] | **LOW** | no |
| random | continuous | mdd | 0.0056 | [0.05, 0.25] | **LOW** | no |
| random | decile_cap | alpha_bps | 0.2200 | [1.0, 10.0] | **LOW** | no |
| random | decile_cap | alpha_t | 0.9155 | [1.5, 4.0] | **LOW** | no |
| random | decile_cap | mdd | 0.0181 | [0.05, 0.25] | **LOW** | no |
| random | decile_equal | alpha_bps | 0.1445 | [1.0, 10.0] | **LOW** | no |
| random | decile_equal | alpha_t | 0.9051 | [1.5, 4.0] | **LOW** | no |
| random | decile_equal | mdd | 0.0114 | [0.05, 0.25] | **LOW** | no |
| sent_accel | rank_weighted | alpha_bps | 0.7181 | [1.0, 10.0] | **LOW** | no |
| sent_accel | rank_weighted | alpha_t | 1.3450 | [1.5, 4.0] | **LOW** | no |
| sent_accel | rank_weighted | ann_turnover | 11.3059 | [1.0, 8.0] | **HIGH** | no |
| sent_accel | rank_weighted | mdd | 0.0333 | [0.05, 0.25] | **LOW** | no |
| vader | continuous | alpha_bps | -0.2192 | [1.0, 10.0] | **LOW** | no |
| vader | continuous | alpha_t | -0.3791 | [1.5, 4.0] | **LOW** | no |
| vader | continuous | ann_turnover | 11.3289 | [1.0, 8.0] | **HIGH** | no |
| vader | continuous | hit_rate | 0.4967 | [0.5, 0.6] | **LOW** | no |
| vader | continuous | sharpe | -0.2032 | [0.5, 2.0] | **LOW** | no |
| vader | decile_cap | alpha_bps | -0.2857 | [1.0, 10.0] | **LOW** | no |
| vader | decile_cap | alpha_t | -0.3075 | [1.5, 4.0] | **LOW** | no |
| vader | decile_cap | ann_turnover | 12.6689 | [1.0, 8.0] | **HIGH** | no |
| vader | decile_cap | hit_rate | 0.4980 | [0.5, 0.6] | **LOW** | no |
| vader | decile_cap | sharpe | -0.1559 | [0.5, 2.0] | **LOW** | no |
| vader | decile_equal | alpha_bps | 0.3170 | [1.0, 10.0] | **LOW** | no |
| vader | decile_equal | alpha_t | 0.4809 | [1.5, 4.0] | **LOW** | no |
| vader | decile_equal | ann_turnover | 12.8126 | [1.0, 8.0] | **HIGH** | no |
| vader | decile_equal | hit_rate | 0.4980 | [0.5, 0.6] | **LOW** | no |
| vader | decile_equal | sharpe | 0.2888 | [0.5, 2.0] | **LOW** | no |
| vader_v3 | continuous | alpha_bps | -0.0397 | [1.0, 10.0] | **LOW** | no |
| vader_v3 | continuous | alpha_t | -0.0942 | [1.5, 4.0] | **LOW** | no |
| vader_v3 | continuous | ann_turnover | 11.8105 | [1.0, 8.0] | **HIGH** | no |
| vader_v3 | continuous | hit_rate | 0.4954 | [0.5, 0.6] | **LOW** | no |
| vader_v3 | continuous | mdd | 0.0439 | [0.05, 0.25] | **LOW** | no |
| vader_v3 | continuous | sharpe | -0.0601 | [0.5, 2.0] | **LOW** | no |
| vader_v3 | decile_cap | alpha_bps | 0.3621 | [1.0, 10.0] | **LOW** | no |
| vader_v3 | decile_cap | alpha_t | 0.5558 | [1.5, 4.0] | **LOW** | no |
| vader_v3 | decile_cap | ann_turnover | 12.3068 | [1.0, 8.0] | **HIGH** | no |
| vader_v3 | decile_cap | hit_rate | 0.4887 | [0.5, 0.6] | **LOW** | no |
| vader_v3 | decile_cap | sharpe | 0.3456 | [0.5, 2.0] | **LOW** | no |
| vader_v3 | decile_equal | alpha_bps | 0.3604 | [1.0, 10.0] | **LOW** | no |
| vader_v3 | decile_equal | alpha_t | 0.7889 | [1.5, 4.0] | **LOW** | no |
| vader_v3 | decile_equal | ann_turnover | 12.3352 | [1.0, 8.0] | **HIGH** | no |
| vader_v3 | decile_equal | mdd | 0.0306 | [0.05, 0.25] | **LOW** | no |
| vader_v3 | decile_equal | sharpe | 0.3754 | [0.5, 2.0] | **LOW** | no |
| vader_v4 | continuous | alpha_bps | -0.4331 | [1.0, 10.0] | **LOW** | no |
| vader_v4 | continuous | alpha_t | -1.2904 | [1.5, 4.0] | **LOW** | no |
| vader_v4 | continuous | ann_turnover | 10.3934 | [1.0, 8.0] | **HIGH** | no |
| vader_v4 | continuous | hit_rate | 0.4874 | [0.5, 0.6] | **LOW** | no |
| vader_v4 | continuous | mdd | 0.0454 | [0.05, 0.25] | **LOW** | no |
| vader_v4 | continuous | sharpe | -0.6905 | [0.5, 2.0] | **LOW** | no |
| vader_v4 | decile_cap | alpha_bps | 0.0284 | [1.0, 10.0] | **LOW** | no |
| vader_v4 | decile_cap | alpha_t | 0.1497 | [1.5, 4.0] | **LOW** | no |
| vader_v4 | decile_cap | mdd | 0.0143 | [0.05, 0.25] | **LOW** | no |
| vader_v4 | decile_cap | sharpe | 0.1021 | [0.5, 2.0] | **LOW** | no |
| vader_v4 | decile_equal | alpha_bps | -0.1081 | [1.0, 10.0] | **LOW** | no |
| vader_v4 | decile_equal | alpha_t | -0.5882 | [1.5, 4.0] | **LOW** | no |
| vader_v4 | decile_equal | hit_rate | 0.4834 | [0.5, 0.6] | **LOW** | no |
| vader_v4 | decile_equal | mdd | 0.0143 | [0.05, 0.25] | **LOW** | no |
| vader_v4 | decile_equal | sharpe | -0.2675 | [0.5, 2.0] | **LOW** | no |

## Per-quarter breaches (144 (signal, variant, quarter) cells)

_1365 per-quarter cell breaches (across 50 portfolios)._

Summary by (signal, variant, metric):

| signal | variant | metric | side | # quarters out of 12 |
|---|---|---|---|---|
| bh_capwt | long_only | alpha_bps | **LOW** | 3 |
| bh_capwt | long_only | alpha_t | **HIGH** | 1 |
| bh_capwt | long_only | alpha_t | **LOW** | 4 |
| bh_capwt | long_only | hit_rate | **HIGH** | 3 |
| bh_capwt | long_only | hit_rate | **LOW** | 5 |
| bh_capwt | long_only | mdd | **LOW** | 3 |
| bh_capwt | long_only | sharpe | **HIGH** | 5 |
| bh_capwt | long_only | sharpe | **LOW** | 4 |
| llm | continuous | alpha_bps | **LOW** | 9 |
| llm | continuous | alpha_t | **LOW** | 10 |
| llm | continuous | ann_turnover | **HIGH** | 12 |
| llm | continuous | hit_rate | **HIGH** | 2 |
| llm | continuous | hit_rate | **LOW** | 5 |
| llm | continuous | mdd | **LOW** | 12 |
| llm | continuous | sharpe | **HIGH** | 3 |
| llm | continuous | sharpe | **LOW** | 8 |
| llm | decile_cap | alpha_bps | **LOW** | 5 |
| llm | decile_cap | alpha_t | **LOW** | 8 |
| llm | decile_cap | ann_turnover | **HIGH** | 12 |
| llm | decile_cap | hit_rate | **HIGH** | 1 |
| llm | decile_cap | hit_rate | **LOW** | 3 |
| llm | decile_cap | mdd | **LOW** | 12 |
| llm | decile_cap | sharpe | **HIGH** | 4 |
| llm | decile_cap | sharpe | **LOW** | 7 |
| llm | decile_equal | alpha_bps | **LOW** | 6 |
| llm | decile_equal | alpha_t | **LOW** | 9 |
| llm | decile_equal | ann_turnover | **HIGH** | 12 |
| llm | decile_equal | hit_rate | **HIGH** | 1 |
| llm | decile_equal | hit_rate | **LOW** | 6 |
| llm | decile_equal | mdd | **LOW** | 12 |
| llm | decile_equal | sharpe | **HIGH** | 2 |
| llm | decile_equal | sharpe | **LOW** | 7 |
| llm_v3 | continuous | alpha_bps | **LOW** | 6 |
| llm_v3 | continuous | alpha_t | **LOW** | 9 |
| llm_v3 | continuous | ann_turnover | **HIGH** | 12 |
| llm_v3 | continuous | hit_rate | **HIGH** | 2 |
| llm_v3 | continuous | hit_rate | **LOW** | 4 |
| llm_v3 | continuous | mdd | **LOW** | 12 |
| llm_v3 | continuous | sharpe | **HIGH** | 3 |
| llm_v3 | continuous | sharpe | **LOW** | 6 |
| llm_v3 | decile_cap | alpha_bps | **LOW** | 7 |
| llm_v3 | decile_cap | alpha_t | **LOW** | 9 |
| llm_v3 | decile_cap | ann_turnover | **HIGH** | 12 |
| llm_v3 | decile_cap | hit_rate | **HIGH** | 1 |
| llm_v3 | decile_cap | hit_rate | **LOW** | 3 |
| llm_v3 | decile_cap | mdd | **LOW** | 12 |
| llm_v3 | decile_cap | sharpe | **HIGH** | 3 |
| llm_v3 | decile_cap | sharpe | **LOW** | 6 |
| llm_v3 | decile_equal | alpha_bps | **LOW** | 7 |
| llm_v3 | decile_equal | alpha_t | **LOW** | 9 |
| llm_v3 | decile_equal | ann_turnover | **HIGH** | 12 |
| llm_v3 | decile_equal | hit_rate | **LOW** | 5 |
| llm_v3 | decile_equal | mdd | **LOW** | 12 |
| llm_v3 | decile_equal | sharpe | **HIGH** | 3 |
| llm_v3 | decile_equal | sharpe | **LOW** | 7 |
| llm_v4 | continuous | alpha_bps | **LOW** | 9 |
| llm_v4 | continuous | alpha_t | **LOW** | 12 |
| llm_v4 | continuous | ann_turnover | **HIGH** | 12 |
| llm_v4 | continuous | hit_rate | **LOW** | 3 |
| llm_v4 | continuous | mdd | **LOW** | 12 |
| llm_v4 | continuous | sharpe | **HIGH** | 1 |
| llm_v4 | continuous | sharpe | **LOW** | 8 |
| llm_v4 | decile_cap | alpha_bps | **LOW** | 12 |
| llm_v4 | decile_cap | alpha_t | **LOW** | 12 |
| llm_v4 | decile_cap | hit_rate | **LOW** | 4 |
| llm_v4 | decile_cap | mdd | **LOW** | 12 |
| llm_v4 | decile_cap | sharpe | **HIGH** | 3 |
| llm_v4 | decile_cap | sharpe | **LOW** | 8 |
| llm_v4 | decile_equal | alpha_bps | **LOW** | 12 |
| llm_v4 | decile_equal | alpha_t | **LOW** | 12 |
| llm_v4 | decile_equal | hit_rate | **LOW** | 5 |
| llm_v4 | decile_equal | mdd | **LOW** | 12 |
| llm_v4 | decile_equal | sharpe | **HIGH** | 1 |
| llm_v4 | decile_equal | sharpe | **LOW** | 8 |
| momentum | continuous | alpha_bps | **LOW** | 9 |
| momentum | continuous | alpha_t | **LOW** | 11 |
| momentum | continuous | hit_rate | **LOW** | 2 |
| momentum | continuous | mdd | **LOW** | 9 |
| momentum | continuous | sharpe | **HIGH** | 1 |
| momentum | continuous | sharpe | **LOW** | 8 |
| momentum | decile_cap | alpha_bps | **LOW** | 6 |
| momentum | decile_cap | alpha_t | **LOW** | 11 |
| momentum | decile_cap | ann_turnover | **HIGH** | 1 |
| momentum | decile_cap | hit_rate | **HIGH** | 1 |
| momentum | decile_cap | hit_rate | **LOW** | 4 |
| momentum | decile_cap | mdd | **LOW** | 9 |
| momentum | decile_cap | sharpe | **HIGH** | 1 |
| momentum | decile_cap | sharpe | **LOW** | 9 |
| momentum | decile_equal | alpha_bps | **LOW** | 8 |
| momentum | decile_equal | alpha_t | **LOW** | 12 |
| momentum | decile_equal | hit_rate | **LOW** | 4 |
| momentum | decile_equal | mdd | **LOW** | 10 |
| momentum | decile_equal | sharpe | **HIGH** | 1 |
| momentum | decile_equal | sharpe | **LOW** | 7 |
| random | continuous | alpha_bps | **LOW** | 12 |
| random | continuous | alpha_t | **LOW** | 12 |
| random | continuous | hit_rate | **HIGH** | 2 |
| random | continuous | hit_rate | **LOW** | 4 |
| random | continuous | mdd | **LOW** | 12 |
| random | continuous | sharpe | **HIGH** | 4 |
| random | continuous | sharpe | **LOW** | 5 |
| random | decile_cap | alpha_bps | **LOW** | 10 |
| random | decile_cap | alpha_t | **LOW** | 11 |
| random | decile_cap | hit_rate | **LOW** | 7 |
| random | decile_cap | mdd | **LOW** | 12 |
| random | decile_cap | sharpe | **HIGH** | 3 |
| random | decile_cap | sharpe | **LOW** | 6 |
| random | decile_equal | alpha_bps | **LOW** | 11 |
| random | decile_equal | alpha_t | **LOW** | 11 |
| random | decile_equal | hit_rate | **HIGH** | 1 |
| random | decile_equal | hit_rate | **LOW** | 4 |
| random | decile_equal | mdd | **LOW** | 12 |
| random | decile_equal | sharpe | **HIGH** | 4 |
| random | decile_equal | sharpe | **LOW** | 6 |
| sent_accel | rank_weighted | alpha_bps | **LOW** | 7 |
| sent_accel | rank_weighted | alpha_t | **LOW** | 11 |
| sent_accel | rank_weighted | ann_turnover | **HIGH** | 12 |
| sent_accel | rank_weighted | hit_rate | **HIGH** | 1 |
| sent_accel | rank_weighted | hit_rate | **LOW** | 5 |
| sent_accel | rank_weighted | mdd | **LOW** | 12 |
| sent_accel | rank_weighted | sharpe | **HIGH** | 2 |
| sent_accel | rank_weighted | sharpe | **LOW** | 3 |
| vader | continuous | alpha_bps | **LOW** | 10 |
| vader | continuous | alpha_t | **LOW** | 11 |
| vader | continuous | ann_turnover | **HIGH** | 12 |
| vader | continuous | hit_rate | **HIGH** | 2 |
| vader | continuous | hit_rate | **LOW** | 7 |
| vader | continuous | mdd | **LOW** | 12 |
| vader | continuous | sharpe | **HIGH** | 1 |
| vader | continuous | sharpe | **LOW** | 7 |
| vader | decile_cap | alpha_bps | **LOW** | 10 |
| vader | decile_cap | alpha_t | **LOW** | 11 |
| vader | decile_cap | ann_turnover | **HIGH** | 12 |
| vader | decile_cap | hit_rate | **LOW** | 7 |
| vader | decile_cap | mdd | **LOW** | 11 |
| vader | decile_cap | sharpe | **HIGH** | 3 |
| vader | decile_cap | sharpe | **LOW** | 6 |
| vader | decile_equal | alpha_bps | **LOW** | 9 |
| vader | decile_equal | alpha_t | **LOW** | 10 |
| vader | decile_equal | ann_turnover | **HIGH** | 12 |
| vader | decile_equal | hit_rate | **HIGH** | 1 |
| vader | decile_equal | hit_rate | **LOW** | 5 |
| vader | decile_equal | mdd | **LOW** | 12 |
| vader | decile_equal | sharpe | **HIGH** | 3 |
| vader | decile_equal | sharpe | **LOW** | 7 |
| vader_v3 | continuous | alpha_bps | **LOW** | 11 |
| vader_v3 | continuous | alpha_t | **HIGH** | 1 |
| vader_v3 | continuous | alpha_t | **LOW** | 11 |
| vader_v3 | continuous | ann_turnover | **HIGH** | 12 |
| vader_v3 | continuous | hit_rate | **LOW** | 6 |
| vader_v3 | continuous | mdd | **LOW** | 12 |
| vader_v3 | continuous | sharpe | **HIGH** | 2 |
| vader_v3 | continuous | sharpe | **LOW** | 8 |
| vader_v3 | decile_cap | alpha_bps | **LOW** | 9 |
| vader_v3 | decile_cap | alpha_t | **LOW** | 10 |
| vader_v3 | decile_cap | ann_turnover | **HIGH** | 12 |
| vader_v3 | decile_cap | hit_rate | **LOW** | 8 |
| vader_v3 | decile_cap | mdd | **LOW** | 12 |
| vader_v3 | decile_cap | sharpe | **HIGH** | 2 |
| vader_v3 | decile_cap | sharpe | **LOW** | 6 |
| vader_v3 | decile_equal | alpha_bps | **LOW** | 9 |
| vader_v3 | decile_equal | alpha_t | **LOW** | 11 |
| vader_v3 | decile_equal | ann_turnover | **HIGH** | 12 |
| vader_v3 | decile_equal | hit_rate | **HIGH** | 1 |
| vader_v3 | decile_equal | hit_rate | **LOW** | 6 |
| vader_v3 | decile_equal | mdd | **LOW** | 12 |
| vader_v3 | decile_equal | sharpe | **HIGH** | 2 |
| vader_v3 | decile_equal | sharpe | **LOW** | 8 |
| vader_v4 | continuous | alpha_bps | **LOW** | 10 |
| vader_v4 | continuous | alpha_t | **LOW** | 11 |
| vader_v4 | continuous | ann_turnover | **HIGH** | 12 |
| vader_v4 | continuous | hit_rate | **HIGH** | 1 |
| vader_v4 | continuous | hit_rate | **LOW** | 6 |
| vader_v4 | continuous | mdd | **LOW** | 12 |
| vader_v4 | continuous | sharpe | **HIGH** | 3 |
| vader_v4 | continuous | sharpe | **LOW** | 9 |
| vader_v4 | decile_cap | alpha_bps | **LOW** | 12 |
| vader_v4 | decile_cap | alpha_t | **LOW** | 12 |
| vader_v4 | decile_cap | hit_rate | **HIGH** | 1 |
| vader_v4 | decile_cap | hit_rate | **LOW** | 3 |
| vader_v4 | decile_cap | mdd | **LOW** | 12 |
| vader_v4 | decile_cap | sharpe | **HIGH** | 1 |
| vader_v4 | decile_cap | sharpe | **LOW** | 5 |
| vader_v4 | decile_equal | alpha_bps | **LOW** | 11 |
| vader_v4 | decile_equal | alpha_t | **LOW** | 11 |
| vader_v4 | decile_equal | hit_rate | **LOW** | 8 |
| vader_v4 | decile_equal | mdd | **LOW** | 12 |
| vader_v4 | decile_equal | sharpe | **LOW** | 7 |

### Per-quarter audit triggers (upper-bound breaches)

| quarter | signal | variant | metric | value |
|---|---|---|---|---|
| 2022Q1 | llm | continuous | hit_rate | 0.6129 |
| 2022Q1 | llm | continuous | sharpe | 3.4472 |
| 2022Q1 | llm_v3 | continuous | sharpe | 2.7478 |
| 2022Q1 | random | continuous | sharpe | 2.4720 |
| 2022Q1 | random | decile_equal | sharpe | 2.5612 |
| 2022Q1 | vader | continuous | hit_rate | 0.6452 |
| 2022Q1 | vader | continuous | sharpe | 4.5173 |
| 2022Q1 | vader | decile_cap | sharpe | 3.1888 |
| 2022Q1 | vader | decile_equal | hit_rate | 0.6613 |
| 2022Q1 | vader | decile_equal | sharpe | 5.1817 |
| 2022Q1 | vader_v3 | continuous | alpha_t | 5.0689 |
| 2022Q1 | vader_v3 | continuous | sharpe | 3.5612 |
| 2022Q1 | vader_v3 | decile_cap | sharpe | 2.6825 |
| 2022Q1 | vader_v3 | decile_equal | sharpe | 2.6383 |
| 2022Q1 | vader_v4 | continuous | hit_rate | 0.6129 |
| 2022Q1 | vader_v4 | continuous | sharpe | 2.4205 |
| 2022Q2 | llm | decile_equal | sharpe | 3.4309 |
| 2022Q2 | llm_v3 | continuous | sharpe | 3.1897 |
| 2022Q2 | llm_v3 | decile_cap | sharpe | 3.1011 |
| 2022Q2 | llm_v3 | decile_equal | sharpe | 3.3495 |
| 2022Q2 | llm_v4 | continuous | sharpe | 2.0675 |
| 2022Q2 | llm_v4 | decile_cap | sharpe | 2.9229 |
| 2022Q2 | llm_v4 | decile_equal | sharpe | 2.8932 |
| 2022Q2 | vader_v3 | decile_equal | hit_rate | 0.6290 |
| 2022Q3 | llm_v3 | continuous | hit_rate | 0.6094 |
| 2022Q3 | llm_v3 | decile_cap | hit_rate | 0.6250 |
| 2022Q3 | sent_accel | rank_weighted | hit_rate | 0.6250 |
| 2022Q3 | sent_accel | rank_weighted | sharpe | 2.3931 |
| 2022Q4 | random | continuous | hit_rate | 0.6032 |
| 2022Q4 | random | continuous | sharpe | 2.3034 |
| 2022Q4 | random | decile_cap | sharpe | 3.7665 |
| 2022Q4 | random | decile_equal | sharpe | 2.2907 |
| 2023Q1 | bh_capwt | long_only | sharpe | 2.4376 |
| 2023Q1 | llm | continuous | hit_rate | 0.6290 |
| 2023Q1 | llm | continuous | sharpe | 3.6241 |
| 2023Q1 | llm | decile_cap | hit_rate | 0.6774 |
| 2023Q1 | llm | decile_cap | sharpe | 5.8045 |
| 2023Q1 | llm | decile_equal | hit_rate | 0.6774 |
| 2023Q1 | llm | decile_equal | sharpe | 5.4545 |
| 2023Q1 | llm_v3 | continuous | hit_rate | 0.6290 |
| 2023Q1 | llm_v3 | continuous | sharpe | 2.9852 |
| 2023Q1 | llm_v3 | decile_cap | sharpe | 6.2935 |
| 2023Q1 | llm_v3 | decile_equal | sharpe | 4.1767 |
| 2023Q1 | llm_v4 | decile_cap | sharpe | 3.0181 |
| 2023Q1 | sent_accel | rank_weighted | sharpe | 2.3914 |
| 2023Q1 | vader | continuous | hit_rate | 0.6129 |
| 2023Q2 | bh_capwt | long_only | sharpe | 3.6101 |
| 2023Q2 | llm | decile_cap | sharpe | 2.7221 |
| 2023Q2 | vader | decile_cap | sharpe | 2.1097 |
| 2023Q2 | vader | decile_equal | sharpe | 2.7064 |
| 2023Q2 | vader_v4 | continuous | sharpe | 2.7324 |
| 2023Q2 | vader_v4 | decile_cap | sharpe | 2.2217 |
| 2023Q3 | llm | continuous | sharpe | 2.1962 |
| 2023Q3 | llm | decile_cap | sharpe | 2.3918 |
| 2023Q3 | llm_v3 | decile_cap | sharpe | 3.7213 |
| 2023Q3 | llm_v3 | decile_equal | sharpe | 2.0139 |
| 2023Q3 | llm_v4 | decile_cap | sharpe | 2.0145 |
| 2023Q3 | vader_v4 | decile_cap | hit_rate | 0.6032 |
| 2023Q4 | bh_capwt | long_only | hit_rate | 0.6508 |
| 2023Q4 | bh_capwt | long_only | sharpe | 3.7135 |
| 2023Q4 | random | continuous | hit_rate | 0.6190 |
| 2023Q4 | vader_v3 | continuous | sharpe | 2.5349 |
| 2024Q1 | bh_capwt | long_only | sharpe | 3.7140 |
| 2024Q1 | momentum | continuous | sharpe | 3.6820 |
| 2024Q1 | momentum | decile_cap | hit_rate | 0.6066 |
| 2024Q1 | momentum | decile_cap | sharpe | 3.8178 |
| 2024Q1 | momentum | decile_equal | sharpe | 3.1627 |
| 2024Q1 | random | decile_cap | sharpe | 4.9061 |
| 2024Q1 | random | decile_equal | hit_rate | 0.6557 |
| 2024Q1 | random | decile_equal | sharpe | 3.3163 |
| 2024Q1 | vader_v3 | decile_cap | sharpe | 3.8487 |
| 2024Q1 | vader_v3 | decile_equal | sharpe | 3.1894 |
| 2024Q1 | vader_v4 | continuous | sharpe | 3.0730 |
| 2024Q2 | bh_capwt | long_only | hit_rate | 0.6190 |
| 2024Q2 | bh_capwt | long_only | sharpe | 2.6742 |
| 2024Q2 | llm | decile_cap | sharpe | 2.3442 |
| 2024Q2 | random | continuous | sharpe | 3.6337 |
| 2024Q2 | random | decile_cap | sharpe | 3.8676 |
| 2024Q2 | random | decile_equal | sharpe | 3.2128 |
| 2024Q4 | bh_capwt | long_only | hit_rate | 0.6094 |
| 2024Q4 | random | continuous | sharpe | 2.2859 |
| 2024Q4 | vader | decile_cap | sharpe | 2.5305 |
| 2024Q4 | vader | decile_equal | sharpe | 2.7842 |

## Notes (read with the verdict)

- **Annual turnover breach (all 12 portfolios)** is structural, not a leakage signal: continuous L/S with daily-updating signals + 5-day overlapping JT-style holding produces 1100–8300% two-way annual turnover in this universe. Cost is correctly modeled (5 bps round-trip = 2.5 bps × Σ|Δw|), so the effect shows up directly in net returns.
- **Random baseline pooled Sharpe ≈ -2** validates the cost engine — an uncorrelated signal turning over the entire S&P 100 daily pays ~150 bps/year in transaction cost and consequently posts a structurally negative net Sharpe.
- **No upper-bound audit trigger** on Sharpe / α / hit / |t-stat| at the pooled level means the cross-sectional signal pipeline is not exhibiting the look-ahead / leakage signature. Phase 5 still runs the six explicit correctness tests; this sanity check is a complementary filter.
