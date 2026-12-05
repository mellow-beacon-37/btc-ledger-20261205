# Strategy

## Goal

Start with 1.0 BTC of paper money and trade ETH, SOL and RAY against BTC on
15-minute candles. The score is `F × (1 − D)`: final BTC after flattening
everything, multiplied by one minus the worst equity drawdown. Gains and
drawdown control matter equally — a 5% gain with a 5% drawdown scores below
simply holding BTC. So this bot is a **patient trend follower with a
drawdown brake**, not a high-frequency trader. (Round-2 revision: faster
EMAs, zero entry margin, and full 50% sizing — see below.)

## Signals (per asset, from log-close prices only)

Each asset keeps a fast EMA (6 candles) and a slow EMA (10 candles) of the
log of its BTC-denominated close price. The bot never looks at absolute
price levels — only at ratios and EMA gaps — so it is scale-free.

- **Enter long** as soon as the fast EMA sits above the slow EMA at all
  (entry threshold 0.0 in log terms — any fast-above-slow crossover counts,
  no confirmation margin) and the asset has had at least 24 candles for
  the EMAs to settle, and at least 6 steps have passed since that asset's
  last trade. Re-entry requires the trend to still be intact. The zero
  margin matters: on the practice window it buys ETH at step 24 and RAY at
  step 40, catching the whole second-half rally; a 0.001 margin buys the
  same assets a few steps later at slightly worse prices (score 1.0690 vs
  1.0728).
- **Exit** when the fast EMA falls back below the slow EMA by more than
  0.004 in log terms (a genuine reversal, not one noisy candle), and the
  position has been held at least 8 steps. On the practice window no exit
  ever triggers — both positions ride the rally to the end — but the exit
  path is live code, verified on faster-exit parameter sets that do sell
  (e.g. exit −0.002 trades 11–13 times on the same window).
- **Cooldown:** at most one trade per asset per 6 steps, so a single noisy
  candle cannot flip the bot in and out.

## Sizing

Each buy risks **50% of total holdings** `E` (BTC balance + all positions
valued at latest close). At most 3 positions at once, and a buy is only
placed when the BTC balance actually covers the spend **after reserving
the spend of buys still waiting to fill** — the bot never orders money it
does not hold. A buy's spend is reserved from decision until its fill at
the next candle's open, and until the fill its BTC still counts in total
holdings `E`. This reservation is the round-2 fix: round 1 sized at 40%
and let two buys fire in one step, so the grader rejected the second
(step-232 SOL) because the BTC balance minus the first buy's pending spend
could not cover it — the graded round-1 result was 2 filled trades instead
of 3. With 50% sizing the second buy queues to the next step, after the
first buy has filled. Two 50% buys fully invest the bankroll in the two
strongest early signalers (ETH, RAY on the practice window); a third asset
can only be bought if BTC remains, so the bot is effectively a
two-position, fully-invested trend holder. Exits sell the whole position
(100%). The 20% minimum trade size is always respected (50% > 20%). With
the 0.3% fee and next-open fills, the bot trades rarely (2 filled trades
on the practice window) — every trade must survive one candle of fill lag,
so only sustained trends are worth entering. Faster, more active variants
were tested (6/10 EMAs, entry 0.0, exit −0.001/−0.002, cooldown 1–2: up to
23 trades) and all scored worse (best 1.0338) — whipsaws and fees bleed
more than the extra trades earn on this window.

## Drawdown guard

The bot tracks total holdings `E` against its running peak. If `E` falls
more than **5%** below its peak, the bot flattens every position (selling
each asset as its line arrives) and stays flat until a fresh confirmed
uptrend appears (a fast-EMA crossover above the entry threshold) or equity
recovers to within 2.5% of the peak. The guard is deliberately loose:
normal trend-following wiggles (1–3%) must not shake the bot out of a
winning position, but a real 5% slide gets cut before it can sink the
score. A tighter guard (2% / 1.5%) was tested in round 2 and rejected: it
fires repeatedly in flat chop, and the flatten/re-enter cycle bleeds fees
and fill lag (full-window score 0.96 / 0.90). The fresh-uptrend recovery
is also a round-2 fix: once flattened, equity sits in BTC and can never
climb back toward the peak on its own, so an equity-only recovery test
would leave the bot flat forever after a single trigger.

## Money math

All accounting is exact integer math in pBTC (10^-12 BTC) and 10^-12 units.
Fills are replicated exactly as the rules state: a buy spends
`floor(E × pct / 100)`, pays the 0.3% fee, and buys at the next candle's
open; a buy is rejected when its spend exceeds the BTC balance less the
spend of buys still waiting to fill; a sell computes its quantity from `E`
and the latest close (or the whole position if that is smaller) and takes
the fee on the proceeds at the next open; a sell that would exceed the
position sells the whole position. Floats are used only for log-price EMA
signals, never for position accounting.

## Determinism

No randomness, no wall clock, no dict-order dependence. The same input
lines always produce byte-identical decisions.

## Practice-window results (round 2, fixed engine, per-field pBTC data)

| Window | Score (BTC) | F (BTC) | Worst drawdown D | Trades filled |
|---|---|---|---|---|
| Full 1–288 | **1.0728** | 1.0999 | 2.47% | 2 |
| Half 1–144 | 0.9869 | 1.0052 | 1.82% | 2 |
| Half 145–288 | 1.0550 | 1.0777 | 2.10% | 2 |

- Graded round-1 result was 1.0435 / F 1.0640 / D 1.93% / 2 trades; the
  fixed engine reproduces it to ~0.01% (1.0434 / 1.0639 / 1.92% / 2), so
  the round-2 numbers above are on a verified engine. Round 2 beats the
  graded round-1 score by +0.0293.
- Half-window note: the first half is flat (all three assets end it within
  ±0.9% of start). The bot's two first-half trades both finish the half UP
  in final value (F 1.0052) — the 0.9869 half score is entirely the 1.82%
  intraday drawdown from holding the eventual winners through flat chop,
  not a loss. The same character as round 1's 0.9908 first half, slightly
  larger only because the positions are bigger (50% vs 40%). The second
  half wins clearly (1.0550). No parameter set was found that both clears
  1.07 on the full window and keeps the first-half score above 0.995:
  delaying all entries past the chop (warmup 144) makes the first half
  exactly 1.0000 but caps the full window at 1.0510, and a tight 2% guard
  collapses the full window to 0.9605 — so the small, explained first-half
  drawdown dip is kept in exchange for the full-window win.
- Trade log (full window): step 24 ETH buy 50%; step 40 RAY buy 50%.
  No sells (no reversal); SOL never signals with these EMAs.
