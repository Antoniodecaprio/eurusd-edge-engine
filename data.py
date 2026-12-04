import logging
import os

import numpy as np
import pandas as pd
import requests
import yfinance as yf
from fredapi import Fred

logger = logging.getLogger(__name__)

FRED_API_KEY = os.getenv("FRED_API_KEY")
TWELVE_DATA_KEY = os.getenv("TWELVE_DATA_KEY")


def _normalise_ohlc(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    """Validate and standardise hourly OHLC data with a UTC index."""
    if frame is None or frame.empty:
        raise ValueError(f"{source} returned no market candles")

    result = frame.copy()
    if not isinstance(result.index, pd.DatetimeIndex):
        if "datetime" not in result.columns:
            raise ValueError(f"{source} data has no datetime index")
        result["datetime"] = pd.to_datetime(
            result["datetime"], utc=True, errors="coerce"
        )
        result = result.set_index("datetime")
    elif result.index.tz is None:
        result.index = result.index.tz_localize("UTC")
    else:
        result.index = result.index.tz_convert("UTC")

    result = result.sort_index()
    result = result[~result.index.duplicated(keep="last")]

    required = ["Open", "High", "Low", "Close"]
    missing = [column for column in required if column not in result.columns]
    if missing:
        raise ValueError(
            f"{source} data is missing OHLC columns: {', '.join(missing)}"
        )

    for column in required:
        result[column] = pd.to_numeric(result[column], errors="coerce")

    result = result.replace([np.inf, -np.inf], np.nan)
    result = result.dropna(subset=required)
    result = result[(result[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]

    if result.empty:
        raise ValueError(f"{source} returned no valid OHLC candles")

    return result[required]


def _fetch_eurusd_twelvedata() -> pd.DataFrame:
    if not TWELVE_DATA_KEY:
        return pd.DataFrame()

    url = "https://api.twelvedata.com/time_series"
    params = {
        "symbol": "EUR/USD",
        "interval": "1h",
        "outputsize": 1000,
        "apikey": TWELVE_DATA_KEY,
    }

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    payload = response.json()

    if "values" not in payload:
        message = payload.get("message") or payload.get("code") or "unknown provider error"
        raise ValueError(f"Twelve Data did not return EUR/USD candles: {message}")

    frame = pd.DataFrame(payload["values"])
    frame = frame.rename(
        columns={
            "open": "Open",
            "high": "High",
            "low": "Low",
            "close": "Close",
        }
    )
    return _normalise_ohlc(frame, "Twelve Data EUR/USD")


def _fetch_eurusd_yahoo() -> pd.DataFrame:
    frame = yf.Ticker("EURUSD=X").history(
        period="60d",
        interval="1h",
        auto_adjust=False,
        timeout=10,
    )
    return _normalise_ohlc(frame, "Yahoo Finance EUR/USD")


def _fetch_dxy_yahoo() -> pd.DataFrame:
    frame = yf.Ticker("DX-Y.NYB").history(
        period="60d",
        interval="1h",
        auto_adjust=False,
        timeout=10,
    )
    if frame is None or frame.empty:
        raise ValueError("Yahoo Finance returned no DXY candles")

    frame = frame.copy()
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise ValueError("Yahoo Finance DXY data has no datetime index")
    if frame.index.tz is None:
        frame.index = frame.index.tz_localize("UTC")
    else:
        frame.index = frame.index.tz_convert("UTC")

    if "Close" not in frame.columns:
        raise ValueError("Yahoo Finance DXY data has no Close column")

    frame["DXY_Close"] = pd.to_numeric(frame["Close"], errors="coerce")
    frame = frame[["DXY_Close"]].replace([np.inf, -np.inf], np.nan).dropna()
    frame = frame[frame["DXY_Close"] > 0]
    frame = frame.sort_index()
    frame = frame[~frame.index.duplicated(keep="last")]

    if frame.empty:
        raise ValueError("Yahoo Finance returned no valid DXY closing prices")

    return frame


def fetch_market_data() -> pd.DataFrame:
    """Fetch and time-align closed H1 EUR/USD and DXY candles.

    DXY is a required independent input. It is never replaced with EUR/USD
    prices, because that would manufacture a false correlation feature.
    """
    eur_errors = []

    try:
        df_eur = _fetch_eurusd_twelvedata()
    except Exception as exc:
        eur_errors.append(f"Twelve Data: {exc}")
        logger.warning("Twelve Data EUR/USD request failed: %s", exc)
        df_eur = pd.DataFrame()

    if df_eur.empty:
        try:
            df_eur = _fetch_eurusd_yahoo()
        except Exception as exc:
            eur_errors.append(f"Yahoo Finance: {exc}")
            logger.exception("Yahoo Finance EUR/USD request failed")
            raise ValueError(
                "Unable to obtain EUR/USD hourly candles. "
                + " | ".join(eur_errors)
            ) from exc

    # Both providers return the newest candle, which may still be forming.
    # Remove it before calculating features.
    if len(df_eur) > 1:
        df_eur = df_eur.iloc[:-1].copy()
    else:
        raise ValueError("Not enough EUR/USD candles after removing the live candle")

    try:
        df_dxy = _fetch_dxy_yahoo()
    except Exception as exc:
        logger.exception("DXY data unavailable")
        raise ValueError(
            "DXY data is unavailable. Forecast halted rather than substituting "
            "EUR/USD prices for the DXY series."
        ) from exc

    # Align on timestamps and carry DXY forward for no more than two hourly bars.
    # Do not fill backwards: that would introduce future information.
    combined = df_eur.join(df_dxy, how="left")
    combined["DXY_Close"] = combined["DXY_Close"].ffill(limit=2)
    combined = combined.dropna(subset=["Open", "High", "Low", "Close", "DXY_Close"])

    if len(combined) < 120:
        raise ValueError(
            f"Only {len(combined)} aligned EUR/USD-DXY candles are available; "
            "at least 120 are required"
        )

    return combined


def fetch_yield_spread():
    """Fetch the configured FRED yield input.

    The existing German series IRLTLT01DEM156N is a long-term government
    yield series, not a German 2-year yield. It is therefore not labelled
    or returned as a 2-year/2-year spread. Until a valid German 2-year
    series is configured, return None so the model can omit this feature.
    """
    if not FRED_API_KEY:
        logger.warning("FRED_API_KEY is not configured; yield feature unavailable")
        return None

    try:
        fred = Fred(api_key=FRED_API_KEY)
        us_2y_series = fred.get_series("DGS2").dropna()
        if us_2y_series.empty:
            logger.warning("FRED returned no US 2-year yield observations")
            return None

        # Do not subtract a German 10-year series and misrepresent it as a
        # German 2-year yield spread.
        logger.warning(
            "German 2-year yield series is not configured; omitting yield spread"
        )
        return None
    except Exception:
        logger.exception("FRED yield data request failed")
        return None
