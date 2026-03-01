"""
ipw_core.py

Shared functions for propensity score weighting (IPW) feature impact analysis.
Scope: Logistic regression propensity model; stabilized clipped weights; ATE; balance; bootstrap.

Owner: Product Analytics
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression


ACTIVE_EVENTS = ["login", "task_create", "comment", "invite_member", "automation_create"]


@dataclass
class IPWConfig:
    export_path: str = "data/exports/mart_user_feature_impact.csv"
    random_state: int = 42
    epsilon: float = 0.001
    max_iter: int = 1000
    solver: str = "lbfgs"


def load_mart_export(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    # Ensure required columns exist (lightweight guard; full QA in separate script)
    required = [
        "user_id", "eligible_30d_window", "exposed_flag",
        "retained_30d", "upgraded_30d",
        "segment", "country", "acquisition_channel", "baseline_plan",
        "event_count_7d_post_signup"
    ]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in export: {missing}")
    return df


def filter_eligible(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["eligible_30d_window"] == 1].copy()


def prepare_design_matrix(
    df_eligible: pd.DataFrame,
    treatment_col: str = "exposed_flag",
    behavior_cols: list[str] = ["event_count_7d_post_signup","event_count_8_14_post_signup"],
    keep_group_cols: Optional[List[str]] = None
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """
    Returns:
      df_model: dataframe aligned to X/y containing treatment/outcomes + optional group cols
      X: numeric design matrix
      y: treatment series
    """
    df = df_eligible.copy()

    # Behavioral proxies: log1p transforms
    log_cols = []
    for bc in behavior_cols:
        lc = f"log_{bc}"
        df[lc] = np.log1p(df[bc])
        log_cols.append(lc)

    categorical_cols = ["segment", "country", "acquisition_channel", "baseline_plan"]

    df_model = pd.get_dummies(
        df,
        columns=categorical_cols,
        drop_first=True
    )

    # Carry through grouping labels (raw)
    if keep_group_cols:
        for gc in keep_group_cols:
            df_model[f"{gc}_raw"] = df[gc].values

    # Build feature list
    feature_cols = [
        c for c in df_model.columns
        if (
            c.startswith("segment_")
            or c.startswith("country_")
            or c.startswith("acquisition_channel_")
            or c.startswith("baseline_plan_")
            or c in log_cols
        )
    ]

    # Enforce numeric-only
    feature_cols = [c for c in feature_cols if pd.api.types.is_numeric_dtype(df_model[c])]

    X = df_model[feature_cols].copy()
    y = df_model[treatment_col].astype(int)

    return df_model, X, y


def fit_propensity_model(
    X: pd.DataFrame,
    y: pd.Series,
    config: IPWConfig
) -> Tuple[LogisticRegression, np.ndarray]:
    model = LogisticRegression(
        max_iter=config.max_iter,
        solver=config.solver
    )
    model.fit(X, y)
    ps = model.predict_proba(X)[:, 1]
    return model, ps


def compute_ipw_weights(
    y: pd.Series,
    ps: np.ndarray,
    epsilon: float = 0.001
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Stabilized weights with clipping.
    Returns: (ps_clipped, ipw_weights)
    """
    ps_clipped = np.clip(ps, epsilon, 1 - epsilon)

    p_treated = float(np.mean(y))
    p_control = 1.0 - p_treated

    w = np.where(
        y.values == 1,
        p_treated / ps_clipped,
        p_control / (1.0 - ps_clipped)
    )

    return ps_clipped, w


def weighted_mean(x: np.ndarray, w: np.ndarray) -> float:
    return float(np.sum(x * w) / np.sum(w))


def ipw_ate(
    y: pd.Series,
    outcome: pd.Series,
    w: np.ndarray
) -> Tuple[float, float, float]:
    treated = (y.values == 1)
    control = ~treated

    m_t = weighted_mean(outcome.values[treated], w[treated])
    m_c = weighted_mean(outcome.values[control], w[control])
    ate = m_t - m_c
    return m_t, m_c, ate


def standardized_mean_diff(x_t: np.ndarray, x_c: np.ndarray) -> float:
    mean_t = np.mean(x_t)
    mean_c = np.mean(x_c)
    var_t = np.var(x_t, ddof=1)
    var_c = np.var(x_c, ddof=1)
    pooled_sd = np.sqrt((var_t + var_c) / 2.0)
    if pooled_sd == 0:
        return 0.0
    return float((mean_t - mean_c) / pooled_sd)


def weighted_var(x: np.ndarray, w: np.ndarray) -> float:
    m = weighted_mean(x, w)
    return float(np.sum(w * (x - m) ** 2) / np.sum(w))


def standardized_mean_diff_weighted(x: np.ndarray, treat_mask: np.ndarray, w: np.ndarray) -> float:
    x_t = x[treat_mask]
    x_c = x[~treat_mask]
    w_t = w[treat_mask]
    w_c = w[~treat_mask]

    mean_t = weighted_mean(x_t, w_t)
    mean_c = weighted_mean(x_c, w_c)

    var_t = weighted_var(x_t, w_t)
    var_c = weighted_var(x_c, w_c)

    pooled_sd = np.sqrt((var_t + var_c) / 2.0)
    if pooled_sd == 0:
        return 0.0
    return float((mean_t - mean_c) / pooled_sd)


def compute_smd_table(
    df_model: pd.DataFrame,
    X: pd.DataFrame,
    y: pd.Series,
    w: np.ndarray
) -> pd.DataFrame:
    treat_mask = (y.values == 1)

    rows = []
    for col in X.columns:
        x = X[col].values
        smd_u = standardized_mean_diff(x[treat_mask], x[~treat_mask])
        smd_w = standardized_mean_diff_weighted(x, treat_mask, w)
        rows.append({
            "feature": col,
            "smd_unweighted": smd_u,
            "smd_weighted": smd_w,
            "abs_smd_unweighted": abs(smd_u),
            "abs_smd_weighted": abs(smd_w)
        })

    return pd.DataFrame(rows)


def bootstrap_ate_weights_fixed(
    y: pd.Series,
    outcome: pd.Series,
    w: np.ndarray,
    ate_point: float,
    random_state: int = 42,
    B: int = 500
) -> Tuple[float, float]:
    rng = np.random.default_rng(random_state)
    idx = np.arange(len(y))

    ates = np.empty(B)
    yv = y.values
    ov = outcome.values

    for b in range(B):
        samp = rng.choice(idx, size=len(idx), replace=True)
        treated = (yv[samp] == 1)
        control = ~treated

        # Guard degenerate resample (rare)
        if treated.sum() == 0 or control.sum() == 0:
            ates[b] = np.nan
            continue

        m_t = weighted_mean(ov[samp][treated], w[samp][treated])
        m_c = weighted_mean(ov[samp][control], w[samp][control])
        ates[b] = m_t - m_c

    ates = ates[~np.isnan(ates)]
    ci = np.quantile(ates, [0.025, 0.975])
    return float(ci[0]), float(ci[1])
