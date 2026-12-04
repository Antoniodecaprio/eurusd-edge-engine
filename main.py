from __future__ import annotations

import logging
import math
import time
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from data import fetch_market_data, fetch_yield_spread
from model import forecast_garch_volatility, generate_features, train_and_predict

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="EUR/USD Edge Engine",
    description="Short-term EUR/USD forecasting and volatility analytics API",
    version="1.0.1",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ForecastRequest(BaseModel):
    # This controls the volatility-range horizon. The current direction model
    # still predicts whether EUR/USD will be higher after 24 hourly bars.
    forecast_days: int = Field(default=1, ge=1, le=7)


def _finite_float(value: Any, field_name: str) -> float:
    """Convert a numeric value to a finite Python float suitable for JSON."""
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field_name} is not a valid number") from exc

    if not math.isfinite(result):
        raise ValueError(f"{field_name} is not finite")
    return result


@app.get("/")
def health_check():
    return {
        "status": "success",
        "service": "EUR/USD Edge Engine",
        "version": app.version,
    }


@app.get("/health")
def health():
    return {"status": "healthy", "service": "EUR/USD Edge Engine"}


@app.post("/short_term_forecast")
def get_forecast(req: ForecastRequest):
    start_time = time.perf_counter()

    try:
        # 1. Fetch and validate market data.
        df = fetch_market_data()
        if df is None or df.empty:
            raise ValueError("Market-data provider returned no candles")

        required_columns = {"Open", "High", "Low", "Close", "DXY_Close"}
        missing_columns = required_columns.difference(df.columns)
        if missing_columns:
            raise ValueError(
                "Market data is missing required columns: "
                + ", ".join(sorted(missing_columns))
            )

        df = df.replace([np.inf, -np.inf], np.nan)
        df = df.dropna(subset=["High", "Low", "Close"]).copy()

        if len(df) < 120:
            raise ValueError(
                f"Insufficient market history: received {len(df)} usable candles; "
                "at least 120 are required"
            )

        current_price = _finite_float(df["Close"].iloc[-1], "current_price")
        if current_price <= 0:
            raise ValueError("Current EUR/USD price must be positive")

        # 2. Obtain the latest yield-spread input and estimate volatility.
        yield_spread = _finite_float(fetch_yield_spread(), "yield_spread")
        returns = np.log(df["Close"] / df["Close"].shift(1)).replace(
            [np.inf, -np.inf], np.nan
        ).dropna()

        if len(returns) < 60:
            raise ValueError("Insufficient return history to estimate volatility")

        volatility_horizon_hours = req.forecast_days * 24
        predicted_vol = _finite_float(
            forecast_garch_volatility(
                returns,
                horizon=volatility_horizon_hours,
            ),
            "predicted_volatility",
        )
        if predicted_vol < 0:
            raise ValueError("Predicted volatility cannot be negative")

        # 3. Generate features and obtain the model's out-of-sample validation.
        df_features, features = generate_features(df.copy(), yield_spread)
        prob_up, bss, brier, baseline_brier = train_and_predict(
            df_features,
            features,
        )

        prob_up = _finite_float(prob_up, "probability_up")
        bss = _finite_float(bss, "brier_skill_score")
        brier = _finite_float(brier, "brier")
        baseline_brier = _finite_float(baseline_brier, "baseline_brier")

        if not 0.0 <= prob_up <= 1.0:
            raise ValueError("Model probability is outside the [0, 1] range")

        # This is an indicative symmetric volatility envelope, not a
        # directional price target or a guaranteed trading range.
        range_pct = predicted_vol * 1.5
        expected_high = current_price * (1.0 + range_pct)
        expected_low = current_price * (1.0 - range_pct)

        validation_passed = bss > 0.05
        signal = "NEUTRAL"
        if validation_passed:
            if prob_up > 0.60:
                signal = "BUY"
            elif prob_up < 0.40:
                signal = "SELL"

        # Use the latest available feature row for diagnostic factor values.
        latest_features = df_features.dropna(subset=features)
        if latest_features.empty:
            raise ValueError("No complete latest feature row is available")

        latest = latest_features.iloc[-1]
        factors = {
            "yield_spread": yield_spread,
            "dxy_corr": _finite_float(latest["dxy_corr"], "dxy_corr"),
            "rsi": _finite_float(latest["rsi"], "rsi"),
            "atr": _finite_float(latest["atr"], "atr"),
        }

        processing_time_ms = (time.perf_counter() - start_time) * 1000.0

        return {
            "status": "success",
            "data": {
                "current_price": current_price,
                "signal": signal,
                "probability_up": prob_up,
                "expected_range_high": _finite_float(
                    expected_high, "expected_range_high"
                ),
                "expected_range_low": _finite_float(
                    expected_low, "expected_range_low"
                ),
                "expected_range_pips": _finite_float(
                    range_pct * 10000.0, "expected_range_pips"
                ),
                "forecast_days": req.forecast_days,
                "direction_horizon_hours": 24,
                "volatility_horizon_hours": volatility_horizon_hours,
                "validation": {
                    "brier_skill_score": bss,
                    "brier": brier,
                    "baseline_brier": baseline_brier,
                    "validation_passed": bool(validation_passed),
                },
                "factors": factors,
                "processing_time_ms": round(processing_time_ms, 2),
            },
        }

    except (ValueError, KeyError, IndexError) as exc:
        logger.warning("Forecast request could not be completed: %s", exc)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected short-term forecast failure")
        raise HTTPException(
            status_code=502,
            detail="Forecast could not be completed because a data provider or model operation failed",
        ) from exc
