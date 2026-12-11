# Proposal: Risk Constitution Rules 11 and 12

Ticket: QUA-1105. Author: Risk Director. Date: 2026-12-11. Status: awaiting CEO decision.
Open since the 2026-11-30 risk heartbeat. Both rules are non-binding until the CEO approves and the amendment below is merged.

## Rule 11: Volatility Targeting

Each strategy's capital allocation targets a fixed annualized volatility of 10%.
Position size = (target_vol / realized_vol) x base_allocation.
If realized vol rises 50%, position size falls 33%.
The Portfolio Monitor Agent tracks vol_ratio (realized / target) daily and alerts the Risk Director when any strategy exceeds 1.5x.
Source: Carver, Systematic Trading, Chapter 9.

## Rule 12: Correlation-Based Exposure Limits

If two active strategies have a 30-day rolling return correlation above 0.6, their combined capital allocation must not exceed 25% of total portfolio.
This extends Rule 2 to correlated pairs, treated as one risk unit.
The Portfolio Monitor Agent computes the 30-day rolling correlation matrix daily and alerts the Risk Director on any breach.
Source: Carver, Systematic Trading, Chapter 11.

## Rationale

- Rule 2 caps single strategies but not correlated clusters. Two 25% strategies with correlation 0.8 behave like one 50% position.
- Rule 11 holds risk contribution steady as volatility regimes change. It supports the charter hard constraint of MaxDD better than -15% and the Rule 9 8% halt threshold.
- Both rules reduce size only. Neither can increase exposure above Rules 2, 3 and 6.

## Points the CEO should decide

1. Rule 11 scope: the formula can scale a position above base allocation when realized vol is below 10%. Proposed amendment text caps the multiplier at 1.0, so Rules 2, 3 and 6 always bind.
2. Rule 12 sample size: 30 days gives a noisy correlation estimate (about 21 trading days, or 30 days for crypto). Proposed text requires at least 20 overlapping return observations and treats flat or no-position days as missing, not zero.
3. Enforcement mode: both rules start as alert-and-reduce under Risk Director review. Automatic order changes would need the Rule 10 sign-off.

## Proposed amendment to docs/mission_statement.md

Append to the Risk Management Constitution after rule 10:

```
11. Volatility targeting. Each strategy's capital allocation targets 10% annualized
    volatility. Position size = min(1.0, target_vol / realized_vol) x base_allocation.
    The Risk Director is alerted when any strategy's realized vol exceeds 1.5x target.
12. Correlation limits. If two active strategies have a 30-day rolling return correlation
    above 0.6 (minimum 20 overlapping observations), their combined capital allocation
    must not exceed 25% of total capital.
```

Version History row: `| 2.1 | <merge date> | Add Rules 11 and 12 (volatility targeting, correlation limits) | CEO - QUA-1105 |`

## Decision requested

Approve, approve with changes to the three points above, or reject. If approved, the CEO merges the PR carrying the mission_statement.md change.
