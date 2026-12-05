#!/usr/bin/env python3
"""BTC Ledger bot — drawdown-guarded trend follower.

Trades ETH, SOL, RAY against BTC on 15-minute candles. One JSON decision
per input line, deterministic, stdlib only.

Design (see STRATEGY.md for the full write-up):
- Per asset, track log-close fast/slow EMAs (6 vs 10 candles). Enter long
  when the fast EMA sits above the slow EMA; exit when the fast EMA falls
  back below the slow EMA by the exit threshold.
- Cooldown after each trade in an asset so one noisy candle cannot flip us.
- Equity drawdown guard: track total holdings E (BTC balance + positions at
  latest close). If E falls more than GUARD below its running peak, flatten
  every position and stay flat until a fresh confirmed uptrend appears (a
  fast-EMA crossover above the entry threshold) or equity recovers to
  within half the guard of the peak. The guard is deliberately loose:
  normal trend-following wiggles (1–3%) must not shake the bot out of a
  winning position, but a real 5% slide gets cut before it can sink the
  score. Note: the recovery test must include the fresh-uptrend case —
  once flattened, equity sits in BTC and can never climb back to the peak
  on its own, so an equity-only recovery test would leave the bot flat
  forever after one trigger (fixed in round 2).
- All money math in exact integers (pBTC = 1e-12 BTC, qty in 1e-12 units).
  Floats are used only for log-price EMA signals, never for accounting.
"""
import json
import math
import os
import sys

ASSETS = ("ETH", "SOL", "RAY")
BTC0 = 10 ** 12


def _env_int(name, default):
    try:
        return int(os.environ[name])
    except Exception:
        return default


def _env_float(name, default):
    try:
        return float(os.environ[name])
    except Exception:
        return default


# Tunable parameters (defaults = shipped strategy; env overrides for tuning).
# Round-2 shipped values: faster EMAs + zero entry margin catch the trend
# early, 50% sizing puts the whole bankroll into the two strongest
# early signalers (ETH, RAY on the practice window); the pending-spend
# reservation makes the second 50% buy queue to the next step instead of
# being rejected by the grader.
FAST_LEN = _env_int("MF_FAST", 6)          # fast EMA length (candles)
SLOW_LEN = _env_int("MF_SLOW", 10)         # slow EMA length (candles)
ENTRY_THR = _env_float("MF_ENTRY", 0.0)    # log fast-slow gap to enter
EXIT_THR = _env_float("MF_EXIT", -0.004)   # log fast-slow gap to exit
BUY_PCT = _env_int("MF_BUY_PCT", 50)       # % of total holdings per buy
SELL_PCT = _env_int("MF_SELL_PCT", 100)    # % of holdings to sell on exit
COOLDOWN = _env_int("MF_COOLDOWN", 6)      # steps between trades, per asset
GUARD = _env_float("MF_GUARD", 0.05)       # equity drawdown that flattens
MAX_POS = _env_int("MF_MAXPOS", 3)         # max simultaneous positions
MIN_HOLD_STEPS = _env_int("MF_MINHOLD", 8)  # min steps to hold before exit
WARMUP = _env_int("MF_WARMUP", 24)         # candles before any entry (EMA settle)


def value(qty, price):
    return qty * price // 10 ** 12


class AssetState:
    __slots__ = ("ema_fast", "ema_slow", "n", "last_trade_step",
                 "entry_step", "prev_up")

    def __init__(self):
        self.ema_fast = None
        self.ema_slow = None
        self.n = 0
        self.last_trade_step = -10 ** 9
        self.entry_step = -10 ** 9
        self.prev_up = False


def main():
    btc = BTC0
    pos = {a: 0 for a in ASSETS}
    pending = {}  # asset -> ("buy", spend) | ("sell", qty)
    latest_close = {a: 0 for a in ASSETS}
    st = {a: AssetState() for a in ASSETS}
    step = 0
    last_asset_idx = -1
    peak = BTC0
    guard_on = False

    af = 2.0 / (FAST_LEN + 1)
    aslow = 2.0 / (SLOW_LEN + 1)

    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
            asset = d["asset"]
            op = int(d["open"])
            cl = int(d["close"])
        except Exception:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        if asset not in st:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue

        idx = ASSETS.index(asset)
        if idx <= last_asset_idx:
            step += 1
        last_asset_idx = idx

        # --- settle any pending order for this asset at this candle's open
        if asset in pending:
            kind, arg = pending.pop(asset)
            if kind == "buy":
                spend = arg
                cost = spend * 9970 // 10000
                qty = cost * 10 ** 12 // op
                btc -= spend
                pos[asset] += qty
            else:
                qty = arg if arg <= pos[asset] else pos[asset]
                if qty > 0:
                    btc += value(qty, op) * 9970 // 10000
                    pos[asset] -= qty
        latest_close[asset] = cl

        # --- update log-price EMAs
        s = st[asset]
        lp = math.log(cl)
        if s.ema_fast is None:
            s.ema_fast = lp
            s.ema_slow = lp
        else:
            s.ema_fast += af * (lp - s.ema_fast)
            s.ema_slow += aslow * (lp - s.ema_slow)
        s.n += 1
        gap = s.ema_fast - s.ema_slow
        up = gap > ENTRY_THR
        fresh_up = up and not s.prev_up
        s.prev_up = up

        # --- equity, peak, drawdown guard
        E = btc + sum(value(pos[a], latest_close[a]) for a in ASSETS
                      if latest_close[a] > 0)
        if E > peak:
            peak = E
        if not guard_on and E < peak * (1.0 - GUARD):
            guard_on = True
        # Recovery: once flattened, E sits in BTC and can never climb back
        # to peak on its own, so an E-only recovery test would leave the
        # bot flat forever after one trigger. Clear the guard on a fresh
        # confirmed uptrend instead (the documented behaviour), or on
        # equity recovery while still holding.
        if guard_on and (E >= peak * (1.0 - GUARD * 0.5) or fresh_up):
            guard_on = False

        action = "hold"
        pct = None
        holding = pos[asset] > 0
        cooled = (step - s.last_trade_step) >= COOLDOWN
        npos = sum(1 for a in ASSETS if pos[a] > 0)

        if guard_on:
            # flatten everything, one asset per line as its line arrives
            if holding and cooled:
                action, pct = "sell", 100
        elif holding:
            down = gap < EXIT_THR
            held_long = (step - s.entry_step) >= MIN_HOLD_STEPS
            if down and held_long and cooled:
                action, pct = "sell", SELL_PCT
        else:
            if (up or fresh_up) and cooled and npos < MAX_POS and s.n >= WARMUP:
                spend = E * BUY_PCT // 100
                # Reserve pending buys: a buy's spend is committed from
                # decision until its fill at the next candle's open, so a
                # second buy in the same step may only use what is left
                # after the reserved spends. Without this the grader rejects
                # the second buy (round 1: step-232 SOL buy rejected).
                reserved = sum(v[1] for v in pending.values()
                               if v[0] == "buy")
                if spend > 0 and spend <= btc - reserved:
                    action, pct = "buy", BUY_PCT

        if action == "buy":
            pending[asset] = ("buy", E * BUY_PCT // 100)
            s.last_trade_step = step
            s.entry_step = step
        elif action == "sell":
            qty = (E * pct // 100) * 10 ** 12 // cl
            qty = qty if qty <= pos[asset] else pos[asset]
            if qty > 0:
                pending[asset] = ("sell", qty)
                s.last_trade_step = step
            else:
                action, pct = "hold", None

        if action == "hold":
            out.write('{"action":"hold"}\n')
        else:
            out.write('{"action":"%s","pct":%d}\n' % (action, pct))
        out.flush()

    sys.exit(0)


if __name__ == "__main__":
    main()
