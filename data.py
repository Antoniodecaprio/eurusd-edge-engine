import os
import pandas as pd
import numpy as np
import yfinance as yf
import requests
from fredapi import Fred
import logging

logger = logging.getLogger(__name__)

FRED_API_KEY = os.getenv("FRED_API_KEY")
TWELVE_DATA_KEY = os.getenv("TWELVE_DATA_KEY")

def fetch_market_data():
    """Fetches H1 candles for EUR/USD and DXY."""
    df_eur = pd.DataFrame()
    
    # 1. Fetch EUR/USD
    if TWELVE_DATA_KEY:
        try:
            url = f"https://api.twelvedata.com/time_series?symbol=EUR/USD&interval=1h&outputsize=1000&apikey={TWELVE_DATA_KEY}"
            response = requests.get(url, timeout=5).json()
            if 'values' in response:
                df_eur = pd.DataFrame(response['values'])
                df_eur['datetime'] = pd.to_datetime(df_eur['datetime'], utc=True) 
                df_eur = df_eur.set_index('datetime').sort_index()
                for col in ['open', 'high', 'low', 'close']:
                    df_eur[col] = pd.to_numeric(df_eur[col])
                df_eur = df_eur.rename(columns={'open': 'Open', 'high': 'High', 'low': 'Low', 'close': 'Close'})
        except Exception as e:
            logger.warning(f"Twelve Data failed: {e}")

    if df_eur.empty:
        df_eur = yf.Ticker("EURUSD=X").history(period="60d", interval="1h", timeout=5)
        df_eur.index = df_eur.index.tz_convert('UTC') if df_eur.index.tz else df_eur.index.tz_localize('UTC')

    if df_eur.empty:
        raise ValueError("Could not fetch EUR data")

    # Drop the current incomplete candle
    df_eur = df_eur.iloc[:-1].copy()

    # 2. Fetch DXY
    try:
        df_dxy = yf.Ticker("DX-Y.NYB").history(period="60d", interval="1h", timeout=5)
        df_dxy.index = df_dxy.index.tz_convert('UTC') if df_dxy.index.tz else df_dxy.index.tz_localize('UTC')
        df_dxy = df_dxy[['Close']].rename(columns={'Close': 'DXY_Close'})
        
        # Align and forward fill only 2 hours to prevent look-ahead
        df = df_eur.join(df_dxy, how='left').ffill(limit=2).dropna()
    except Exception:
        df = df_eur.copy()
        df['DXY_Close'] = df['Close'] # Fallback dummy

    return df

def fetch_yield_spread():
    """Fetches US 2Y Yield minus German 2Y Yield."""
    try:
        fred = Fred(api_key=FRED_API_KEY)
        us_2y = fred.get_series('DGS2').dropna().iloc[-1]
        de_2y = fred.get_series('IRLTLT01DEM156N').dropna().iloc[-1]
        return float(us_2y - de_2y)
    except Exception as e:
        logger.warning(f"Yield spread failed: {e}")
        return 0.0
