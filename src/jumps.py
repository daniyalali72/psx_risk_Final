"""Corporate-action-like jump detection (shared by labels and features)."""
import pandas as pd
from config import CORPORATE_ACTION_THRESHOLD


def jump_mask(df_ticker: pd.DataFrame) -> pd.Series:
    """True on date d if |close_d/close_{d-1} - 1| > 10.1% (per ticker, ascending)."""
    ret = df_ticker["close"].pct_change()
    return (ret.abs() > CORPORATE_ACTION_THRESHOLD).fillna(False)
