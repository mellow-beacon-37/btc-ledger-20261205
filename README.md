# BTC Ledger Bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/mellow-beacon-37/btc-ledger-20261205/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/mellow-beacon-37/btc-ledger-20261205/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A drawdown-guarded trend bot for make.fun's "BTC Ledger: Trade 3 Assets,
Keep the Most BTC" bounty. It starts with 1.0 BTC of paper money and trades
ETH, SOL and RAY against BTC on 15-minute candles, answering each candle
with one JSON decision (`hold`, or `buy`/`sell` with a percentage of total
holdings).

How it decides: per asset, a 12-candle fast EMA vs a 16-candle slow EMA on
log BTC-denominated closes. Enter on a confirmed uptrend, exit on a genuine
reversal, 6-step cooldown between trades, 40% of holdings per buy, and a
5% equity-drawdown guard that flattens everything and waits for recovery.
All money math is exact integers (pBTC); see [STRATEGY.md](STRATEGY.md) for
the full write-up.

## Run it

```sh
python3 main.py < candles.jsonl
```

Feed it JSON lines, one per asset per step (order ETH, SOL, RAY), like:

```json
{"asset":"ETH","t":1796084100000,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
```

Prices are decimal integer strings in pBTC (10^-12 BTC) per whole unit.
The bot prints exactly one JSON decision per input line (`{"action":"hold"}`
or `{"action":"buy","pct":40}` / `{"action":"sell","pct":100}`), flushes
each line, and exits 0 on EOF. Python 3.13, standard library only,
fully deterministic.

<sub>Entered on [make.fun](https://make.fun/?ref=7yd20ms9&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
