"""
run_placebo_test.py

Improved placebo exposure falsification test.

Design:
- Treated users: placebo_anchor = exposure_date_clean - 14 days
  (clamped to signup_date if earlier)
- Control users: placebo_anchor = signup_date + 14 days

Outcome: placebo_retained_30d in [placebo_anchor+1, placebo_anchor+30]
"""

import numpy as np
import pandas as pd

from analysis.ipw_core import (
    IPWConfig,
    load_mart_export,
    filter_eligible,
    prepare_design_matrix,
    fit_propensity_model,
    compute_ipw_weights,
    ipw_ate,
    ACTIVE_EVENTS,
)


def main():
    config = IPWConfig()

    print("Loading mart export...")
    df = load_mart_export(config.export_path)
    df_eligible = filter_eligible(df).copy()

    print(f"Eligible users: {len(df_eligible):,}")
    print(f"Treatment prevalence: {df_eligible['exposed_flag'].mean():.4f}")

    # Fit propensity + weights (same as global)
    df_model, X, y = prepare_design_matrix(df_eligible)
    _, ps = fit_propensity_model(X, y, config)
    _, w = compute_ipw_weights(y, ps, epsilon=config.epsilon)

    # Convert dates
    df_eligible["signup_date"] = pd.to_datetime(df_eligible["signup_date"])
    df_eligible["exposure_date_clean"] = pd.to_datetime(
        df_eligible["exposure_date_clean"], errors="coerce"
    )

    # Control anchor: signup + 14 days
    control_anchor = df_eligible["signup_date"] + pd.Timedelta(days=14)

    # Treated anchor: exposure - 14 days
    treated_anchor_raw = df_eligible["exposure_date_clean"] - pd.Timedelta(days=14)

    # Clamp treated anchor to signup_date if it falls before signup
    treated_anchor = treated_anchor_raw.where(
        treated_anchor_raw >= df_eligible["signup_date"],
        df_eligible["signup_date"]
    )

    df_eligible["placebo_anchor"] = np.where(
        df_eligible["exposed_flag"] == 1,
        treated_anchor,
        control_anchor
    )
    df_eligible["placebo_anchor"] = pd.to_datetime(df_eligible["placebo_anchor"])

    clamped = ((df_eligible["exposed_flag"] == 1) &
               (treated_anchor_raw < df_eligible["signup_date"])).sum()

    print(f"Treated placebo anchors clamped to signup_date: {int(clamped):,}")

    # Build placebo window
    df_eligible["placebo_start"] = (
        df_eligible["placebo_anchor"] + pd.Timedelta(days=1)
    ).dt.normalize()

    df_eligible["placebo_end"] = (
        df_eligible["placebo_anchor"] + pd.Timedelta(days=30)
    ).dt.normalize()

    print("Loading events for placebo retention computation...")
    events = pd.read_csv("data/raw/events.csv", parse_dates=["event_timestamp"])

    events = events[events["event_type"].isin(ACTIVE_EVENTS)].copy()
    events["event_date"] = events["event_timestamp"].dt.normalize()

    # Merge events with placebo windows
    merged = events.merge(
        df_eligible[["user_id", "placebo_start", "placebo_end"]],
        on="user_id",
        how="inner"
    )

    in_window = (
        (merged["event_date"] >= merged["placebo_start"]) &
        (merged["event_date"] <= merged["placebo_end"])
    )

    merged = merged.loc[in_window, ["user_id"]].drop_duplicates()

    df_eligible["placebo_retained_30d"] = (
        df_eligible["user_id"].isin(merged["user_id"])
    ).astype(int)

    # Align with df_model
    placebo_outcome = df_eligible["placebo_retained_30d"].reset_index(drop=True)
    df_model["placebo_retained_30d"] = placebo_outcome.values

    # Estimate placebo ATE
    _, _, placebo_ate = ipw_ate(y, df_model["placebo_retained_30d"], w)

    print("\n--- Improved Placebo IPW Result ---")
    print(f"Placebo Retention ATE (pp): {placebo_ate * 100:.2f}")
    print("\nExpected: approximately 0 pp if model is well specified.")
    print("\nImproved placebo test complete.")


if __name__ == "__main__":
    main()
