"""Fixed project configuration settings for PSX Risk Prediction."""

HORIZON_SESSIONS: int = 5
LOW_RISK_THRESHOLD_PCT: float = 2.0
HIGH_RISK_THRESHOLD_PCT: float = 5.0
RANDOM_SEED: int = 42
CORPORATE_ACTION_THRESHOLD: float = 0.101  # 10.1%
SPLIT_FRACTIONS: tuple[float, float, float] = (0.70, 0.15, 0.15)
