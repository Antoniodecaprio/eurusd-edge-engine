# EUR/USD Edge Engine

Research-driven EUR/USD opportunity discovery and execution engine.

## Project references
- [Research Wiki Home](wiki/Home.md)
- [Modeling & Research Reference](wiki/Modeling-Research-Reference.md)
- [Engineering Implementation Strategy](wiki/Engineering-Implementation-Strategy.md)

The modeling reference defines the market mechanisms, mathematical methods, data sources, validation standards, proposed architecture and first research experiment. It is a research specification, not evidence of profitability.

## Current implementation
The current root modules are the existing implementation baseline:
- data.py — market data acquisition and preparation.
- model.py — current forecasting/model logic.
- main.py — FastAPI application.
- requirements.txt — Python dependencies.
- runtime.txt — runtime version.

The research architecture is a target design. Existing modules should be preserved and migrated only through tested changes.
