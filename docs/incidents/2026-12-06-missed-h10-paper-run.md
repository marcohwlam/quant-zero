# Missed H10 paper run, 2026-12-06 (QUA-1064, QUA-1072)

## What happened
The 21:00 UTC routine fired for 2026-12-06 and created QUA-1064. The ACP agent reported a terminal service failure three times (21:03, 21:07, 21:11 UTC). The bounded retry budget was spent and the issue moved to `blocked`. No runner code executed, so no paper-run commit exists for that day.

## Backfill decision
The gap is documented and not backfilled. `h10_paper_runner.py` evaluates signals with `date.today()` and has no date argument. A run on 2026-12-07 would write a 2026-12-07 row and cannot produce an honest 2026-12-06 row. H10 was flat on 2026-12-05 and the account is unlevered, so no position was open and no exit was missed during the gap. `equity.csv` has no 2026-12-06 row; the value is unchanged at 5000.0.

## State integrity (checked 2026-12-07)
- `paper_trading/h10_crypto_eql_reversal_v2/equity.csv`: last row 2026-12-05, 5000.0.
- `paper_trading/h10_crypto_eql_reversal_v2/meta.json`, `broker/paper_trading/h10_trade_log.json`, `testmomentum_trade_log.json`, `testmomentum_is_log.json`: parse as valid JSON.
- TestMomentum last log entry is 2026-12-04 (XLV hold). Equity markets were closed on 2026-12-05 and 2026-12-06, so no entry is missing.

## Scheduling change
A second schedule trigger `backup-2230-utc` (`30 22 * * *`) was added to the "H10 Paper Runner" routine. If the 21:00 UTC run fails and exhausts retries, the 22:30 UTC run executes the same day. Re-running on the same day is safe for state: `equity.csv` dedups on date, and Alpaca order IDs use `client_order_id=h10_<symbol>_<YYYYMMDD>`. The trade log may receive a second set of rows for that day.
