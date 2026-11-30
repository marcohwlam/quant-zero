"""QUA-1035 regression tests: TestMomentum pending-order skip (QUA-1016) and ledger base (QUA-1011)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from broker.paper_trading import testmomentum_paper_runner as r  # noqa: E402


class FakeClient:
    """Minimal AlpacaClient stand-in recording submitted orders and closes."""

    def __init__(self, open_orders=None, positions=None):
        self.open_orders = open_orders or []
        self.positions = positions or []
        self.submitted = []
        self.closed = []

    def get_open_orders(self):
        return self.open_orders

    def get_position(self, ticker):
        for p in self.positions:
            if p.get("symbol") == ticker:
                return p
        return None

    def get_positions(self):
        return self.positions

    def submit_order(self, **kwargs):
        self.submitted.append(kwargs)
        return {"id": f"oid_{kwargs['symbol']}"}

    def wait_for_fill(self, order_id):
        return {"filled_avg_price": "100.0", "filled_qty": "25.0"}

    def close_position(self, ticker):
        self.closed.append(ticker)
        return {"id": f"close_{ticker}"}


def _by_ticker(log):
    return {rec["ticker"]: rec for rec in log}


def test_pending_buy_is_skipped():
    """A pending order on a buy-signal ticker must not produce a second buy."""
    t = r.UNIVERSE[0]
    client = FakeClient(open_orders=[{"symbol": t}])
    log = _by_ticker(r.execute_signals(client, {"buy": [t]}))
    assert log[t]["action"] == "skip_pending_order"
    assert t not in {o["symbol"] for o in client.submitted}


def test_pending_close_is_skipped():
    """A pending order on a held ticker no longer in the buy list must not trigger close."""
    t = r.UNIVERSE[0]
    client = FakeClient(
        open_orders=[{"symbol": t}],
        positions=[{"symbol": t, "qty": "10", "unrealized_pl": "5"}],
    )
    log = _by_ticker(r.execute_signals(client, {"buy": []}))
    assert log[t]["action"] == "skip_pending_order"
    assert client.closed == []


def test_non_pending_tickers_still_trade():
    """Skip applies per ticker: other tickers with buy signals still get orders."""
    if len(r.UNIVERSE) < 2:
        pytest.skip("universe has fewer than 2 tickers")
    pending_t, other_t = r.UNIVERSE[0], r.UNIVERSE[1]
    client = FakeClient(open_orders=[{"symbol": pending_t}])
    log = _by_ticker(r.execute_signals(client, {"buy": [pending_t, other_t]}))
    assert log[pending_t]["action"] == "skip_pending_order"
    assert log[other_t]["action"] == "buy"
    assert [o["symbol"] for o in client.submitted] == [other_t]


def test_dry_run_ignores_open_orders():
    """Dry run never queries open orders, so nothing is marked as skipped."""
    t = r.UNIVERSE[0]

    class Boom(FakeClient):
        def get_open_orders(self):
            raise AssertionError("dry run must not call get_open_orders")

    log = _by_ticker(r.execute_signals(Boom(), {"buy": [t]}, dry_run=True))
    assert log[t]["action"] == "buy"


def test_ledger_base_is_strategy_capital_not_account_equity():
    """With no trades and no positions the value is CAPITAL, never the ~$100k account balance."""
    client = FakeClient()
    assert r.compute_strategy_value(client, []) == r.CAPITAL == 5_000.0


def test_ledger_adds_realized_and_universe_unrealized_only():
    """Realized PnL from the log plus unrealized PnL on universe symbols; other symbols ignored."""
    t = r.UNIVERSE[0]
    client = FakeClient(positions=[
        {"symbol": t, "qty": "10", "unrealized_pl": "40.5"},
        {"symbol": "NOT_IN_UNIVERSE", "qty": "1", "unrealized_pl": "9999"},
    ])
    log = [{"realized_pnl": 100.0}, {"realized_pnl": -30.0}, {"realized_pnl": None}, {}]
    assert r.compute_strategy_value(client, log) == pytest.approx(5_000.0 + 70.0 + 40.5)


def test_ledger_value_below_ceiling_guard():
    """Computed ledger value stays under the guard that rejects raw Alpaca equity."""
    client = FakeClient(positions=[{"symbol": r.UNIVERSE[0], "qty": "1", "unrealized_pl": "100"}])
    assert 0 < r.compute_strategy_value(client, []) < r._STRAT_VALUE_CEILING
