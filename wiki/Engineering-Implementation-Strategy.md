# Engineering Implementation Strategy
## EUR/USD Edge Engine

**Status:** Implementation blueprint; numerical thresholds and provider entitlements must be verified empirically.  
**Purpose:** Translate the research architecture into an operational, testable and commercially responsible system.  
**Design principle:** Separate research, opportunity evaluation, risk approval and execution. A model output is never, by itself, permission to trade.

---

## 1. System architecture and operating environment

### 1.1 Architecture decision

Begin with a modular monolith built around the existing FastAPI application. Do not introduce microservices until independent scaling, reliability or security requirements justify them. Each module must have a clear interface and automated tests.

Target logical components:

1. API and application layer: request validation, authentication, response schemas and orchestration.
2. Data engine: provider adapters, collection scheduling, normalisation, synchronisation and quality controls.
3. Research engines: synthetic value, price discovery, liquidity, volatility, macro and market-state estimation.
4. Opportunity engine: combines validated research outputs into candidate trade scenarios.
5. Risk engine: independently approves, rejects or reduces proposed exposure.
6. Execution gateway: communicates with Headway MT5, verifies orders and reconciles positions.
7. Storage and experiment registry: persists observations, derived features, model versions, decisions and outcomes.

### 1.2 Proposed code organisation

```text
app/
  api/routes/             # HTTP endpoints
  api/schemas/            # Pydantic contracts
  core/                   # settings, logging, errors
  data_engine/            # providers, scheduler, quality, sync
  research/
    synthetic_value/
    price_discovery/
    liquidity/
    volatility/
    macro/
    market_state/
  opportunity/            # candidate generation and evaluation
  risk/                   # limits, sizing, approval
  execution/              # MT5 gateway and reconciliation
  storage/                # repositories and migrations
tests/
migrations/
scripts/
wiki/
main.py                   # compatibility entry point during migration
```

This is a target structure, not an instruction to create empty files. Migrate existing `main.py`, `data.py` and `model.py` incrementally. Preserve old endpoints until replacements pass regression tests.

### 1.3 Environment separation

- **Development:** local PC, synthetic fixtures and controlled provider tests.
- **Staging:** real data collection, shadow decisions and paper execution.
- **Production:** approved services, authenticated access and separately managed secrets.

Use separate credentials and databases where practical. Store configuration in environment variables and document required variables in `.env.example`. Never commit secrets.

### 1.4 Acceptance criteria

- A clean environment can be installed using documented steps.
- Existing API behaviour is covered by regression tests.
- A failure in one research module does not crash unrelated modules.
- Restarting the service does not erase observations or experiment history.
- Every model output records its model, feature, configuration and data-snapshot versions.

---

## 2. Data collection, storage and reliability

### 2.1 Storage layers

Maintain four logically distinct layers:

1. **Raw:** original provider payload or minimally transformed observation, immutable and traceable.
2. **Normalised:** consistent instrument identifiers, units, UTC timestamps and numeric formats.
3. **Validated:** observations that pass freshness, completeness, quote sanity and synchronisation checks.
4. **Derived:** synthetic prices, dislocations, volatility estimates, liquidity measures and model features.

Never overwrite raw observations with cleaned data. Derived datasets must be reproducible from raw data and versioned transformation code.

### 2.2 Initial storage approach

Use managed PostgreSQL (Supabase is a possible starting option) for structured observations, metadata, experiments, decisions and execution records. Partition high-volume observation tables by time and instrument. Store bulk historical tick archives in compressed Parquet files where appropriate, with metadata and checksums in the database. Do not put every tick into an unbounded, unpartitioned table.

Suggested tables:

| Table | Responsibility |
|---|---|
| `instruments` | Canonical instrument registry |
| `providers` | Provider configuration and entitlement status |
| `provider_symbols` | Provider-specific symbol mapping |
| `market_observations` | Raw/normalised market observations |
| `data_quality_events` | Gaps, stale quotes, duplicates and anomalies |
| `macro_observations` | Point-in-time economic and rate data |
| `collection_runs` | Collector checkpoints, status and errors |
| `derived_features` | Versioned research features |
| `experiments` | Hypotheses, configurations and results |
| `opportunities` | Candidate decisions and outcomes |
| `orders` / `fills` | Broker order and execution lifecycle |

### 2.3 Collection policy

Use provider-specific schedules rather than assuming every API can support continuous tick polling. Use MT5 collection for broker-specific quotes where supported, historical downloads for backfills, and scheduled REST requests within documented quotas. Record observed quotas and endpoint behaviour; do not infer access from marketing pages or evade provider limits.

For each instrument/provider pair, persist: exact symbol, endpoint tested, access status, quote type, historical depth, sampling resolution, market timestamp, receive timestamp, observed gaps, error rate and applicable data rights.

### 2.4 Synchronisation

Synthetic cross-rate research requires strict temporal alignment.

- Preserve the source market timestamp and local receive timestamp.
- Define maximum quote-age and cross-leg timestamp differences as configurable experiment parameters.
- Reject stale legs rather than silently reusing old quotes.
- Record each leg's age and synchronisation error.
- Calculate midpoint estimates separately from executable bid/ask bounds.
- Test sensitivity to multiple synchronisation tolerances using training data only.
- Do not forward-fill gaps for microstructure analysis.

For example, the executable synthetic bid for EURJPY/USDJPY uses EURJPY bid divided by USDJPY ask; its synthetic ask uses EURJPY ask divided by USDJPY bid. Apply equivalent correct-side arithmetic to the EURGBP×GBPUSD and EURCHF/USDCHF routes.

### 2.5 Provider health state machine

Track each feed/instrument as `UNVERIFIED`, `HEALTHY`, `DELAYED`, `PARTIAL`, `STALE`, `UNAVAILABLE` or `RECOVERING`. An unavailable leg removes the affected route. It must not be replaced silently with a fabricated or stale value.

### 2.6 Recovery and acceptance criteria

Collectors must be restartable and idempotent, using durable checkpoints and uniqueness constraints. Use bounded retries, exponential backoff and provider-specific rate limiting. Record missing intervals and recovery events. Acceptance requires traceable source provenance, resumable ingestion, explicit data gaps and reproducible historical snapshots.

---

## 3. API contracts and module interfaces

### 3.1 Common observation contract

All market observations should carry canonical instrument, provider, provider symbol, quote type, bid, ask, midpoint, market timestamp, receive timestamp, quote age, spread, executable/delayed flags, quality status, quality flags and raw-record identifier. Use UTC internally; convert to Kampala time only for display.

### 3.2 Common research result contract

Every research result should include:

- Engine and engine version.
- Instrument and observation timestamp.
- Data snapshot and feature version.
- Result fields and units.
- Input coverage and rejected-input counts.
- Quality status and explanatory flags.
- Uncertainty fields only where a validated estimator exists.

Do not invent a confidence score. If no validated confidence estimator exists, return null or omit the field.

### 3.3 Module responsibilities

| Module | Output |
|---|---|
| Synthetic value | Route prices, consensus, dislocation, dispersion, freshness |
| Liquidity | Spread, quote age, update activity and liquidity state |
| Volatility | Forecast volatility, expected range and uncertainty |
| Price discovery | Lead/lag estimates and statistical uncertainty |
| Macro | Release, actual, consensus, vintage and publication time |
| Opportunity | Direction, entry, stop, target, expiry, net expectancy |
| Risk | Approval, permitted size and rejection reason |
| Execution | Order ID, state, fill, slippage and broker response |

### 3.4 Endpoint plan

- `GET /data/status`: provider and instrument health.
- `GET /data/coverage`: historical depth and missing intervals.
- `GET /research/synthetic-value`: direct/synthetic comparison.
- `GET /research/liquidity`: current and historical liquidity state.
- `GET /research/volatility`: volatility estimates by horizon.
- `GET /research/price-discovery`: tested lead/lag results.
- `GET /opportunities`: approved candidate records and WAIT decisions.
- `POST /risk/evaluate`: independent risk assessment.
- `GET /execution/status`: order and position reconciliation.
- `GET /experiments`: experiment registry and results.

Keep the existing `/short_term_forecast` endpoint operational during migration. Document request/response schemas, units, timestamps, error codes, authentication and versioning. Add contract tests for each endpoint.

---

## 4. Experiment design and model validation

### 4.1 Research lifecycle

Every hypothesis follows a registered lifecycle:

1. State the mechanism and falsifiable hypothesis.
2. Define instruments, data sources, sampling and forecast horizon.
3. Audit data coverage, timestamp integrity and point-in-time availability.
4. Define baselines, features, cost assumptions and rejection criteria before testing.
5. Explore on training data only.
6. Evaluate using chronological validation and walk-forward testing.
7. Preserve a final untouched holdout.
8. Simulate executable costs and realistic fills.
9. Run live paper/shadow evaluation.
10. Approve, revise, monitor or reject, with a recorded decision.

### 4.2 Leakage and validation controls

Never randomly shuffle time-series observations. Use chronological splits. When labels overlap forward horizons, purge overlapping samples and apply an embargo where appropriate. Fit scalers, feature selection and parameter tuning only on the training window. Preserve point-in-time macro vintages and avoid using revised values before their publication.

Record every experiment, including failed hypotheses, parameter searches and feature combinations. This is necessary to understand multiple testing and selection bias.

### 4.3 Baselines and metrics

Compare each added component with simple, relevant baselines. For direction use Brier score, log loss and calibration; for returns use MAE, RMSE and out-of-sample R-squared; for volatility use QLIKE and suitable forecast errors; for strategies use net expectancy, drawdown, profit factor, turnover and tail loss. Also measure MAE/MFE, stop-before-target probability, time-to-target and execution shortfall.

Use block bootstrap or other dependence-aware inference for serially correlated returns. Apply suitable multiple-testing controls. A lower Brier score or statistically significant relationship does not alone establish a tradable edge.

### 4.4 Model lifecycle

Use explicit states:

- `RESEARCH`: hypothesis under investigation.
- `CANDIDATE`: preliminary out-of-sample evidence.
- `PAPER_APPROVED`: cost-aware tests passed; forward paper evaluation authorised.
- `PRODUCTION_APPROVED`: predefined evidence, risk and operational criteria passed.
- `SUSPENDED` / `RETIRED`: evidence or operational quality deteriorated.

Set numerical thresholds in each experiment registration. Do not use one universal threshold for every model. Promotion requires reproducibility, robust cost assumptions, stability checks and documented uncertainty.

---

## 5. Risk management and execution

### 5.1 Independent authority

The opportunity engine proposes a trade; it cannot authorise it. The risk engine independently evaluates the proposal. The execution gateway accepts only a valid approval token or equivalent recorded approval from the risk layer.

### 5.2 Initial paper-mode risk policy

The following are conservative starting controls for simulation and policy testing, not optimised trading parameters or permission to trade live:

| Control | Initial test policy |
|---|---:|
| Risk budget per trade | 0.25% of equity |
| Daily loss stop | 1.0% |
| Weekly loss stop | 2.5% |
| Concurrent positions | 1 |
| Unprotected positions | Prohibited |
| Entries with unreliable required data | Prohibited |
| Live execution | Disabled by default |

Test these limits against realistic account conditions before considering any live use. Correlated positions must be aggregated by underlying currency exposure.

### 5.3 Position sizing

A basic sizing relation is:

`Lots = (Equity × RiskFraction) / (StopDistance × PipValuePerLot)`

The production calculation must use verified broker contract specifications, tick size, tick value, account currency, volume step and minimum volume. Round down to the permitted volume and include a slippage allowance. Reject the trade if minimum permitted volume would exceed the risk budget.

### 5.4 Trade specification

Every candidate must define direction, entry or entry zone, stop/invalidation, target or exit rule, expiry, maximum holding time, maximum spread, slippage allowance and rationale. If a defensible invalidation level cannot be produced, return WAIT.

### 5.5 Order lifecycle safeguards

Implement unique client order IDs, duplicate-submission prevention, broker response verification, partial-fill handling, rejection handling, actual fill capture, protective-stop verification, position reconciliation, emergency cancellation and close procedures, and safe reconnect recovery.

If an order submission times out, query broker state before retrying. Never assume the order failed merely because the client did not receive a response.

### 5.6 Execution modes

- `RESEARCH`: hypothetical results only.
- `PAPER`: no live orders; record intended decisions and simulated/observed fills.
- `LIVE`: disabled by default and requires explicit configuration and approval.

A restart must never silently enable live execution. A mismatch between internal and broker positions must halt new orders until reconciled.

---

## 6. Deployment, security and monitoring

### 6.1 Suggested deployment boundaries

- FastAPI service: Render or another supported Python host.
- Structured storage: managed PostgreSQL.
- Research development: local PC.
- MT5 collector/execution agent: dedicated Windows machine or VPS running the terminal.
- Frontend: FlutterFlow or a separately hosted client.
- Monitoring: structured logs, metrics and alert delivery.

The MT5 agent can be isolated from the central API and communicate over an authenticated, restricted interface. Do not expose unrestricted desktop or broker access to the research service.

### 6.2 Security controls

Keep API keys, database passwords, Supabase service-role keys, Telegram tokens and MT5 credentials out of source control. Use environment-specific secrets, least-privilege database roles, authenticated API access, TLS, input validation and secret rotation. A customer-facing service must not ask users for broker passwords.

### 6.3 Observability

Monitor:
- Data: provider health, quote age, gaps, duplicates and source disagreement.
- Processing: job failures, queue delay and processing time.
- Models: errors, calibration and feature drift.
- Opportunities: candidate count, WAIT frequency and rejection reasons.
- Execution: order states, fills, slippage and rejects.
- Risk: exposure, daily loss and limit utilisation.
- Infrastructure: uptime, latency, memory, CPU and database health.

Alerts should distinguish informational events from conditions that require trading to stop.

### 6.4 Recovery

Use automated backups, durable collector checkpoints, idempotent ingestion, deployment rollback and documented restoration procedures. Test restoration; an untested backup is not a proven recovery mechanism.

---

## 7. Data licensing and commercial readiness

Maintain a data-rights register for every source. Record permissions separately for internal research, historical retention, model development, derived analytics, customer display, redistribution and paid API/terminal use. Track the relevant provider and exchange terms, review date and evidence.

Use explicit states such as `APPROVED_INTERNAL`, `APPROVED_DERIVED_USE`, `APPROVED_DISPLAY`, `APPROVED_REDISTRIBUTION`, `RESTRICTED` and `UNDER_REVIEW`. Do not assume that permission in one category grants permission in another. Unclear rights block the affected commercial use until resolved.

Prefer to commercialise original analytics, validated models and decision-support workflows rather than resell raw market data without the required rights. Check applicable regulatory requirements in Uganda and every customer jurisdiction before offering paid signals, managed accounts, copy trading or execution services. A disclaimer does not replace required authorisation.

---

## 8. Migration from the existing application

### 8.1 Baseline before change

Record current endpoints, response schemas, model behaviour, features, provider dependencies, environment variables, deployment settings, known defects and response times. Add regression tests before refactoring.

### 8.2 Known defect to correct

The current implementation converts the yield spread to a finite float even though the data/model layer permits it to be unavailable. Do not replace missing yield spread with zero. Preserve `None` and only validate/insert the feature when a real value exists:

```python
yield_spread = fetch_yield_spread()

if yield_spread is not None:
    yield_spread = _finite_float(
        yield_spread,
        "yield_spread",
    )
```

Audit DXY availability, historical data limits, feature timestamps, training path and error handling before adding new models.

### 8.3 Migration sequence

1. Stabilise the existing API and add regression tests.
2. Add instrument registry, provider metadata and feed-health checks.
3. Add persistent collection and validated observation storage.
4. Add synchronisation and synthetic-value research.
5. Add market-state, volatility and liquidity engines.
6. Add opportunity evaluation and cost modelling.
7. Add independent risk and paper execution.
8. Consider live execution only after separate approval.

Do not remove an existing feature until its replacement passes tests and all consumers have migrated.

---

## 9. Opportunity discovery and decision logic

### 9.1 Purpose

The system should answer: given the current market state, is there a sufficiently strong, measurable and executable opportunity, and what is its expected outcome after costs? It should not merely classify the next candle as bullish or bearish.

### 9.2 Candidate record

Every opportunity record should contain:

- Direction: BUY, SELL or WAIT.
- Entry or entry zone.
- Stop/invalidation and target/exit rule.
- Expiry and maximum holding time.
- Precisely defined outcome probability and horizon.
- Expected gross movement and expected costs.
- Net expectancy and uncertainty.
- Expected adverse excursion and stop-before-target probability, where estimated.
- Required data-quality status.
- Contributing engine/model versions.
- Risk approval and rejection reason.
- Final realised outcome when known.

Probability must refer to a defined event. For example, probability of target before stop within four hours is not the same as probability of a positive four-hour close.

### 9.3 Sequential gates

1. **Data gate:** required observations valid and fresh?
2. **Market-state gate:** is the strategy suitable for this regime?
3. **Evidence gate:** has the relationship passed the required validation stage?
4. **Cost gate:** does expected movement exceed spread, commission, slippage and financing?
5. **Construction gate:** are entry, invalidation, exit and expiry defensible?
6. **Risk gate:** is the proposed exposure permitted?
7. **Execution gate:** are spread, quote freshness and broker conditions acceptable?

Failure of an essential gate returns WAIT or REJECT with an explicit reason.

### 9.4 Expected value

For a simple win/loss setup:

`EV = P(win) × average_win − P(loss) × average_loss − total_cost`

For more complex exits, estimate the distribution of net trade returns rather than forcing all outcomes into a binary win/loss model. Include uncertainty and sensitivity to worse-than-expected costs.

Do not count indicators as independent votes. Fair value, momentum, volatility and liquidity measure different phenomena. Test whether their interactions add incremental out-of-sample value.

---

## 10. Post-deployment performance governance

Monitor four forms of deterioration:

- **Data drift:** changes in source quality, coverage and input distributions.
- **Feature drift:** changes in dislocation, spread, volatility and liquidity distributions.
- **Model drift:** changes in predictive error and probability calibration.
- **Strategy drift:** changes in net expectancy, drawdown, turnover and execution quality.

Review feed health continuously, execution and opportunity quality daily, performance summaries weekly and full strategy stability periodically. Retraining must be triggered by evidence and pass the same validation process; it must not happen automatically merely because a calendar interval elapsed.

Define safety actions: remove failed supplementary feeds; suspend research outputs when required data is unreliable; reject entries when spread limits fail; downgrade or suspend deteriorating models; disable strategies at approved loss limits; and halt new orders when broker positions cannot be reconciled.

Journal all candidates, including rejected candidates and WAIT decisions. Evaluating executed trades alone creates selection bias.

---

## 11. Frontend and user experience

Organise the eventual terminal around the decision process:

1. **Market overview:** EUR/USD, session, volatility, liquidity and feed health.
2. **Price discovery:** direct versus synthetic values, individual routes, dislocation and dispersion.
3. **Market intelligence:** volatility, liquidity, futures leadership, rates and macro context.
4. **Opportunities:** BUY/SELL/WAIT, entry, stop, target, expiry, costs and net expectancy.
5. **Risk and execution:** exposure, limits, open trades, order history and execution quality.
6. **Research laboratory:** experiments, validation, model comparisons and feature contributions.

Every view must distinguish live, delayed and historical observations; model estimates; hypothetical candidates; and actual broker executions. Display data-quality status beside the relevant estimate. Never make partial route coverage look like full consensus.

---

## 12. Commercialisation

Use one analytical core with multiple possible distribution channels: trader terminal subscriptions, analytics API, professional/team licences, broker/fintech integration and optional proprietary trading.

Sequence:
1. Validate research and data reliability.
2. Run live shadow/paper evaluation.
3. Test a read-only product with a small user group.
4. Measure retention, usefulness and willingness to pay.
5. Introduce paid access only with clear limitations, stable service and appropriate data rights.
6. Expand to API and enterprise integration when demand supports it.

Measure active and returning users, feature usage, alert usefulness, API uptime/latency, conversion, renewals, support cost and data cost per customer. Do not market unvalidated signals as proven edges or promise returns.

---

## 13. Implementation phases and release gates

### Phase 1 — Foundation
- Audit and stabilise current code.
- Add regression tests and fix known defects.
- Verify provider access and actual data coverage.
- Build instrument registry, collector, storage and quality monitoring.
- Establish secrets, logs, backups and recovery.

**Gate:** reliable collection, traceable observations, reproducible setup and tested recovery.

### Phase 2 — Research infrastructure
- Standardise module/API contracts.
- Build experiment registry and validation harness.
- Implement synthetic fair value and route synchronisation.
- Add liquidity and volatility baselines.

**Gate:** reproducible experiments on validated historical data with leakage controls.

### Phase 3 — Opportunity and paper execution
- Build cost-aware opportunity evaluation.
- Add independent risk approval.
- Implement Headway paper/shadow execution and reconciliation.
- Monitor forward performance and model drift.

**Gate:** positive and robust out-of-sample net expectancy, realistic execution assumptions and sufficient forward evidence. A backtest alone is insufficient.

### Phase 4 — Product
- Build the trader terminal and research interface.
- Add API authentication and customer access.
- Resolve data permissions and regulatory requirements.
- Test commercial demand before scaling.

**Gate:** demonstrable customer value, operational reliability, legal/data permissions and sustainable delivery costs.

### Release principle

Passing one gate does not automatically pass the next. Live execution and commercial release require separate approval. The project should prefer a small number of robust, executable opportunities over a large number of indicators, models or attractive backtests.
