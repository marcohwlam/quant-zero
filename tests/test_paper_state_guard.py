"""QUA-1034: refuse state save when the loaded base is older than the committed state."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from broker.paper_trading import state_guard as g

COMMITTED_EQ = "date,portfolio_value\n2026-11-28,5000\n2026-11-29,5010\n"
COMMITTED_META = '{"last_update": "2026-11-29T21:01:15Z"}'


def _patch_committed(monkeypatch, text):
    monkeypatch.setattr(g, "_committed_text", lambda path: text)
    monkeypatch.delenv(g.OVERRIDE_ENV, raising=False)


def test_equity_stale_base_refused(monkeypatch):
    _patch_committed(monkeypatch, COMMITTED_EQ)
    with pytest.raises(g.StaleStateError):
        g.check_equity_base("equity.csv", [{"date": "2026-11-28"}])


def test_equity_same_day_rerun_allowed(monkeypatch):
    _patch_committed(monkeypatch, COMMITTED_EQ)
    g.check_equity_base("equity.csv", [{"date": "2026-11-28"}, {"date": "2026-11-29"}])


def test_equity_ahead_of_commit_allowed(monkeypatch):
    _patch_committed(monkeypatch, COMMITTED_EQ)
    g.check_equity_base("equity.csv", [{"date": d} for d in ("2026-11-28", "2026-11-29", "2026-11-30")])


def test_equity_wiped_base_refused(monkeypatch):
    _patch_committed(monkeypatch, COMMITTED_EQ)
    with pytest.raises(g.StaleStateError):
        g.check_equity_base("equity.csv", [])


def test_no_committed_version_skips(monkeypatch):
    _patch_committed(monkeypatch, None)
    g.check_equity_base("equity.csv", [])
    g.check_meta_base("meta.json", {})


def test_override_env(monkeypatch):
    _patch_committed(monkeypatch, COMMITTED_EQ)
    monkeypatch.setenv(g.OVERRIDE_ENV, "1")
    g.check_equity_base("equity.csv", [])


def test_meta_stale_refused_and_fresh_allowed(monkeypatch):
    _patch_committed(monkeypatch, COMMITTED_META)
    with pytest.raises(g.StaleStateError):
        g.check_meta_base("meta.json", {"last_update": "2026-11-27T21:00:00Z"})
    with pytest.raises(g.StaleStateError):
        g.check_meta_base("meta.json", {})
    g.check_meta_base("meta.json", {"last_update": "2026-11-29T21:01:15Z"})


def test_real_git_roundtrip_on_committed_file():
    """Live repo file: loaded rows equal to HEAD pass; empty base is refused."""
    path = os.path.join(g.REPO_ROOT, "paper_trading", "h10_crypto_eql_reversal_v2", "equity.csv")
    text = g._committed_text(path)
    if text is None:
        pytest.skip("equity.csv not committed")
    import csv
    import io
    rows = list(csv.DictReader(io.StringIO(text)))
    g.check_equity_base(path, rows)
    with pytest.raises(g.StaleStateError):
        g.check_equity_base(path, [])
