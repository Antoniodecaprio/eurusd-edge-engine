import pandas as pd
import numpy as np
from arch import arch_model
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
import logging

logger = logging.getLogger(__name__)

def forecast_garch_volatility(returns, horizon=24):
    """Fits GARCH(1,1) and forecasts volatility."""
    try:
        scaled_returns = returns * 100 
        model = arch_model(scaled_returns, vol='Garch', p=1, q=1, rescale=False)
        res = model.fit(disp='off')
        forecasts = res.forecast(horizon=horizon)
        predicted_variance = forecasts.variance.iloc[-1].mean()
        return float(np.sqrt(predicted_variance) / 100)
    except Exception as e:
        logger.error(f"GARCH failed: {e}")
        return float(returns.std())

def generate_features(df, yield_spread):
    """Generates the specific factors for the model."""
    df['log_ret'] = np.log(df['Close'] / df['Close'].shift(1))
    df['dxy_ret'] = df['DXY_Close'].pct_change()
    
    # Factor 1: DXY Correlation
    df['dxy_corr'] = df['log_ret'].rolling(24).corr(df['dxy_ret'])
    
    # Factor 2: RSI
    delta = df['Close'].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = delta.clip(upper=0).abs().rolling(14).mean()
    df['rsi'] = 100 - (100 / (1 + (gain / loss)))
    
    # Factor 3: ATR
    high_low = df['High'] - df['Low']
    high_close = np.abs(df['High'] - df['Close'].shift())
    low_close = np.abs(df['Low'] - df['Close'].shift())
    df['atr'] = np.max(pd.concat([high_low, high_close, low_close], axis=1), axis=1).rolling(14).mean()
    
    # Factor 4: Yield Spread (Static from FRED)
    df['yield_spread'] = yield_spread
    
    # Target: Will price go UP in 24 hours?
    df['target'] = (df['Close'].shift(-24) > df['Close']).astype(int)
    
    features = ['dxy_corr', 'rsi', 'atr', 'yield_spread']
    return df, features

def train_and_predict(df, features):
    """Trains Logistic Regression and predicts."""
    df_clean = df.dropna(subset=features + ['target'])
    
    # Chronological Split (80% Train, 20% Test)
    split = int(len(df_clean) * 0.8)
    X_train, y_train = df_clean[features].iloc[:split], df_clean['target'].iloc[:split]
    X_test, y_test = df_clean[features].iloc[split:], df_clean['target'].iloc[split:]
    
    # Train Model (High regularization to prevent overfitting)
    model = LogisticRegression(C=0.1, class_weight='balanced', max_iter=500)
    model.fit(X_train, y_train)
    
    # Validation
    test_preds = model.predict_proba(X_test)[:, 1]
    brier = brier_score_loss(y_test, test_preds)
    baseline_brier = brier_score_loss(y_test, np.full(len(y_test), y_train.mean()))
    bss = 1 - (brier / baseline_brier) if baseline_brier > 0 else 0
    
    # Live Prediction
    X_live = df_clean[features].iloc[[-1]]
    prob_up = float(model.predict_proba(X_live)[0][1])
    
    return prob_up, bss, brier, baseline_brier
