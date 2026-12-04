# EUR/USD Edge Engine — Research Wiki

This directory is the repository's modelling and research reference. It records the intended market mechanisms, mathematical foundations, data requirements, validation standards and implementation direction.

## Core reference
- [State-Contingent Price Discovery Engine — Modeling & Research Reference](Modeling-Research-Reference.md)

## Engineering implementation strategy
- [Engineering Implementation Strategy](Engineering-Implementation-Strategy.md) — detailed implementation approach for architecture, data operations, API contracts, validation, risk, execution, deployment, security, monitoring, opportunity evaluation and commercial readiness.

## Project objective
Build an adaptive EUR/USD opportunity-discovery and execution system. It should identify measurable market conditions, estimate whether they create an executable opportunity after costs, validate results on unseen data, and only then make them available for manual or automated execution.

This is not intended to be another indicator dashboard or generic BUY/SELL predictor.

## Current research priority
**Experiment 001: Synthetic EUR/USD versus direct EUR/USD.**

Test whether synchronised cross-rate estimates contain information about subsequent direct EUR/USD returns after bid/ask spreads, latency, slippage and broker-specific execution costs.

## Status
- This wiki describes research hypotheses and a target architecture, not proven profitable strategies.
- Statistical predictability is not evidence of net tradability.
- No live trading should be enabled solely because a backtest is positive.
- Research components should be developed independently and integrated only after validation.
