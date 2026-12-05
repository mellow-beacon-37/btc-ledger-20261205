# Strategy

## Goal

Start with 1.0 BTC of paper money and trade ETH, SOL and RAY against BTC on
15-minute candles. The score is `F × (1 − D)`: final BTC after flattening
everything, multiplied by one minus the worst equity drawdown. Gains and
drawdown control matter equally — a 5% gain with a 5% drawdown scores below
simply holding BTC. So this bot is a **patient trend follower with a
drawdown brake**, not a high-frequency trader.

## Signals (per asset, from log-close prices only)

Each asset keeps a fast EMA (12 candles) and a slow EMA (16 candles) of the
log of its BTC-denominated close price. The bot never looks at absolute
price levels — only at ratios and EMA gaps — so it is scale-free.

- **Enter long** when the fast EMA sits above the slow EMA by more than
  0.001 in log terms (a confirmed uptrend) and the asset has had at least 24
  candles for the EMAs to settle, and at least 6 steps have passed since
  that asset's last trade. Re-entry requires the trend to still be intact.
- **Exit** when the fast EMA falls back below the slow EMA by more than
  0.004 in log terms (a genuine reversal, not one noisy candle), and the
  position has been held at least 8 steps.
- **Cooldown:** at most one trade per asset per 6 steps, so a single noisy
  candle cannot flip the bot in and out.

## Sizing

Each buy risks **40% of total holdings** `E` (BTC balance + all positions
valued at latest close). At most 3 positions at once, and a buy is only
placed when the BTC balance actually covers the spend — the bot never
orders money it does not hold. Exits sell the whole position (100%). The
20% minimum trade size is always respected (40% > 20%). With the 0.3% fee
and next-open fills, the bot trades rarely (3 filled trades on the practice
window) — every trade must survive one candle of fill lag, so only
sustained trends are worth entering.

## Drawdown guard

The bot tracks total holdings `E` against its running peak. If `E` falls
more than **5%** below its peak, the bot flattens every position (selling
each asset as its line arrives) and stays flat until equity recovers to
within 2.5% of the peak. The guard is deliberately loose: normal
trend-following wiggles (1–3%) must not shake the bot out of a winning
position, but a real 5% slide gets cut before it can sink the score.

## Money math

All accounting is exact integer math in pBTC (10^-12 BTC) and 10^-12 units.
Fills are replicated exactly as the rules state: a buy spends
`floor(E × pct / 100)`, pays the 0.3% fee, and buys at the next candle's
open; a sell computes its quantity from `E` and the latest close and takes
the fee on the proceeds at the next open. Floats are used only for
log-price EMA signals, never for position accounting.

## Determinism

No randomness, no wall clock, no dict-order dependence. The same input
lines always produce byte-identical decisions.
