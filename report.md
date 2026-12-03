# Assignment 4 — Part 4.2: Indicators, Simulated Trading, and Backtesting

## Repository and implementation commit
- Repository: https://github.com/clarissaalessi1-creator/market-workstation-5
- Implementation commit: `04e69e3eaf4d5cc42aa97f2aae09aae15dc3a7be` (subsequent report-only commit differs).
- Demonstration: https://drive.google.com/file/d/18yxrVTzp8qoUnVd_sAxu5tA1w6-d_msY/view?usp=sharing

## Workstation and strategy
NOVA TERMINAL extends the AAPL one-minute market workstation from Part 4.1. The Vue dashboard displays candlesticks, volume, configurable short and long simple moving averages (default 10 and 30), and buy/sell crossover markers. The FastAPI endpoint `/api/backtest?short=5&long=20` recalculates the strategy from stored historical candles. The dashboard displays simulated order status, fills, cash, shares, realized and unrealized P/L, equity, return and maximum drawdown.

## Execution and accounting assumptions
Only completed candles enter the strategy. Each SMA is the arithmetic mean of the most recent N completed closes; no value is emitted before N observations. A buy crossover occurs when the short SMA moves from at or below the long SMA to above it; a sell crossover reverses that relationship. A signal at candle close creates an eligible order for the next completed candle's open, not the current open. The final pending order remains unfilled. Starting cash is $10,000, fees are $1 per fill, and the strategy holds at most one long position with whole shares and no leverage. Entry fees are included in cost basis; exit fees reduce sale proceeds. Unrealized P/L is marked at the last completed close. Equity equals cash plus marked position value; return is relative to starting equity, and drawdown measures the largest peak-to-trough percentage decline. Unfinished candles may appear on the price chart but do not affect strategy signals or fills.

## Verification and evidence
On December 3, 2026, local Python test discovery returned **7 tests, OK**, and the Chromium browser test returned **1 passed (3.4 seconds)**. GitHub Actions run 19 completed successfully: https://github.com/clarissaalessi1-creator/market-workstation-5/actions/runs/47188662422

- Independent SMA reference: Python's standard-library `statistics.mean` over explicit rolling slices, compared with the production SMA for windows 2 and 3. A hand-calculated three-period reference also checks warm-up and values. Independent sign-change comparisons verify crossover signals.
- Incremental calculation: `RollingSMA.update` consumes one close at a time using a bounded queue and running sum. Its outputs are compared with the batch interface and independent reference. Prefix backtests also check that adding later observations does not change earlier indicator outputs.
- Accounting: with $100 cash and $1 fee, a buy at $14 purchases 7 shares and leaves $1 cash. At a $14 mark, equity is $99 and unrealized P/L is -$1. Selling at $7 yields $48 net proceeds and $49 final cash, and realized P/L is -$51. Tests also check pending versus filled orders and exclude an unfinished final candle.
- Browser verification: Playwright uses deterministic mocked API responses to check dashboard rendering, parameter changes, validation errors, and playback controls. It is a UI smoke test, not a live Yahoo integration test.
- Manual verification: the dashboard displayed 3,578 completed candles and 148 crossovers with default 10/30 parameters in a local screenshot. Changing to 5/20 and running the backtest was reported successful. The demonstration is linked above.
- Push-time CI runs Python tests, frontend build and Chromium browser tests.

## Interpretation and limitations
The backtest demonstrates reproducible strategy and accounting behavior under the stated assumptions, not future profitability. It uses finalized stored historical candles, so late arrivals or retrospective revisions can change historical results; it does not reconstruct the exact information receipt timeline. Next-bar open execution avoids same-bar lookahead but assumes execution at the recorded open without spread, slippage, market impact, partial fills or taxes. The single-symbol sample is not an out-of-sample evaluation. The simulated account is a historical strategy simulation, not a live brokerage account. Part 4.1's separate quote stream and recorded candle playback remain in the application; continuous upstream quote delivery is not established by the earlier screenshot.

## Supporting files
- `backend/strategy.py` — SMA, crossover, simulated orders/fills and accounting
- `backend/test_strategy.py` — indicator and accounting verification
- `backend/test_ingestion.py` — duplicate, revision and late-arrival checks
- `frontend/src/App.vue` — dashboard and controls
- `frontend/tests/dashboard.spec.cjs` — browser smoke test
- `.github/workflows/checks.yml` — automated checks on pushes and pull requests
- `README.md` and `docs/design-notes.md` — setup and architecture
