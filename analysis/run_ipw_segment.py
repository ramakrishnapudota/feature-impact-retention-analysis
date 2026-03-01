"""
run_ipw_segment.py

Segment-level heterogeneous treatment effects using global IPW weights.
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
    bootstrap_ate_weights_fixed,
    weighted_mean,
)


def main():
    config = IPWConfig()

    print("Loading mart export...")
    df = load_mart_export(config.export_path)
    df_eligible = filter_eligible(df)

    print(f"Eligible users: {len(df_eligible):,}")
    print(f"Treatment prevalence: {df_eligible['exposed_flag'].mean():.4f}")

    # Build df_model with segment_raw retained for grouping
    df_model, X, y = prepare_design_matrix(
        df_eligible,
        keep_group_cols=["segment"]
    )

    # Fit propensity + weights (global)
    _, ps = fit_propensity_model(X, y, config)
    _, w = compute_ipw_weights(y, ps, epsilon=config.epsilon)

    df_model["ipw_weight"] = w

    seg_labels = df_model["segment_raw"].values

    rows = []
    B_SEG = 300
    rng = np.random.default_rng(config.random_state)

    for seg in sorted(np.unique(seg_labels)):
        seg_idx = np.where(seg_labels == seg)[0]
        t = (y.values[seg_idx] == 1)
        c = ~t

        n_t = int(t.sum())
        n_c = int(c.sum())

        if n_t < 50 or n_c < 200:
            rows.append({
                "segment": seg,
                "n_treated": n_t,
                "n_control": n_c,
                "ret_ate_pp": np.nan,
                "ret_ci_low_pp": np.nan,
                "ret_ci_high_pp": np.nan,
                "upg_ate_pp": np.nan,
                "upg_ci_low_pp": np.nan,
                "upg_ci_high_pp": np.nan,
                "notes": "insufficient sample"
            })
            continue

        # Point estimates (weights fixed)
        ret_t = weighted_mean(df_model["retained_30d"].values[seg_idx][t], w[seg_idx][t])
        ret_c = weighted_mean(df_model["retained_30d"].values[seg_idx][c], w[seg_idx][c])
        upg_t = weighted_mean(df_model["upgraded_30d"].values[seg_idx][t], w[seg_idx][t])
        upg_c = weighted_mean(df_model["upgraded_30d"].values[seg_idx][c], w[seg_idx][c])

        ret_ate = ret_t - ret_c
        upg_ate = upg_t - upg_c

        # Bootstrap within segment (weights fixed)
        idx = np.arange(len(seg_idx))

        ret_bs = np.empty(B_SEG)
        upg_bs = np.empty(B_SEG)

        y_seg = y.values[seg_idx]
        w_seg = w[seg_idx]
        ret_seg = df_model["retained_30d"].values[seg_idx]
        upg_seg = df_model["upgraded_30d"].values[seg_idx]

        for b in range(B_SEG):
            samp = rng.choice(idx, size=len(idx), replace=True)
            tt = (y_seg[samp] == 1)
            cc = ~tt
            if tt.sum() == 0 or cc.sum() == 0:
                ret_bs[b] = np.nan
                upg_bs[b] = np.nan
                continue

            ret_bs[b] = weighted_mean(ret_seg[samp][tt], w_seg[samp][tt]) - weighted_mean(ret_seg[samp][cc], w_seg[samp][cc])
            upg_bs[b] = weighted_mean(upg_seg[samp][tt], w_seg[samp][tt]) - weighted_mean(upg_seg[samp][cc], w_seg[samp][cc])

        ret_bs = ret_bs[~np.isnan(ret_bs)]
        upg_bs = upg_bs[~np.isnan(upg_bs)]

        ret_ci = np.quantile(ret_bs, [0.025, 0.975])
        upg_ci = np.quantile(upg_bs, [0.025, 0.975])

        rows.append({
            "segment": seg,
            "n_treated": n_t,
            "n_control": n_c,
            "ret_ate_pp": round(ret_ate * 100, 2),
            "ret_ci_low_pp": round(ret_ci[0] * 100, 2),
            "ret_ci_high_pp": round(ret_ci[1] * 100, 2),
            "upg_ate_pp": round(upg_ate * 100, 2),
            "upg_ci_low_pp": round(upg_ci[0] * 100, 2),
            "upg_ci_high_pp": round(upg_ci[1] * 100, 2),
            "notes": ""
        })

    out = pd.DataFrame(rows).sort_values("segment")

    print("\n--- Segment-level IPW ATE with 95% CIs (pp) ---")
    print(out.to_string(index=False))

    print("\nSegment IPW analysis complete.")


if __name__ == "__main__":
    main()
