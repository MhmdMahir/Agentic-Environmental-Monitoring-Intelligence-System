"""Sanity checks run before a forecast hypothesis is shown (SOP Step 5). Pure pandas."""
import pandas as pd
from pydantic import BaseModel

MIN_DAYS = 14
ROWS_PER_HORIZON = 20
MAX_MISSING = 0.2
MIN_AUTOCORR = 0.3
MIN_FEATURE_CORR = 0.2


class CheckResult(BaseModel):
    ok: bool  # False only when there is too little history
    warnings: list[str]
    features: list[str]
    autocorr: float
    correlations: dict[str, float]
    max_horizon_rows: int
    days: float


def run_checks(g: pd.DataFrame, time_column: str, target: str, horizon_rows: int) -> CheckResult:
    y = g[target]
    present = int(y.notna().sum())
    span = g.loc[y.notna(), time_column]
    days = (span.max() - span.min()) / pd.Timedelta("1D") if present else 0
    ok = days >= MIN_DAYS and present >= ROWS_PER_HORIZON * horizon_rows

    warnings = []
    missing = y.isna().mean()
    if missing > MAX_MISSING:
        warnings.append(f"{round(missing * 100)}% of {target} readings are missing")
    autocorr = y.autocorr(horizon_rows)
    autocorr = 0.0 if pd.isna(autocorr) else float(autocorr)
    if autocorr < MIN_AUTOCORR:
        warnings.append(f"{target} barely repeats {horizon_rows} steps ahead; a shorter horizon may forecast better")

    others = [c for c in g.columns if c not in (time_column, target)]
    corr = {c: (0.0 if pd.isna(r := y.corr(g[c])) else round(float(r), 2)) for c in others}
    ranked = sorted(others, key=lambda c: -abs(corr[c]))
    features = [c for c in ranked if abs(corr[c]) >= MIN_FEATURE_CORR]
    if not features and ranked:  # vds.config needs at least one feature
        features = ranked[:1]
        warnings.append(f"No other measurement moves with {target}; using {ranked[0]} anyway")

    return CheckResult(ok=ok, warnings=warnings, features=features, autocorr=round(autocorr, 2),
                       correlations=corr, max_horizon_rows=present // ROWS_PER_HORIZON, days=float(days))
