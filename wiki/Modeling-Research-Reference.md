# State-Contingent Price Discovery Engine
## Modeling & Research Reference

**Repository:** Antoniodecaprio/eurusd-edge-engine  
**Document role:** Primary research and modelling specification  
**Status:** Research design; hypotheses require empirical testing  
**Initial execution venue:** Headway MT5, with manual approval and an eventual automated mode  
**Initial data budget:** Free-first; paid data only when a demonstrated research need justifies it

---

## 1. Purpose and research question

The objective is to discover market conditions in which cross-market information, relative-value dislocations and liquidity dynamics combine to produce a measurable, repeatable and executable EUR/USD opportunity.

The system should answer four questions for every candidate opportunity:

1. **Mechanism:** Why might the opportunity exist?
2. **Measurement:** What observable data would reveal it?
3. **Inference:** What mathematical model estimates direction, magnitude, duration and uncertainty?
4. **Execution:** Does it remain profitable after spread, commission, slippage, financing, latency and broker constraints?

A statistical relationship is not automatically a trading edge. A directional forecast can be correct while the trade loses money after costs. Every research result must therefore be evaluated at the level of executable net returns.

### Central hypothesis

Temporary disagreement between related markets may contain predictive information, but its meaning depends on market state. A cross-rate dislocation may predict convergence under normal liquidity and instead signal stress, stale data or further repricing during a dislocated market.

The engine should estimate these conditional relationships rather than apply one fixed rule to every market condition.

### Scope boundary

This project is distinct from a long-horizon macroeconomic forecasting application. Macro data is included as one information layer, but the core purpose is to discover and evaluate executable trading opportunities.

---

## 2. Market structure: FX is fragmented

Spot foreign exchange is an over-the-counter market rather than one centralised exchange with a consolidated order book. Dealers and venues may show different quotes, internalise client flow and manage inventory privately. A retail broker's quote is therefore not a universal representation of the entire market.

Implications:
- Do not assume one feed is the true global EUR/USD price.
- Do not treat broker tick volume as consolidated traded volume.
- Do not interpret price differences between providers as arbitrage until timestamps, quote conventions, spreads and execution venues are reconciled.
- Treat the broker's own bid/ask and actual fills as the final execution reference.
- Use independent sources for research comparison, not as substitutes for broker execution data.

Background: BIS analysis of the FX trade-execution landscape through the 2025 Triennial Survey:
https://www.bis.org/publications/qr-202512/fx-trade-execution-landscape-through-prism-2025-bis-triennial-survey

---

## 3. Research domains

| Domain | Main question | Potential contribution |
|---|---|---|
| FX microstructure | How do orders, liquidity and dealer behaviour affect prices? | Short-horizon market information |
| Price discovery | Which related market incorporates information first? | Lead-lag hypotheses |
| Relative value | Are related currency prices temporarily inconsistent? | Synthetic EUR/USD valuation |
| Liquidity and market impact | What is the cost of trading now? | Trade filtering and execution risk |
| Volatility | How much movement and uncertainty should be expected? | Timing, stops and sizing |
| Macro-finance | How do relative economic and policy expectations change currency value? | Fundamental state variables |
| Currency factors | Do carry, momentum, value and economic momentum explain returns? | Medium-horizon context |
| Options | What future risks are being priced, and how asymmetric are they? | Implied volatility and skew |
| Funding markets | Are dollar funding and FX swap conditions stressed? | Stress and liquidity context |
| Statistical learning | Which conditional relationships survive out of sample? | Opportunity selection |

These domains operate on different timescales. Do not force one model to explain tick-level repricing and multi-year macro trends.

---

## 4. Price discovery and order flow

### 4.1 Order flow is not price movement

A price rise does not reveal why it occurred. Possible causes include aggressive buying, withdrawal of offers, hedging, futures-led repricing, news or thin liquidity.

Where genuine buyer- and seller-initiated trade volume is available:

~~~text
OF_t = V_buy,t - V_sell,t
OFI_t = (V_buy,t - V_sell,t) / (V_buy,t + V_sell,t + epsilon)
~~~

A candidate predictive model is:

~~~text
r_(t,t+h) = alpha + beta * OFI_t + gamma' X_t + error_t
~~~

Controls in X should include recent returns, volatility, spread, session, event proximity and data-quality measures.

**Data caveat:** retail MT5 tick volume is generally a count or proxy for quote activity on that feed. It is not consolidated institutional traded volume and should never be labelled as such. If genuine signed trade volume is unavailable, use a clearly named quote-activity or tick-imbalance proxy.

Foundational reading:
- Evans & Lyons, *Order Flow and Exchange Rate Dynamics*: https://www.journals.uchicago.edu/doi/full/10.1086/324391
- Evans & Lyons, *Understanding Order Flow*: https://faculty.georgetown.edu/evansm1/wpapers_files/understandingv3.pdf

### 4.2 Futures-to-spot lead-lag

Euro FX futures traded on CME provide an exchange-traded comparison market. Test whether futures returns contain information about subsequent broker spot returns, and whether the relationship changes by session and regime.

Baseline regression:

~~~text
r_spot,t = alpha
         + sum(k=1..K) beta_k * r_futures,t-k
         + sum(j=1..J) gamma_j * r_spot,t-j
         + error_t
~~~

Reverse the dependent and explanatory markets to test the opposite direction. Use strictly synchronised timestamps and account for different trading hours, quote conventions and contract rolls.

If spot and futures are cointegrated, estimate a vector error-correction model:

~~~text
Delta P_t = alpha * beta' * P_(t-1)
          + sum Gamma_i * Delta P_(t-i)
          + error_t
~~~

Potential diagnostics:
- Hasbrouck information share.
- Gonzalo-Granger component share.
- Information leadership measures.
- Rolling lead-lag coefficients by session and volatility state.

Do not hard-code the claim that futures always lead. Price-discovery leadership can vary by sample, instrument and market conditions.

---

## 5. Synthetic EUR/USD fair value

This is the first recommended implementation experiment.

### 5.1 Cross-rate identities

The following identities reconstruct implied EUR/USD values:

~~~text
EURUSD_1 = EURJPY / USDJPY
EURUSD_2 = EURGBP * GBPUSD
EURUSD_3 = EURCHF / USDCHF
~~~

In log-price form:

~~~text
p1 = log(EURJPY) - log(USDJPY)
p2 = log(EURGBP) + log(GBPUSD)
p3 = log(EURCHF) - log(USDCHF)
~~~

Convert each implied log price back using S_i = exp(p_i).

A robust consensus estimate can use a weighted median of the log prices. Weights should reflect quote freshness, spread, source quality and empirical reliability. A Huber estimator is another candidate. Do not blindly average stale or wide quotes.

### 5.2 Direct-versus-synthetic dislocation

~~~text
D_t = log(S_direct,t) - log(S_synthetic,t)
~~~

Standardise using a robust rolling scale:

~~~text
Z_t = (D_t - rolling_median(D))
      / (1.4826 * rolling_MAD(D))
~~~

The robust scale reduces sensitivity to extreme observations. Window lengths and thresholds must be selected only within training data and tested out of sample.

### 5.3 Executable bid/ask bounds

Mid-price parity is insufficient. For EURJPY divided by USDJPY:

~~~text
SyntheticBid = EURJPY_bid / USDJPY_ask
SyntheticAsk = EURJPY_ask / USDJPY_bid
~~~

For EURGBP multiplied by GBPUSD:

~~~text
SyntheticBid = EURGBP_bid * GBPUSD_bid
SyntheticAsk = EURGBP_ask * GBPUSD_ask
~~~

For EURCHF divided by USDCHF:

~~~text
SyntheticBid = EURCHF_bid / USDCHF_ask
SyntheticAsk = EURCHF_ask / USDCHF_bid
~~~

These formulas use the executable side of each quote. A theoretical multi-leg arbitrage exists only if the direct executable quote crosses the synthetic executable band by enough to cover all leg costs, latency and execution risk.

### 5.4 Cross-rate disagreement

Let p_i be the implied log prices and p_bar their mean:

~~~text
Dispersion_t = sqrt(mean((p_i - p_bar)^2))
~~~

Test whether high dispersion is associated with:
- Higher subsequent realised volatility.
- Wider spreads or poorer liquidity.
- Higher probability of feed-quality problems.
- Greater chance of repricing.
- Lower reliability of the synthetic consensus.

High dispersion may be a reason to avoid trading, not an invitation to trade.

### 5.5 Two separate hypotheses

**A. Executable multi-leg dislocation:** Can all legs be executed at prices that leave positive net proceeds?

**B. Single-instrument convergence:** Does direct EUR/USD tend to converge toward synthetic consensus, and can the effect be traded using only the broker's EUR/USD instrument?

The second is more practical for a retail execution setup, but it still requires proof. It is not risk-free arbitrage.

References:
- Ito et al., research on execution risk and FX arbitrage opportunities: https://www.nber.org/papers/w26706
- Ranaldo & Santucci de Magistris, *Liquidity in the Global Currency Market*: https://doi.org/10.1016/j.jfineco.2022.09.004

---

## 6. Liquidity and market impact

### 6.1 Spread

~~~text
mid_t = (ask_t + bid_t) / 2
relative_spread_t = (ask_t - bid_t) / mid_t
cost_ratio_t = spread_t / expected_price_range_t
~~~

Track current spread, rolling median and percentile, spread expansion rate, spread relative to realised volatility, and spread by session and event proximity.

### 6.2 Illiquidity proxy

A simplified Amihud-style proxy is:

~~~text
illiquidity_proxy = realised_abs_return / (volume_proxy + epsilon)
~~~

For retail feeds, volume must be explicitly labelled as a proxy. Do not present this as the institutional Amihud measure unless suitable transaction volume is available.

### 6.3 Price impact

Where signed flow is measurable:

~~~text
DeltaPrice_t = lambda * OrderFlow_t + error_t
~~~

A larger lambda indicates greater price sensitivity to flow. Estimate it on rolling windows and test whether it changes across liquidity regimes.

### 6.4 Liquidity-state output

The liquidity model should classify conditions such as:
- Normal.
- Thin.
- Deteriorating.
- Dislocated.
- Unreliable data.

Inputs may include spread percentile, quote age, update frequency, realised volatility, price-impact proxy and cross-rate dispersion.

---

## 7. Volatility modelling

Volatility forecasts support opportunity timing, stop placement, risk sizing and trade rejection. They are not directional forecasts by themselves.

### 7.1 Range-based estimators

Parkinson:

~~~text
sigma2_P = (1 / (4*n*log(2))) * sum(log(H_i/L_i)^2)
~~~

Garman-Klass:

~~~text
sigma2_GK = mean[
  0.5*log(H/L)^2 - (2*log(2)-1)*log(C/O)^2
]
~~~

Yang-Zhang combines overnight, open-to-close and Rogers-Satchell components and is useful when opening gaps matter.

### 7.2 Realised volatility and jumps

~~~text
RV_t = sum(i=1..M) r_(t,i)^2
BV_t = (pi/2) * sum(i=2..M) abs(r_i)*abs(r_(i-1))
JV_t = max(RV_t - BV_t, 0)
~~~

Realised variance measures total variation; bipower variation estimates the continuous component under suitable assumptions; their difference is a jump-variation proxy.

### 7.3 HAR-RV

~~~text
RV_(t+1) = beta0
         + beta1 * RV_daily
         + beta2 * RV_weekly
         + beta3 * RV_monthly
         + error
~~~

Compare HAR-RV with GARCH, EGARCH, GJR-GARCH, EWMA, historical volatility and HAR-RV with jump terms. Use consistent forecast horizons and strictly out-of-sample evaluation.

### 7.4 Regime switching and stochastic volatility

A hidden-state model can estimate probabilities of latent states such as:
1. Low-volatility consolidation.
2. Normal directional activity.
3. Volatility expansion.
4. Stress or dislocation.

The model should output state probabilities, not pretend that the latent state is observed with certainty:

~~~text
P(state_t = j | observations_1:t)
~~~

A strategy's expected performance should be measured separately in each state.

---

## 8. Event clustering and Hawkes processes

Hawkes processes model self-exciting event intensity. A simple univariate form is:

~~~text
lambda(t) = mu + sum(t_i < t) alpha * exp(-beta*(t-t_i))
~~~

A multivariate model can test whether activity in one instrument, such as EUR futures, excites subsequent event intensity in another, such as spot EUR/USD.

This is a later-stage research direction requiring high-quality event timestamps. It should not be implemented on coarse hourly candles and described as microstructure analysis.

---

## 9. Options-implied information

FX options prices contain forward-looking, risk-adjusted information about uncertainty and asymmetry.

Candidate features:
- 1-week, 1-month, 3-month, 6-month and 1-year ATM implied volatility.
- Volatility term structure.
- 25-delta risk reversal.
- 25-delta butterfly.
- Volatility smile and surface.
- Risk-neutral density, where a sufficiently complete and arbitrage-consistent surface exists.

Common convention:

~~~text
RR_25 = IV_25delta_call - IV_25delta_put
BF_25 = (IV_call + IV_put)/2 - IV_ATM
~~~

Conventions must be checked against the provider's currency and option orientation.

A risk-neutral density can theoretically be obtained from option prices:

~~~text
f_Q(K,T) = exp(r*T) * second_derivative(C(K,T), K)
~~~

This is a risk-neutral, not real-world, probability distribution. Risk premia are embedded in option prices.

Potential source: CME CVOL methodology:
https://www.cmegroup.com/market-data/cme-group-benchmark-administration/cme-group-volatility-indexes-faq.html

Options data is a later addition; do not buy a subscription before demonstrating how it would improve a specific test.

---

## 10. Macro fundamentals and monetary expectations

The relevant macro question is not whether the US economy is good or the euro area is bad in isolation. It is how relative expectations change.

### 10.1 Yield differentials

~~~text
yield_diff_t(maturity) = US_yield_t(maturity) - EZ_yield_t(maturity)
~~~

Track several maturities, especially short and intermediate maturities relevant to monetary-policy expectations. The 2-year differential is a useful candidate, but no maturity should be treated as universally sufficient.

For the euro area, ECB estimated yield curves provide spot and forward curves. For US data, FRED and ALFRED provide economic and rate series, including historical vintages.

Sources:
- ECB Data Portal: https://data.ecb.europa.eu/
- FRED API: https://fred.stlouisfed.org/docs/api/fred/
- ALFRED: https://alfred.stlouisfed.org/

### 10.2 Economic surprises

For each release:

~~~text
surprise_i = actual_i - consensus_i
standardised_surprise_i = surprise_i / historical_surprise_std_i
~~~

Construct separate US and euro-area surprise factors, with signs adjusted so that the interpretation is economically coherent:

~~~text
relative_surprise = US_surprise_factor - EZ_surprise_factor
~~~

Potential releases:
- CPI and core inflation.
- PCE inflation.
- Employment and wages.
- Unemployment.
- PMI and business surveys.
- Retail sales.
- GDP and industrial production.
- Central-bank decisions and communication.

### 10.3 Point-in-time macro data

Every observation must include:
- Reference period.
- First publication timestamp.
- Original reported value.
- Consensus expectation, if available.
- Revision timestamp.
- Revised value.
- Source and ingestion timestamp.

Backtests must use only values available at the simulated decision time. Revised historical values must not be silently substituted for the original release. This is a key protection against look-ahead bias.

### 10.4 Conditional macro effects

A surprise's effect may depend on global financial conditions:

~~~text
return = beta0
       + beta1 * macro_surprise
       + beta2 * global_state
       + beta3 * macro_surprise * global_state
       + error
~~~

Potential state variables include VIX, Treasury volatility, credit spreads, funding stress and currency volatility.

---

## 11. Currency factors and funding markets

### 11.1 Carry

A simplified carry return includes the interest differential and exchange-rate change. Carry strategies can suffer sharp losses during funding stress and crowded-position unwinds.

Reference: Brunnermeier, Nagel & Pedersen, *Carry Trades and Currency Crashes*:
https://www.nber.org/papers/w14473

### 11.2 Momentum

~~~text
MOM_(t,k) = log(S_t / S_(t-k))
~~~

Test several horizons and separate time-series momentum from cross-sectional currency momentum.

### 11.3 Value

Potential slow-moving anchors include purchasing-power parity and real effective exchange rates. Value should be treated as context, not a short-term entry trigger.

### 11.4 Dollar factor and economic momentum

Estimate common dollar exposure across a basket of currency returns, respecting quote conventions. Also test relative growth and inflation momentum.

Reference: *Economic Momentum and Currency Returns*:
https://doi.org/10.1016/j.jfineco.2019.09.002

### 11.5 Covered interest parity and funding

A simplified covered-interest-parity relation is:

~~~text
F = S * (1 + i_domestic*T) / (1 + i_foreign*T)
~~~

Observed deviations can reflect funding constraints, credit risk, balance-sheet costs, transaction costs and demand for dollar funding. Cross-currency basis and FX swap liquidity are potential stress indicators, but institutional data may be costly or inaccessible.

BIS background:
https://www.bis.org/publ/qtrpdf/r_qt1609e.htm

---

## 12. Positioning and CFTC data

CFTC Commitments of Traders reports provide weekly futures positioning. They are delayed and should be used for medium-horizon context, not intraday order flow.

For a trader category:

~~~text
net_position = long - short
net_position_ratio = (long - short) / open_interest
position_change = net_position_t - net_position_(t-1)
~~~

Candidate analyses:
- Rolling percentile of net positioning.
- Positioning acceleration.
- Crowding and subsequent volatility.
- Position unwind combined with price reversal.
- Conditional behaviour during funding stress.

Official source:
https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm

---

## 13. Event-response research

A calendar is not an event model. Each release should record scheduled time, previous value, consensus, actual first release, surprise, revisions, pre-event price, post-event prices, spread and volatility.

For an event at time t:

~~~text
R(tau) = log(S_(t+tau) / S_(t-))
~~~

Study fixed horizons such as 1, 5, 15, 30 and 60 minutes, 4 hours and 1 day.

Separate immediate reaction, continuation, reversal, spread widening, volatility expansion and later repricing of expected policy rates.

Do not hard-code rules such as "better US data means buy USD". The relevant information is the surprise relative to expectations and its interaction with the market state.

---

## 14. Model inventory

Models should be selected by their specific purpose, not by popularity.

| Model | Intended role |
|---|---|
| OLS, Ridge, Lasso | Transparent baselines and feature control |
| Logistic regression | Baseline directional probability |
| ARIMA | Linear time-series baseline |
| VAR | Joint dynamics across instruments |
| VECM | Long-run equilibrium and adjustment |
| GARCH family | Conditional volatility |
| HAR-RV | Multi-horizon realised volatility |
| Markov switching / HMM | Latent market states |
| State-space / Kalman filter | Dynamic relationships and fair value |
| Hawkes process | Clustered event intensity |
| Random Forest | Nonlinear baseline |
| XGBoost / LightGBM / CatBoost | Tabular nonlinear interactions |
| Quantile regression / quantile boosting | Conditional return and risk bands |
| SVM | Smaller nonlinear classification problems |
| TCN, LSTM, GRU, Transformer | Later-stage sequential modelling only when data volume justifies it |
| Bayesian regression | Parameter uncertainty |
| Bayesian online changepoint detection | Structural changes |
| Contextual bandits | Constrained strategy selection after sufficient evidence |

Deep learning is not automatically superior in noisy, limited or costly-to-trade markets. Begin with transparent baselines and require each complex model to demonstrate incremental out-of-sample value.

---

## 15. Opportunity evaluation

The engine should estimate more than direction:
- Probability of a profitable outcome.
- Expected movement.
- Expected holding time.
- Probability of stop before target.
- Expected adverse excursion.
- Expected spread, commission and slippage.
- Expected net return.
- Uncertainty around each estimate.

Simplified expectancy:

~~~text
EV = P(win)*average_win
   - P(loss)*average_loss
   - total_cost
~~~

A conditional forecast can be written as:

~~~text
E[R_(t+h) | X_t, market_state_t]
~~~

Use triple-barrier labels as a candidate trade-outcome target:
1. Profit-taking boundary.
2. Stop-loss boundary.
3. Time-expiry boundary.

Position sizing must be risk-based and constrained by actual broker contract specifications:

~~~text
lots = (equity * risk_fraction)
       / (stop_distance * pip_value_per_lot)
~~~

The executor must reject orders that violate maximum risk, margin, exposure, minimum-volume or data-quality constraints.

---

## 16. Validation and protection against false discoveries

Testing many strategies creates selection bias. The best historical result may be the best by chance.

Every candidate must pass:
- Chronological training and validation.
- Walk-forward testing.
- Purging of overlapping labels.
- Embargo where required.
- Untouched final holdout.
- Probability of Backtest Overfitting analysis where applicable.
- Deflated Sharpe Ratio.
- Block bootstrap or other dependence-aware uncertainty estimates.
- Transaction-cost stress tests.
- Parameter stability tests.
- Regime-specific failure analysis.
- Paper trading and execution comparison.

Track net expectancy, profit factor, Sharpe and Sortino ratios, maximum drawdown, Calmar ratio, win rate and average win/loss, Brier score and calibration, turnover, tail loss and execution shortfall.

A high win rate does not prove profitability. A positive backtest does not prove live profitability.

Key references:
- Bailey et al., *The Probability of Backtest Overfitting*: https://escholarship.org/uc/item/4w1110bb
- Bailey & López de Prado, *The Deflated Sharpe Ratio*: https://doi.org/10.2139/ssrn.2460551

---

## 17. Data procurement, provider coverage and source hierarchy

The data strategy is **free-first, multi-source and rights-aware**. The objective is not to collect the largest possible number of feeds. It is to obtain enough reliable, timestamped and independently cross-checked observations to test each research hypothesis.

Provider availability, plan limits, instrument coverage, historical depth and licensing terms change. Treat the provider descriptions below as an acquisition plan, not proof that every symbol or endpoint is currently available on a free tier. The data audit must verify actual responses before a provider is promoted to production.

### 17.1 Core instrument universe

The first synthetic EUR/USD experiment requires seven instruments:

| Instrument | Role | Priority |
|---|---|---|
| EUR/USD | Direct market and execution reference | Essential |
| EUR/JPY | Synthetic route 1 numerator | Essential |
| USD/JPY | Synthetic route 1 denominator | Essential |
| EUR/GBP | Synthetic route 2 first leg | Essential |
| GBP/USD | Synthetic route 2 second leg | Essential |
| EUR/CHF | Synthetic route 3 numerator | Essential |
| USD/CHF | Synthetic route 3 denominator | Essential |

Supporting instruments should be added when a defined experiment needs them: GBP/JPY, AUD/USD, NZD/USD, USD/CAD, EUR futures, DXY and relevant rates. Do not make optional instruments hard dependencies of the core engine.

### 17.2 Primary and supplementary providers

| Provider / source | Data contribution | Cost and access position | Intended use and limitations |
|---|---|---|---|
| Headway MT5 | Broker-specific EUR/USD and available cross-pair ticks, bars, bid/ask and actual fills | Platform access subject to account, symbol and broker conditions | Final execution reference. Confirm which crosses are exposed and how much history is available. Terminal must be connected for live collection. |
| Twelve Data | Forex reference symbols, historical/intraday endpoints and streaming options | Free Basic access is limited by current credits, endpoints and streaming entitlements; verify current plan limits | Main supplementary FX research feed. Do not assume free REST polling supports continuous collection of all seven instruments. |
| Dukascopy | Historical FX tick data with bid/ask and derived candles for supported instruments | Historical downloads may be accessible without a conventional paid API subscription; access method, redistribution and commercial rights must be checked | High-priority historical microstructure source. Useful for spread-aware research, but not Headway execution history. Third-party downloaders are tools, not the data owner or a licence grant. |
| OANDA | FX pricing API with bid/ask and streaming capabilities for supported instruments | Account, regional availability, API entitlement and usage conditions apply; verify before depending on it | Candidate independent intraday comparison feed. Test symbol coverage, stream limits and account eligibility. |
| Yahoo Finance | Historical and some current market observations for supported symbols | Commonly accessible without a paid API plan, but unofficial access methods and terms require care | Optional research cross-check or fallback only. Not a guaranteed live feed; do not assume independent liquidity sourcing or redistribution rights. |
| Alpha Vantage | FX conversion and forex time-series endpoints | Free limits apply; some intraday forex functionality is premium | Optional secondary source. Do not build a free intraday dependency around premium endpoints. |
| ECB Data Portal | Euro reference rates, euro-area monetary/financial statistics, yield curves and macro series | Public data access; individual dataset conditions and update frequencies vary | Official euro-area reference and macro context. Reference rates are not executable intraday quotes. |
| Deutsche Bundesbank | German rates and financial/economic time series | Public data/API access, subject to dataset metadata and terms | Candidate official source for German sovereign yields, including the short maturities needed for rate-differential research. Verify exact series definitions and coverage. |
| US Treasury | Daily US Treasury par yield curve and related official rates | Public daily data | Official US yield input. Daily observations are macro context, not intraday trading quotes. |
| FRED / ALFRED | US and international macroeconomic series, release histories and vintages where available | API key is free; series-level terms and third-party rights differ | Convenient research access and point-in-time vintage support. Review each series' rights, storage and machine-learning conditions before commercial use. Prefer the original publisher where licensing is unclear. |
| Eurostat | HICP, labour, national accounts and other European statistics | Public statistical access | Euro-area macro variables. Preserve release dates, revisions and first-release vintages to prevent lookahead. |
| CFTC | Commitments of Traders positioning reports and futures market statistics | Public reports and downloadable data | Free positioning context. Weekly and delayed; never treat it as an intraday flow signal. |
| CME Group | Euro FX futures and options quotes, volume, open interest and historical products | Delayed public quotes are available; real-time, historical tick and depth products may require fees and exchange agreements | Futures price-discovery and options research. Delayed quotes are insufficient to prove fast live lead-lag. |
| Federal Reserve / FRED source series | US policy, rates and macroeconomic context | Public releases and datasets, with source-specific terms | Use official releases and preserve publication timestamps and revisions. |

Useful official or provider links:
- Headway: https://headway-online.com/ (broker portal; confirm current MT5 symbol specifications)
- MetaTrader 5 Python integration: https://www.mql5.com/en/docs/python_metatrader5
- Twelve Data: https://twelvedata.com/ and https://twelvedata.com/docs
- Dukascopy historical data tooling: https://www.dukascopy-node.app/ (third-party downloader; review Dukascopy data terms)
- Dukascopy: https://www.dukascopy.com/
- OANDA pricing API: https://developer.oanda.com/rest-live-v20/pricing-ep/
- Alpha Vantage: https://www.alphavantage.co/documentation/
- Yahoo Finance terms: https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html
- ECB Data Portal: https://data.ecb.europa.eu/
- Bundesbank time-series database: https://www.bundesbank.de/en/statistics/time-series-databases
- US Treasury interest-rate data: https://home.treasury.gov/resource-center/data-chart-center/interest-rates
- FRED API: https://fred.stlouisfed.org/docs/api/fred/
- ALFRED: https://alfred.stlouisfed.org/
- Eurostat database: https://ec.europa.eu/eurostat/data/database
- CFTC Commitments of Traders: https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm
- CME market data: https://www.cmegroup.com/market-data.html

### 17.3 Recommended acquisition tiers

**Tier 1 — Build now, free-first**
- Headway MT5 for broker-specific observations and execution records.
- Twelve Data within the actual free-plan limits.
- Dukascopy historical data for backtesting, subject to source terms.
- ECB, Bundesbank, US Treasury and Eurostat for official macro/rate context.
- CFTC for weekly positioning.
- FRED/ALFRED only after checking series-level terms and point-in-time suitability.

**Tier 2 — Test as supplementary feeds**
- OANDA pricing API, if account and regional access permit.
- Yahoo Finance as a limited cross-check, not a production truth source.
- Alpha Vantage where the required endpoint is genuinely available on the free tier.
- CME delayed public data for exploratory futures work.

**Tier 3 — Pay only when a measured gap justifies it**
- CME historical tick, depth and real-time market data.
- Specialist institutional spot FX feeds such as EBS.
- LSEG or Bloomberg FX data and options surfaces.
- Specialist historical FX options volatility, risk-reversal and butterfly data.
- Licensed consensus-surprise datasets and institutional execution/flow data.

Do not buy Tier 3 data until a written experiment specifies the missing variable, required sampling frequency, historical depth, expected research benefit and a cheaper-source comparison.

### 17.4 What each source can and cannot establish

- **Headway quotes and fills** establish what our broker showed and what our account actually experienced. They do not represent the entire OTC FX market.
- **Dukascopy, Twelve Data and OANDA quotes** are separate observations of fragmented OTC markets. Differences may reflect liquidity sources, aggregation, timestamps, spreads or instrument conventions; they are not automatically arbitrage.
- **Yahoo Finance** may be useful for broad historical comparison, but source lineage, refresh behaviour and redistribution rights must not be assumed.
- **ECB reference rates** are official reference observations, not executable prices.
- **Treasury and Bundesbank yields** provide daily or published-time rate context, not tick-level signals.
- **CFTC positioning** is periodic and delayed.
- **CME delayed quotes** are not a substitute for synchronised real-time futures data when testing fast lead-lag effects.
- **Options-implied distributions** represent market prices and risk premia, not objective probabilities of future outcomes.

### 17.5 Free-tier capacity and collection design

A free API tier can be sufficient for development without being sufficient for continuous multi-instrument monitoring.

For example, polling seven instruments every minute requires 7 × 1,440 = 10,080 instrument requests per day, before retries, metadata calls or other endpoints. A provider whose free daily quota is below that cannot support this collection design through REST polling alone.

Therefore:
- Read current plan limits at runtime or record them in versioned provider configuration.
- Prefer a permitted streaming connection where it is genuinely included and stable.
- Use scheduled snapshots or lower-frequency collection for research that does not require every minute.
- Use MT5 ticks for broker-specific live collection when the terminal and broker permit it.
- Backfill history separately from live collection.
- Cache instrument discovery and metadata rather than repeatedly requesting them.
- Implement provider-specific rate limiting, exponential backoff and retry budgets.
- Never evade quotas through multiple accounts or other prohibited workarounds.
- Record missing intervals; do not silently forward-fill prices across gaps for microstructure research.

### 17.6 Provider independence and agreement

Multiple APIs do not necessarily mean multiple independent liquidity sources. Providers may aggregate overlapping banks, venues or institutional feeds.

The provider-agreement engine should record:
- Price and spread disagreement at matched timestamps.
- Market timestamp versus local receive timestamp.
- Quote age and asynchronous-leg risk.
- Known source lineage and aggregation method, where disclosed.
- Historical missing-data and correction rates.
- Instrument-specific coverage and session availability.
- Whether the observation is executable, indicative, delayed or a reference rate.

Do not count providers as independent votes unless their source independence is established. Use a robust consensus only after quote freshness, spreads and source quality have been assessed.

### 17.7 Data coverage audit before production

For every required instrument/provider combination, the audit must test and persist:

| Audit field | Required evidence |
|---|---|
| Symbol discovery | Exact provider symbol and successful response |
| Access entitlement | Endpoint works under the configured plan/account |
| Quote type | Bid/ask, midpoint, OHLC, tick, delayed or reference |
| Live freshness | Market timestamp and receive timestamp |
| Historical depth | First and last available observation |
| Sampling resolution | Actual tick/bar interval and missing intervals |
| Rate limits | Observed quota behaviour and documented limits |
| Reliability | Error rate, gaps, duplicates, stale quotes and outliers |
| Source rights | Storage, derived-data, display and redistribution permissions |

Use explicit states such as `available`, `delayed`, `historical_only`, `premium_required`, `unsupported`, `temporarily_unavailable` and `unverified`. An instrument must remain `unverified` until the endpoint has been tested; do not infer availability from a provider's marketing page.

### 17.8 Canonical observation and provenance record

Every market observation should retain at least:

~~~text
instrument
provider
provider_symbol
quote_type
bid
ask
mid
market_timestamp_utc
received_timestamp_utc
quote_age_ms
spread
session
is_delayed
is_executable
historical_batch_id
raw_record_id
quality_status
quality_flags
licence_or_terms_reference
~~~

For macroeconomic observations, also retain:
- Series identifier and original publisher.
- Observation period.
- Release/publication timestamp.
- Retrieval timestamp.
- First-release value and later revised value, where available.
- Consensus value and source, if collected.
- Units, frequency, seasonal adjustment and transformation.
- Vintage identifier or snapshot hash.

Store raw observations separately from normalised and derived datasets. Never overwrite raw data with cleaned data.

### 17.9 Data rights and commercial use

API access does not automatically grant permission to store indefinitely, redistribute raw observations, display exchange data to customers or train commercial models on every dataset.

Before commercial release, review the terms for each provider and, where relevant, the underlying exchange or data owner. Record whether each source permits:
- Personal research and internal model development.
- Persistent historical storage.
- Derived analytics and model training.
- Customer-facing display of derived values.
- Redistribution of raw or transformed data.
- Use in a paid API, terminal, report or white-label product.

Treat unclear rights as a blocker for public/commercial use until resolved. A provider's free price does not mean its data is unrestricted.


---

## 18. Proposed system architecture

~~~text
eurusd-edge-engine/
├── main.py
├── data.py
├── model.py
├── requirements.txt
├── runtime.txt
├── config/
│   ├── settings.py
│   ├── instruments.py
│   └── risk_limits.py
├── data/
│   ├── feeds/
│   │   ├── mt5_feed.py
│   │   ├── dukascopy_feed.py
│   │   ├── twelve_data_feed.py
│   │   └── cme_feed.py
│   ├── fundamentals/
│   │   ├── fred.py
│   │   ├── ecb.py
│   │   ├── eurostat.py
│   │   └── cot.py
│   ├── validation.py
│   ├── synchronisation.py
│   └── storage.py
├── features/
│   ├── cross_rates.py
│   ├── liquidity.py
│   ├── order_flow.py
│   ├── volatility.py
│   ├── futures_lead_lag.py
│   ├── options.py
│   ├── positioning.py
│   ├── macro_surprises.py
│   └── market_regimes.py
├── models/
│   ├── garch_model.py
│   ├── har_rv.py
│   ├── vecm.py
│   ├── regime_model.py
│   ├── opportunity_model.py
│   └── calibration.py
├── discovery/
│   ├── candidate_generator.py
│   ├── hypothesis_tester.py
│   ├── feature_interactions.py
│   └── experiment_registry.py
├── evaluation/
│   ├── backtester.py
│   ├── execution_simulator.py
│   ├── walk_forward.py
│   ├── pbo.py
│   ├── deflated_sharpe.py
│   └── performance.py
├── execution/
│   ├── mt5_executor.py
│   ├── trade_manager.py
│   ├── position_sizing.py
│   └── safety_checks.py
└── tests/
    ├── test_data.py
    ├── test_cross_rates.py
    ├── test_models.py
    └── test_execution.py
~~~

This is a target architecture, not an instruction to create empty modules immediately. Keep the existing root modules intact until their responsibilities are deliberately migrated and tested.

### Model hierarchy
1. **Data truth:** freshness, synchronisation, source agreement and executable quotes.
2. **Market state:** volatility, liquidity, funding, session, event risk and positioning.
3. **Specialist models:** relative value, price discovery, volatility and fundamentals.
4. **Opportunity evaluator:** expected return, probability, duration, costs and adverse risk.
5. **Capital allocator:** choose among validated opportunities and size risk.
6. **Execution:** manual approval or automated MT5 execution with hard safety limits.

---

## 19. Experiment 001 — synthetic EUR/USD versus direct EUR/USD

**Research question:** Does a discrepancy between direct EUR/USD and independently reconstructed cross-rate estimates predict subsequent EUR/USD returns after realistic trading costs?

### Required instruments
- EUR/USD
- EUR/JPY
- USD/JPY
- EUR/GBP
- GBP/USD
- EUR/CHF
- USD/CHF

### Procedure
1. Acquire historical bid/ask data for all instruments.
2. Standardise timestamps and quote conventions.
3. Synchronise observations without using future quotes.
4. Record quote age, source and spread.
5. Calculate each synthetic EUR/USD estimate.
6. Calculate robust consensus and cross-rate dispersion.
7. Calculate executable synthetic bid/ask bands.
8. Measure direct-versus-synthetic dislocation.
9. Test subsequent returns at 1, 5, 15, 30 and 60 minutes where data resolution supports those horizons.
10. Measure convergence frequency, time-to-convergence and adverse excursion.
11. Simulate Headway execution costs and fills.
12. Compare London, New York, overlap and other sessions.
13. Stratify by volatility and liquidity state.
14. Run chronological walk-forward validation and an untouched final holdout.

### Success criterion
Positive net expectancy on genuinely unseen data, robust to higher transaction costs, stable across reasonable parameter choices and not concentrated in a narrow period.

A statistically significant mid-price relationship that disappears after executable costs is a failed trading hypothesis.

---

## 20. Implementation phases

### Phase 1 — Data foundation
- Download historical EUR/USD ticks.
- Obtain related currency-pair data.
- Capture Headway MT5 quotes.
- Standardise UTC timestamps.
- Validate bid/ask and detect duplicates, gaps and stale observations.

### Phase 2 — Synthetic fair-value engine
- Implement the three cross-rate identities.
- Calculate synthetic consensus and dispersion.
- Add executable bid/ask boundaries.
- Build tests for quote-side arithmetic and timestamp alignment.

### Phase 3 — Market-state engine
- Realised volatility and range estimators.
- HAR-RV and GARCH comparisons.
- Liquidity proxies.
- Session and event flags.
- Regime probabilities.

### Phase 4 — Price-discovery research
- Add EUR futures data if accessible.
- Test futures-to-spot lead-lag.
- Estimate rolling relationships by session and regime.

### Phase 5 — Fundamentals and positioning
- US/EZ rate differentials.
- Point-in-time macro surprises.
- COT positioning.
- Inflation and growth momentum.
- Funding and liquidity proxies.

### Phase 6 — Opportunity discovery
- Generate candidate rules and interactions.
- Establish transparent baselines.
- Run purged walk-forward tests.
- Include transaction costs.
- Record every experiment.

### Phase 7 — Paper trading and execution
- Connect to Headway MT5.
- Start with manual approval.
- Compare intended and actual execution.
- Enable automation only after independent validation and risk-control testing.

---

## 21. Explicit non-goals and safeguards

Do not:
- Build another RSI/MACD-only strategy.
- Treat retail tick volume as institutional order flow.
- Treat cross-provider price differences as arbitrage without synchronisation and executable quotes.
- Start with deep learning before data quality and baselines are established.
- Buy institutional data before identifying a specific information gap.
- Allow an adaptive model to allocate capital based on a short backtest.
- Enable live trading because of one positive backtest.
- Replace missing data with fabricated zeros or proxy values without explicit labels.
- Mix macro forecast horizons with tick-level trading signals without a defined model boundary.

The engine must support **no trade** as a valid and often preferred decision.

---

## 22. Core reading and reference links

These references provide the conceptual foundation. Verify exact paper metadata and access before citing them in external publications.

### Market microstructure and price discovery
- Evans & Lyons, *Order Flow and Exchange Rate Dynamics*: https://www.journals.uchicago.edu/doi/full/10.1086/324391
- Evans & Lyons, *Understanding Order Flow*: https://faculty.georgetown.edu/evansm1/wpapers_files/understandingv3.pdf
- BIS, FX execution landscape through the 2025 Triennial Survey: https://www.bis.org/publications/qr-202512/fx-trade-execution-landscape-through-prism-2025-bis-triennial-survey

### Liquidity and arbitrage
- Ranaldo & Santucci de Magistris, *Liquidity in the Global Currency Market*: https://doi.org/10.1016/j.jfineco.2022.09.004
- NBER research on FX arbitrage execution risk: https://www.nber.org/papers/w26706

### Currency factors and funding
- Brunnermeier, Nagel & Pedersen, *Carry Trades and Currency Crashes*: https://www.nber.org/papers/w14473
- *Economic Momentum and Currency Returns*: https://doi.org/10.1016/j.jfineco.2019.09.002

### Backtest validation
- Bailey et al., *The Probability of Backtest Overfitting*: https://escholarship.org/uc/item/4w1110bb
- Bailey & López de Prado, *The Deflated Sharpe Ratio*: https://doi.org/10.2139/ssrn.2460551

### Data providers and standards
- Dukascopy historical data tooling: https://www.dukascopy-node.app/
- MetaTrader 5 Python integration: https://www.mql5.com/en/docs/python_metatrader5
- FRED API: https://fred.stlouisfed.org/docs/api/fred/
- ECB Data Portal: https://data.ecb.europa.eu/
- CFTC COT: https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm
- CME market data: https://www.cmegroup.com/market-data.html

---

## 23. Commercial model — how the project can make money

The project has two possible sources of value:

1. **Trading value:** identify and execute opportunities whose expected returns remain positive after realistic costs.
2. **Product value:** turn validated market research and decision-support tools into a service other traders, developers or financial businesses are willing to pay for.

These are separate routes. The system does not need to prove that it can trade profitably before every part of the software has product value, but no unvalidated signal should be marketed as a proven edge.

### 23.1 Revenue routes

| Route | What customers pay for | Evidence required before charging |
|---|---|---|
| Proprietary trading | Net returns from opportunities traded using the engine | Robust out-of-sample results, realistic execution tests, controlled drawdown and sustained paper-trading evidence |
| Trader subscription | Market-state analysis, synthetic-value dislocations, probability estimates, trade scenarios and alerts | Reliable data, transparent methodology, historical performance records and useful day-to-day delivery |
| API access | Structured fair-value, liquidity, volatility and opportunity data for other applications | Stable API, documented fields, uptime, latency and reproducible outputs |
| Professional / team licence | Research dashboards, alerts, exports and workflow tools for trading teams | Product reliability, access controls, support and clear commercial terms |
| White-label / data licensing | Selected analytics embedded in another platform under its brand | Clear data rights, documented model limitations, service-level expectations and licensing terms |

A later product could combine a free basic market view with paid advanced analytics, alerts, API limits or team features. Pricing should be tested with real users rather than guessed in advance.

### 23.2 What the product would actually sell

The commercial product should sell decision-support information, not a promise that EUR/USD will move in a particular direction.

Potential outputs include:
- Direct-versus-synthetic EUR/USD dislocation, with source freshness and executable quote bounds.
- Market-state classification: normal, thin, deteriorating, dislocated or unreliable.
- Volatility and expected-range estimates over defined horizons.
- Evidence that a related market is leading or lagging, where validated.
- Event and macro context with publication timestamps.
- Opportunity cards showing BUY, SELL or WAIT; entry zone, invalidation/stop, target, expiry, estimated costs, expected net value and uncertainty.
- A record of prior calls, including losing calls, revisions and periods when the system correctly advised no trade.

Each output must show its timestamp, forecast horizon, data quality and model version. A WAIT decision is a legitimate product result.

### 23.3 Commercialisation sequence

**Stage 1 — Build and validate**
- Complete the core data and synthetic-value experiment.
- Compare model outputs with simple baselines.
- Run chronological walk-forward and untouched holdout tests.
- Include spread, commission, slippage, financing and missed-fill assumptions.
- Record every signal and every no-trade decision.

**Stage 2 — Paper-trading proof**
- Run the engine live without risking capital.
- Compare intended entry/exit prices with actual Headway quotes and achievable fills.
- Publish or retain a timestamped performance record.
- Track net expectancy, drawdown, calibration, turnover, signal frequency and execution shortfall.

**Stage 3 — Small external product test**
- Give a small group of traders access to a read-only dashboard or alerts.
- Measure whether the information improves their workflow and whether they return to use it.
- Collect feedback on clarity, reliability and usefulness.
- Test willingness to pay before building a large subscription platform.

**Stage 4 — Paid release**
- Introduce a limited subscription or API tier only when the service is stable and its limitations are clearly disclosed.
- Keep performance reporting independently reproducible.
- Monitor data-provider terms, privacy, security, support costs and service availability.

**Stage 5 — Expand**
- Add team licences or white-label distribution if actual demand supports them.
- Consider additional currency pairs only after the EUR/USD workflow is reliable.
- Reassess model performance continuously; retire features that stop adding value.

### 23.4 What counts as proof of commercial value

For a trading strategy, report at minimum:
- Net expectancy per trade after all estimated costs.
- Maximum drawdown and tail losses.
- Profit factor and risk-adjusted returns.
- Number of trades and sample period.
- Performance by session and market regime.
- Walk-forward and untouched holdout results.
- Difference between simulated and observed execution.
- Confidence intervals and periods of underperformance.

For a software service, measure:
- Active and returning users.
- Alert delivery reliability and data freshness.
- API uptime and latency.
- User retention and conversion to paid plans.
- Support and data costs per customer.
- Renewal rate and customer feedback.

Do not present a backtest, a short profitable period or a high directional accuracy score as proof of a commercially reliable trading edge.

### 23.5 Important boundaries

- Never sell guaranteed returns, risk-free arbitrage or certainty about future prices.
- Do not hide losing signals, model changes or periods of poor performance.
- Do not redistribute market data unless the relevant provider licence permits it.
- Keep research outputs distinct from personalised financial advice.
- Before offering paid signals, managed accounts, copy trading or execution services, check the regulatory requirements in every jurisdiction where the service will operate, including Uganda where applicable. Obtain qualified legal/regulatory advice rather than assuming a disclaimer removes obligations.
- Keep customer funds and broker credentials outside the research engine; never require customers to hand over account passwords.
- Do not enable live automated trading for customers until execution controls, security, monitoring and failure handling have been tested.

**Commercial principle:** first build an engine that measures something useful; then prove that it is reliable; then find out who will pay for that usefulness. Trading profits are one possible outcome, not the only business model.

---

## 24. Research governance

Every new model or strategy must have:
- A written mechanism hypothesis.
- A defined target and forecast horizon.
- A documented data source and availability timestamp.
- A baseline comparison.
- A transaction-cost model.
- A chronological validation plan.
- An experiment ID and immutable result record.
- A failure analysis.

The project succeeds by finding a small number of robust, executable opportunities—not by accumulating indicators, models or positive backtests.
