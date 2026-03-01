"""
run_ipw_global.py

Global IPW analysis (population-level effects).
"""

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd

from analysis.ipw_core import (
    IPWConfig,
    load_mart_export,
    filter_eligible,
    prepare_design_matrix,
    fit_propensity_model,
    compute_ipw_weights,
    ipw_ate,
    compute_smd_table,
    bootstrap_ate_weights_fixed,
)


def main():

    config = IPWConfig()

    print("Loading mart export...")
    df = load_mart_export(config.export_path)
    df_eligible = filter_eligible(df)

    print(f"Eligible users: {len(df_eligible):,}")
    print(f"Treatment prevalence: {df_eligible['exposed_flag'].mean():.4f}")

    # Design matrix
    df_model, X, y = prepare_design_matrix(
        df_eligible,
        keep_group_cols=None
    )

    # Fit propensity
    model, ps = fit_propensity_model(X, y, config)
    ps_clipped, w = compute_ipw_weights(y, ps, epsilon=config.epsilon)

    df_model["propensity_score"] = ps
    df_model["ipw_weight"] = w

    print("\nPropensity summary:")
    print(pd.Series(ps).describe().round(4))

    print("\nWeight summary:")
    print(pd.Series(w).describe().round(4))

    # Global ATE — Retention
    _, _, ate_ret = ipw_ate(
        y,
        df_model["retained_30d"],
        w
    )

    # Global ATE — Upgrade
    _, _, ate_upg = ipw_ate(
        y,
        df_model["upgraded_30d"],
        w
    )

    print("\n--- Global IPW ATE ---")
    print(f"Retention ATE (pp): {ate_ret * 100:.2f}")
    print(f"Upgrade ATE (pp):   {ate_upg * 100:.2f}")

    # Bootstrap CI (weights fixed)
    ci_low, ci_high = bootstrap_ate_weights_fixed(
        y,
        df_model["retained_30d"],
        w,
        ate_ret,
        random_state=config.random_state,
        B=500
    )

    print(f"Retention 95% CI (pp): [{ci_low * 100:.2f}, {ci_high * 100:.2f}]")

    # Balance diagnostics
    smd_df = compute_smd_table(df_model, X, y, w)
    print("\nMean |SMD| before:", smd_df["abs_smd_unweighted"].mean().round(4))
    print("Mean |SMD| after: ", smd_df["abs_smd_weighted"].mean().round(4))

    # Overlap plot
    plt.figure(figsize=(8, 5))
    sns.kdeplot(
        df_model.loc[y == 1, "propensity_score"],
        label="Treated",
        fill=True
    )
    sns.kdeplot(
        df_model.loc[y == 0, "propensity_score"],
        label="Control",
        fill=True
    )
    plt.title("Propensity Score Overlap — Global")
    plt.legend()
    plt.tight_layout()
    plt.savefig("reports/propensity_overlap_global.png", dpi=300)
    plt.close()

    print("\nSaved: reports/propensity_overlap_global.png")
    print("\nGlobal IPW analysis complete.")


if __name__ == "__main__":
    main()
