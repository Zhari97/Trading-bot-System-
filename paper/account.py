"""Single-position simulator for closed BTCUSDT hourly candles. No broker I/O."""
from dataclasses import asdict, dataclass, field
from math import isfinite

from cost_model import CostModel, net_pnl_pct
from historical_replay import evaluate_forward_result
from research_config import TRADE_PLAN


# Percent of entry notional. Spread and slippage are round-trip assumptions.
SCENARIOS = {
    "gross": CostModel(),
    "base": CostModel(entry_fee_pct=0.10, exit_fee_pct=0.10, spread_pct=0.02, slippage_pct=0.04),
    "stress": CostModel(entry_fee_pct=0.10, exit_fee_pct=0.10, spread_pct=0.04, slippage_pct=0.16),
}


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError("Expected a finite number")
    return float(value)


def strength(score, direction):
    score = number(score)
    if not 0 <= score <= 100 or direction not in ("LONG", "SHORT"):
        raise ValueError("Invalid score or direction")
    return score if direction == "LONG" else 100 - score


@dataclass(frozen=True)
class Position:
    candle_index: int
    direction: str
    entry: float
    stop_loss: float
    take_profit: float
    notional: float


@dataclass
class PaperAccount:
    initial: float = 10_000.0
    allocation_pct: float = TRADE_PLAN["max_account_allocation_pct"]
    scenario: str = "base"
    balance: float = field(init=False)
    position: Position | None = field(default=None, init=False)
    last_index: int = field(default=-1, init=False)
    ledger: list = field(default_factory=list, init=False)

    def __post_init__(self):
        if number(self.initial) <= 0 or self.scenario not in SCENARIOS:
            raise ValueError("Invalid capital or cost scenario")
        if not 0 < number(self.allocation_pct) <= TRADE_PLAN["max_account_allocation_pct"]:
            raise ValueError("Invalid allocation")
        self.balance = self.initial

    def _check_index(self, index):
        if type(index) is not int or index <= self.last_index:
            raise ValueError("Duplicate or out-of-order candle")

    def enter(self, index, direction, entry, stop_loss, take_profit):
        """Only information known at the signal close is accepted here."""
        self._check_index(index)
        if self.position or self.balance <= 0:
            raise ValueError("Account not available")
        entry, stop_loss, take_profit = map(number, (entry, stop_loss, take_profit))
        if min(entry, stop_loss, take_profit) <= 0 or not (
            (direction == "LONG" and stop_loss < entry < take_profit)
            or (direction == "SHORT" and take_profit < entry < stop_loss)
        ):
            raise ValueError("Invalid trade plan")
        size = self.balance * self.allocation_pct / 100
        self.position = Position(index, direction, entry, stop_loss, take_profit, size)
        self.last_index = index

    def on_closed_candle(self, index, high, low, close):
        """Advance one bar. The existing replay resolves ambiguous bars stop-first."""
        self._check_index(index)
        if not self.position or index != self.last_index + 1:
            raise ValueError("Expected the next bar of an open position")
        if not 0 < number(low) <= number(close) <= number(high):
            raise ValueError("Invalid bar")
        result = evaluate_forward_result(asdict(self.position), [
            {"high": high, "low": low, "close": close}
        ])
        if result["outcome"] == "OPEN":
            self.last_index = index
            return None
        return self.settle(index, result["outcome"], result["exit"])

    def settle(self, index, outcome, price):
        """Book a verified stop or target, including exits from archived replays."""
        self._check_index(index)
        p = self.position
        if p is None or outcome not in ("TP", "SL"):
            raise ValueError("Expected an open position and a known exit")
        if number(price) != (p.take_profit if outcome == "TP" else p.stop_loss):
            raise ValueError("Exit does not match the recorded plan")
        gross = (price / p.entry - 1) * (100 if p.direction == "LONG" else -100)
        net = net_pnl_pct(gross, SCENARIOS[self.scenario])
        pnl = p.notional * net / 100
        self.balance += pnl
        event = dict(asdict(p), exit_index=index, outcome=outcome, exit=price,
                     gross_pct=gross, net_pct=net, pnl=pnl, balance=self.balance)
        self.ledger.append(event)
        self.position = None
        self.last_index = index
        return event
