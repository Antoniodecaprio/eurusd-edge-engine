import logging

import numpy as np
import pandas as pd
from arch import arch_model
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)

DIRECTION_HORIZON_BARS = 24
MIN_TRAIN_ROWS = 120
MIN_TEST_ROWS = 30


def forecast_garch_volatility(returns, horizon=24):
    """Return cumulative forecast log-return volatility over the requested bars."""
    clean_returns = pd.Series(returns).replace([np.inf, -np.inf], np.nan).dropna()
    if len(clean_returns) < 60:
        raise ValueError("At least 60 hourly returns are required for volatility forecasting")
    if horizon < 1:
        raise ValueError("Volatility forecast horizon must be positive")

    scaled_returns = clean_returns * 100.0
    try:
        model = arch_model(
            scaled_returns,
            mean="Zero",
            vol="Garch",
            p=1,
            q=1,
            rescale=False,
        )
        fitted = model.fit(disp="off", show_warning=False)
        variance_path = fitted.forecast(horizon=int(horizon)).variance.iloc[-1]
        # Sum hourly conditional variances to estimate cumulative horizon variance.
        cumulative_variance = float(variance_path.sum())
        if not np.isfinite(cumulative_variance) or cumulative_variance < 0:
            raise ValueError("GARCH produced invalid forecast variance")
        return float(np.sqrt(cumulative_variance) / 100.0)
    except Exception as exc:
        logger.exception("GARCH estimation failed; using historical-volatility fallback")
        # Explicit fallback: historical hourly standard deviation scaled by sqrt(time).
        fallback = float(clean_returns.std(ddof=1) * np.sqrt(horizon))
        if not np.isfinite(fallback) or fallback < 0:
            raise ValueError("Unable to estimate forecast volatility") from exc
        return fallback


def generate_features(df, yield_spread=None):
    """Build causal hourly features and a 24-bar forward direction target.

    The latest 24 target values are intentionally NaN because their outcomes
    have not happened yet. Yield spread is omitted until a correctly matched,
    timestamped US/German 2-year series is available.
    """
    result = df.copy()
    close = pd.to_numeric(result["Close"], errors="coerce")
    high = pd.to_numeric(result["High"], errors="coerce")
    low = pd.to_numeric(result["Low"], errors="coerce")
    dxy_close = pd.to_numeric(result["DXY_Close"], errors="coerce")

    result["log_ret"] = np.log(close / close.shift(1))
    dxy_ret = dxy_close.pct_change()
    result["dxy_corr"] = result["log_ret"].rolling(24, min_periods=24).corr(dxy_ret)

    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14, min_periods=14).mean()
    loss = (-delta.clip(upper=0)).rolling(14, min_periods=14).mean()
    relative_strength = gain / loss.replace(0, np.nan)
    result["rsi"] = 100.0 - (100.0 / (1.0 + relative_strength))
    result.loc[(loss == 0) & (gain > 0), "rsi"] = 100.0
    result.loc[(loss == 0) & (gain == 0), "rsi"] = 50.0

    previous_close = close.shift(1)
    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    result["atr"] = true_range.rolling(14, min_periods=14).mean()

    future_close = close.shift(-DIRECTION_HORIZON_BARS)
    result["target"] = np.where(
        future_close.notna(),
        (future_close > close).astype(float),
        np.nan,
    )

    features = ["dxy_corr", "rsi", "atr"]
    result[features] = result[features].replace([np.inf, -np.inf], np.nan)
    return result, features


def train_and_predict(df, features):
    """Train a chronological, purged logistic model and score it out of sample."""
    missing = [feature for feature in features if feature not in df.columns]
    if missing:
        raise ValueError(f"Missing model features: {', '.join(missing)}")
    if "target" not in df.columns:
        raise ValueError("Training target column is missing")

    # Keep all rows with usable features for live inference, but only rows with
    # observed future outcomes can enter supervised training or evaluation.
    feature_rows = df.replace([np.inf, -np.inf], np.nan).dropna(subset=features)
    labelled = feature_rows.dropna(subset=["target"]).copy()
    if len(labelled) < MIN_TRAIN_ROWS + MIN_TEST_ROWS + DIRECTION_HORIZON_BARS:
        raise ValueError(
            "Insufficient labelled history for chronological validation; "
            f"need at least {MIN_TRAIN_ROWS + MIN_TEST_ROWS + DIRECTION_HORIZON_BARS} "
            f"labelled rows, received {len(labelled)}"
        )

    split = int(len(labelled) * 0.8)
    # Purge 24 bars from the training tail so no training label's forward
    # outcome window overlaps the first validation label's outcome window.
    train_end = split - DIRECTION_HORIZON_BARS
    train = labelled.iloc[:train_end]
    test = labelled.iloc[split:]

    if len(train) < MIN_TRAIN_ROWS or len(test) < MIN_TEST_ROWS:
        raise ValueError(
            f"Insufficient train/test rows after 24-bar purge "
            f"(train={len(train)}, test={len(test)})"
        )

    X_train = train[features].astype(float)
    y_train = train["target"].astype(int)
    X_test = test[features].astype(float)
    y_test = test["target"].astype(int)

    if y_train.nunique() < 2:
        raise ValueError("Training period contains only one target class")
    if y_test.nunique() < 2:
        raise ValueError("Validation period contains only one target class")

    pipeline = Pipeline(
        steps=[
            ("scale", StandardScaler()),
            ("classifier", LogisticRegression(C=0.1, max_iter=1000)),
        ]
    )
    pipeline.fit(X_train, y_train)

    test_probabilities = pipeline.predict_proba(X_test)[:, 1]
    brier = float(brier_score_loss(y_test, test_probabilities))
    training_base_rate = float(y_train.mean())
    baseline_predictions = np.full(len(y_test), training_base_rate)
    baseline_brier = float(brier_score_loss(y_test, baseline_predictions))
    bss = (
        float(1.0 - (brier / baseline_brier))
        if baseline_brier > 0
        else 0.0
    )

    # The live feature row is the latest completed candle, even though its
    # future target is not yet known and therefore is excluded from training.
    live_row = feature_rows.iloc[[-1]][features].astype(float)
    probability_up = float(pipeline.predict_proba(live_row)[0, 1])

    if not np.isfinite(probability_up):
        raise ValueError("Model returned a non-finite live probability")

    return probability_up, bss, brier, baseline_brier
