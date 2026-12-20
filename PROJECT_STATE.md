# Trading Bot — Project State

## Purpose
Recovery checkpoint for continuing development in a new ChatGPT conversation. GitHub is the source of truth for code and workflow state; this document records project context and decisions.

## Current target

As of 2026-12-19 the operational baseline is the [Kraken 15-minute replay](KRAKEN_BACKTEST.md) and the [forward paper account](PAPER_TRADING.md). The historical simulation lost 12.76% at the assumed 0.90% round-trip cost. Keep the system in paper mode. Telegram delivery remains disabled for scheduled scans.

## Development cadence
Batch development: BUILD -> BUILD -> BUILD -> CODE QUALITY -> HISTORICAL BACKTEST -> ANALYSIS. Sensitive LIVE/risk/execution changes are validated immediately.

## Architecture / principles
- Candle convention: candle 0 = forming candle; candle 1 = latest fully closed candle. Research/backtest must not trade on candle 0.
- Historical replay is the research path.
- LIVE signal path is separate from research scoring experiments.
- Code Quality is the safety gate before a new historical backtest.
- Historical backtest artifacts are used for quantitative analysis.
- Research evidence is persisted separately from signal logic and linked to the source commit/artifact.
- Operational audit events are append-only and hash chained; verification must fail loudly on tampering.
- Strategy lifecycle transitions are explicit; nothing auto-promotes a research result to LIVE.
- Execution realism is research-only until a dedicated validation cycle approves its use in production.
- Market-data freshness/integrity is observable rather than silently assumed.

## Current components
- Historical Backtest GitHub Actions workflow operational.
- Code Quality workflow operational.
- Signal Analytics includes weighted evidence metrics.
- `research_scoring.py` provides research-only continuous Trend / Momentum / Setup scores, normalized 0-100.
- Research scoring intent:
  - Trend: continuous price-vs-EMA50 distance + Ichimoku direction.
  - Momentum: continuous RSI position + MACD histogram.
  - Setup: Bollinger + Fibonacci + Price Action evidence with neutral evidence preserved.
- `signal_engine_replay_adapter_fast.py` uses research continuous categories for historical classification while retaining legacy production categories for comparison.
- `research_score_analysis.py` measures score separation across train/validation/OOS without selecting a production threshold.
- Dedicated research scoring and score-analysis tests exist.
- `research/evidence_store.py` records research evidence with source commit, artifact, verdict and a hash chain.
- `strategy_lifecycle.py` defines explicit RESEARCH -> CANDIDATE -> SHADOW -> PAPER -> LIVE stages plus MONITORING/DECAYED/DISABLED states and configurable decay diagnostics.
- `audit_ledger.py` provides a generic append-only hash-chained operational audit ledger.
- `trade_history.py` now adds hash-chain fields to sent Telegram trade records while retaining the existing 7-day retention requirement.
- `execution_realism.py` provides research-only ADV capacity, fixed/linear/square-root impact and explicit net-return calculations.
- `market_data_quality.py` provides OHLCV integrity and freshness checks.

## Earlier Binance research baseline
- Historical Backtest #30 completed successfully on 2026-08-26 after the continuous research-scoring batch.
- Artifact publication succeeded.
- The run still reports only Node.js 20 deprecation warnings; no workflow failure.
- Current 6-month OOS snapshot:
  - 5m: portfolio return -1.3297%, PF 0.36; unsuitable for the current research focus.
  - 15m: portfolio return -0.4544%, PF 0.69; no demonstrated edge.
  - 1h: portfolio return +0.5143%, PF 1.52, expectancy +0.0147%; promising but still too small for a profitability claim.
- Continuous score separation ranks timeframes: 1h > 5m > 15m.
- 1h currently has the strongest score separation (high-score vs low-score win-rate lift about +4.09 percentage points), but monotonicity is NOT consistent across all train/validation/OOS partitions.
- Therefore 1h is the primary research timeframe for the next diagnostic cycle, not a LIVE or production recommendation.

## Earlier research implementation
The continuous research-scoring batch is validated by Code Quality + Historical Backtest. It is research-only and must not be moved into LIVE based on this result.

## Matched entry study, 2026-12-19

The [January–March 2026 Kraken timing study](entry_study/README.md) is complete. Net paper return was −3.44% versus a median of −3.37% across 4,999 same-day four-hour controls. The prespecified one-sided tail share was 0.5362. The secondary test that held clock time fixed and varied dates gave −5.57% for the median control and a tail share of 0.0128. Both tests used the same fixed December basket. See the [frozen protocol](entry_study/PROTOCOL.md) and [evidence](entry_study/summary.json). No production strategy or trading changes.

## Fixed-time direction study, 2026-12-19

The [July–December 2025 direction study](direction_study/README.md) is complete. There were 427 plans on nine markets with data. HYPE was absent. Four-hour direction accuracy was 199/427 (46.60%) versus a matched expectation of 50.45%. The prespecified one-sided tail share was 0.9664 and the weekly block interval for the difference was −8.30 to +0.69 percentage points. The bot returned −10.67% net and reversing every direction returned −9.37% with 0.90% assumed costs. The original account lost 0.26% even at zero modeled costs. The study is retrospective and does not establish a reliable directional edge. See the [frozen protocol](direction_study/PROTOCOL.md) and [evidence](direction_study/summary.json). No production or control settings changed.

## V2 paired forward experiment, 2026-12-19

The [V2 study](shadow_v2/README.md) runs alongside the original V1. The [prespecified protocol](shadow_v2/PROTOCOL.md) and engine were fixed at 5295390f6112b3e807459afbdfcc0a34a3730f65 before the Q1 diagnostic. Of 65,203 historic evaluations, 320 reached the liquidity check. Historical order books were unavailable, so no return or fill rate was inferred. The [development run](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50538578024) reproduced ten decisions on a recent V1 journal. It is excluded from the paired accounts.

## Active research focus on this branch, 2026-12-19

[The V3.0 study](quant_lab/README.md) did not establish a selection advantage. The follow-up [V3.1 experiment](quant_lab/regimes/README.md) used 402 weeks, historical USD market selection, five portfolio policies and three execution assumptions. The adaptive regime filter and mean-reversion tilt failed the [prespecified criteria](quant_lab/regimes/PROTOCOL.md). See the [audit](quant_lab/regimes/evidence/audit.json) and [full results](quant_lab/regimes/evidence/summary.json). V3 stays offline in research. The datasets are historical and the evidence does not support a trading or ML rollout.

[V3.2](quant_lab/brake/README.md) measured the daily risk warning and 1% minimum purchase separately and together. On the same 402 historical weeks the warning preceded a 5% BTC decline within seven days in 31 of 124 resolved cases against a 29.94% matched reference rate. The combined rules reduced fees and drawdown but failed both evaluation windows at comparable volatility. The separate 11-week retrospective extension used a narrower universe and a different clock. The [verified run](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50547910097) reconciled 48 simulated accounts. V3.2 remains offline. See [results](quant_lab/brake/evidence/summary.json) and [audit](quant_lab/brake/evidence/audit.json).

[V3.3](quant_lab/selection/README.md) ranked the strongest half of each weekly basket against equal weights and the V3.1 allocation, all scaled to the same decision-time volatility forecast. The [verified run](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50549230592) passed 160 tests and reconciled 120 simulated accounts. The new ranking beat equal weights in just one of seven longer windows. In recent USD its advantage fell from 1.52 percentage points to 0.18 without the assumed 5 USD minimum and reversed with the observed pair limits. Both EUR checks failed. The [exploratory V3.1 comparison](quant_lab/selection/evidence/incumbent.json) favors the scaled incumbent in six longer windows but only the overlapping early 2019–2022 samples exclude zero. V3.3 stays offline. The new EUR and early USD samples are retrospective.

[V3.4](quant_lab/sizing/README.md) measured inverse volatility and equal weights with and without a size check, alongside V3.1. The [verified run](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50550556718) passed 172 tests and reconciled 360 paper accounts. V3.4 failed the historical criteria. The EUR 100 account was inactive, EUR 250 had an excessive risk gap, and EUR 1000 trailed the incumbent in all three windows. The [isolated EUR study](https://github.com/Zhari97/Trading-bot-System-/tree/study/kraken-v34-forward/quant_lab/sizing) is frozen at 5183250398d027564cdf42888bf1a515abe3c7b1 except for its observation date. Its preflight verified ten pairs. A weekly task advances the date for 14 Mondays from 2026-12-21 to 2027-03-22. No real orders.

[V3.4 follow-up, 2026-12-20](quant_lab/rebalance/README.md) isolated waiting for executable orders from shrinking the basket with the same incremental risk check. Across 288 portfolios the [verified comparison](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50609626950) replicated 144 references. Reducing the basket led in seven of eight main comparisons. All eight intervals included zero and all four 250-unit risk gaps exceeded 0.50 percentage points. Neither policy qualified. The scheduled EUR experiment is unchanged.

## Next step

Keep the isolated EUR observation branch frozen except for its scheduled Monday date. The first decision is on 2026-12-21 and the first completed week on 2026-12-28. Track whether cash targets leave residual inventory, distinguish exchange-specific constraints from the assumed minimum, and assess risk differences before interpreting returns. V3.1 remains a research reference. Keep V1, V2, main and Telegram unchanged.

## Prior 1h research ideas

1. Focus the next diagnostic cycle on 1h.
2. Run a chronological/walk-forward stability analysis of score separation by partition and market regime; do not optimize against OOS.
3. If the 1h relationship remains stable, expand the analysis to multi-timeframe confirmation (15m + 1h) without changing LIVE logic.
4. Only after stable evidence, evaluate realistic costs/slippage and broader robustness.
5. Build Whale Intelligence as a separate research feature and test it independently before any composite-score integration.
6. Use the evidence/lifecycle/audit foundation to track research maturity and post-deployment decay.

## Do not do
- Do not launch multiple identical Historical Backtests.
- Do not call a small sample profitable based on PF alone.
- Do not optimize against OOS.
- Do not move research scoring into LIVE without a dedicated validation cycle.
- Do not treat the 1h result as a trading recommendation yet.
- Do not let an LLM directly determine trade execution.
- Do not treat whale transfers as buy/sell signals without event classification and OOS evidence.

## Recovery rule
For a new chat: read this file first, inspect latest commits/workflows/artifacts, then continue from Next step.

## Roadmap
1. Signal Analytics and scoring integrity
2. Market Regime Engine
3. Multi-timeframe context
4. Realistic execution costs/slippage
5. Walk-forward + Monte Carlo validation
6. Shadow/paper trading
7. Only later consider ML and real capital

## Architecture additions from reviewed open-source projects
- Evidence/provenance registry: implemented as research-only infrastructure.
- Explicit strategy lifecycle + configurable decay monitoring: implemented, not auto-promoting.
- Tamper-evident operational audit: implemented and Telegram trade history is hash chained.
- Execution realism helpers: implemented separately from LIVE logic.
- Data freshness/integrity guard: implemented separately from signal logic.
- Future terminal/dashboard should consume these stores rather than embed business logic in the UI.
