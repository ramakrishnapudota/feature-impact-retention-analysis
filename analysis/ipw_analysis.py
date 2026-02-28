"""
STEP 4A — Propensity Modeling + IPW (Logistic Regression Only)

Objective:
Estimate exposure propensity using pre-treatment covariates
and prepare for inverse probability weighting (IPW).

Author: Product Analytics
Date: 2026-02-18
"""

import pandas as pd
import numpy as np
from pathlib import Path

# -------------------------------------------------------------------
# CONFIG
# -------------------------------------------------------------------

DATA_PATH = Path("data/exports/mart_user_feature_impact.csv")

RANDOM_STATE = 42

# -------------------------------------------------------------------
# LOAD DATA
# -------------------------------------------------------------------

print("Loading user-level mart export...")

df = pd.read_csv(DATA_PATH)

print(f"Total rows loaded: {len(df):,}")

# -------------------------------------------------------------------
# ENFORCE ELIGIBILITY (Right-Censoring Control)
# -------------------------------------------------------------------

df_eligible = df[df["eligible_30d_window"] == 1].copy()

# Keep full eligible population for reference
df_eligible_all = df_eligible.copy()

print(f"Eligible users (all; 30d complete window): {len(df_eligible_all):,}")

print(f"Eligible users (30d complete window): {len(df_eligible):,}")

# -------------------------------------------------------------------
# DEFINE TREATMENT + OUTCOMES
# -------------------------------------------------------------------

TREATMENT_COL = "exposed_flag"
OUTCOME_RETENTION = "retained_30d"
OUTCOME_UPGRADE = "upgraded_30d"

print("\nTreatment rate (eligible):")
print(df_eligible[TREATMENT_COL].mean().round(4))

print("\nRaw outcome means (eligible):")
print(
    df_eligible
    .groupby(TREATMENT_COL)[[OUTCOME_RETENTION, OUTCOME_UPGRADE]]
    .mean()
    .round(4)
)

# -------------------------------------------------------------------
# PRE-TREATMENT COVARIATES (FOR PROPENSITY MODEL)
# -------------------------------------------------------------------

COVARIATES = [
    "segment",
    "country",
    "acquisition_channel",
    "baseline_plan",
    "event_count_7d_post_signup"
]

print("\nCovariates defined:")
for c in COVARIATES:
    print(f" - {c}")

# -------------------------------------------------------------------
# BASIC SANITY CHECKS
# -------------------------------------------------------------------

print("\nNull check (eligible users):")
print(df_eligible[COVARIATES].isnull().mean().round(4))

print("\nPre-treatment engagement summary:")
print(df_eligible["event_count_7d_post_signup"].describe().round(2))

print("\nStep 4A.1 complete — ready for feature engineering.")
# -------------------------------------------------------------------
# FEATURE ENGINEERING
# -------------------------------------------------------------------

print("\nStarting feature engineering...")

# Log transform engagement (heavy-tailed)
df_eligible["log_event_count_7d_post_signup"] = np.log1p(
    df_eligible["event_count_7d_post_signup"]
)

# One-hot encode categorical covariates
categorical_cols = [
    "segment",
    "country",
    "acquisition_channel",
    "baseline_plan"
]

df_model = pd.get_dummies(
    df_eligible,
    columns=categorical_cols,
    drop_first=True
)

# Define modeling columns
feature_cols = [
    col for col in df_model.columns
    if (
        col.startswith("segment_") or
        col.startswith("country_") or
        col.startswith("acquisition_channel_") or
        col.startswith("baseline_plan_") or
        col == "log_event_count_7d_post_signup"
    )
]

X = df_model[feature_cols]
y = df_model[TREATMENT_COL]

print(f"\nModel matrix shape: {X.shape}")
print(f"Number of treated users: {y.sum():,}")
print(f"Treatment prevalence: {y.mean():.4f}")

print("\nFeature engineering complete — ready for logistic regression.")


# -------------------------------------------------------------------
# LOGISTIC REGRESSION — PROPENSITY MODEL
# -------------------------------------------------------------------

from sklearn.linear_model import LogisticRegression

print("\nFitting logistic regression for propensity scores...")

model = LogisticRegression(
    max_iter=1000,
    solver="lbfgs"
)

model.fit(X, y)

# Predicted probabilities
propensity_scores = model.predict_proba(X)[:, 1]

df_model["propensity_score"] = propensity_scores

print("\nPropensity score diagnostics:")
print(pd.Series(propensity_scores).describe().round(4))

print("\nPropensity score quantiles:")
print(pd.Series(propensity_scores).quantile(
    [0.001, 0.01, 0.05, 0.5, 0.95, 0.99, 0.999]
).round(4))

print("\nStep 4A.3 complete — propensity scores generated.")


# -------------------------------------------------------------------
# STABILIZED + CLIPPED IPW WEIGHTS
# -------------------------------------------------------------------

print("\nConstructing stabilized IPW weights...")

# Clip extreme propensities
epsilon = 0.001
df_model["propensity_clipped"] = df_model["propensity_score"].clip(
    lower=epsilon,
    upper=1 - epsilon
)

# Treatment prevalence
p_treated = y.mean()
p_control = 1 - p_treated

# Stabilized weights
df_model["ipw_weight"] = np.where(
    y == 1,
    p_treated / df_model["propensity_clipped"],
    p_control / (1 - df_model["propensity_clipped"])
)

print("\nIPW weight diagnostics:")
print(df_model["ipw_weight"].describe().round(4))

print("\nExtreme weight quantiles:")
print(
    df_model["ipw_weight"]
    .quantile([0.001, 0.01, 0.05, 0.5, 0.95, 0.99, 0.999])
    .round(4)
)

print("\nStep 4A.4 complete — weights constructed.")


# -------------------------------------------------------------------
# WEIGHTED AVERAGE TREATMENT EFFECT (IPW)
# -------------------------------------------------------------------

print("\nEstimating weighted treatment effects...")

def weighted_mean(series, weights):
    return np.sum(series * weights) / np.sum(weights)

treated = df_model[TREATMENT_COL] == 1
control = df_model[TREATMENT_COL] == 0

# Retention
ret_treated_w = weighted_mean(
    df_model.loc[treated, OUTCOME_RETENTION],
    df_model.loc[treated, "ipw_weight"]
)

ret_control_w = weighted_mean(
    df_model.loc[control, OUTCOME_RETENTION],
    df_model.loc[control, "ipw_weight"]
)

ate_retention = ret_treated_w - ret_control_w

# Upgrade
upg_treated_w = weighted_mean(
    df_model.loc[treated, OUTCOME_UPGRADE],
    df_model.loc[treated, "ipw_weight"]
)

upg_control_w = weighted_mean(
    df_model.loc[control, OUTCOME_UPGRADE],
    df_model.loc[control, "ipw_weight"]
)

ate_upgrade = upg_treated_w - upg_control_w

print("\n--- IPW Results (Eligible Users) ---")
print(f"Weighted Retention (Treated): {ret_treated_w:.4f}")
print(f"Weighted Retention (Control): {ret_control_w:.4f}")
print(f"IPW Retention Lift (pp): {ate_retention * 100:.2f}")

print(f"\nWeighted Upgrade (Treated): {upg_treated_w:.4f}")
print(f"Weighted Upgrade (Control): {upg_control_w:.4f}")
print(f"IPW Upgrade Lift (pp): {ate_upgrade * 100:.2f}")

print("\nStep 4A.5 complete — IPW ATE estimated.")


# -------------------------------------------------------------------
# BALANCE DIAGNOSTICS — STANDARDIZED MEAN DIFFERENCE (SMD)
# -------------------------------------------------------------------

print("\nComputing covariate balance diagnostics (SMD)...")

def standardized_mean_diff(x_treated, x_control):
    mean_t = np.mean(x_treated)
    mean_c = np.mean(x_control)
    var_t = np.var(x_treated, ddof=1)
    var_c = np.var(x_control, ddof=1)
    pooled_sd = np.sqrt((var_t + var_c) / 2)
    if pooled_sd == 0:
        return 0
    return (mean_t - mean_c) / pooled_sd


def weighted_mean_np(x, w):
    return np.sum(x * w) / np.sum(w)


def weighted_var_np(x, w):
    mean_w = weighted_mean_np(x, w)
    return np.sum(w * (x - mean_w) ** 2) / np.sum(w)


def standardized_mean_diff_weighted(x, treat_mask, weights):
    x_t = x[treat_mask]
    x_c = x[~treat_mask]
    w_t = weights[treat_mask]
    w_c = weights[~treat_mask]

    mean_t = weighted_mean_np(x_t, w_t)
    mean_c = weighted_mean_np(x_c, w_c)

    var_t = weighted_var_np(x_t, w_t)
    var_c = weighted_var_np(x_c, w_c)

    pooled_sd = np.sqrt((var_t + var_c) / 2)
    if pooled_sd == 0:
        return 0
    return (mean_t - mean_c) / pooled_sd


balance_results = []

treat_mask = df_model[TREATMENT_COL] == 1

for col in feature_cols:
    x = df_model[col].values

    smd_unweighted = standardized_mean_diff(
        x[treat_mask],
        x[~treat_mask]
    )

    smd_weighted = standardized_mean_diff_weighted(
        x,
        treat_mask.values,
        df_model["ipw_weight"].values
    )

    balance_results.append({
        "feature": col,
        "smd_unweighted": smd_unweighted,
        "smd_weighted": smd_weighted,
        "abs_smd_unweighted": abs(smd_unweighted),
        "abs_smd_weighted": abs(smd_weighted)
    })

balance_df = pd.DataFrame(balance_results)

print("\nTop 10 features by unweighted imbalance:")
print(
    balance_df
    .sort_values("abs_smd_unweighted", ascending=False)
    .head(10)
    .round(4)
)

print("\nTop 10 features by weighted imbalance:")
print(
    balance_df
    .sort_values("abs_smd_weighted", ascending=False)
    .head(10)
    .round(4)
)

print("\nMean |SMD| before weighting:",
      balance_df["abs_smd_unweighted"].mean().round(4))

print("Mean |SMD| after weighting:",
      balance_df["abs_smd_weighted"].mean().round(4))

print("\nStep 4A.6 complete — balance diagnostics computed.")


# -------------------------------------------------------------------
# BOOTSTRAP CONFIDENCE INTERVALS (WEIGHTS FIXED)
# -------------------------------------------------------------------

print("\nBootstrapping 95% CIs for IPW ATE (weights fixed)...")

rng = np.random.default_rng(RANDOM_STATE)
B = 500  # keep runtime reasonable on laptop

idx = np.arange(len(df_model))

ret_ates = np.empty(B)
upg_ates = np.empty(B)

y_treat = df_model[TREATMENT_COL].values
w = df_model["ipw_weight"].values
ret = df_model[OUTCOME_RETENTION].values
upg = df_model[OUTCOME_UPGRADE].values

def wmean(x, ww):
    return np.sum(x * ww) / np.sum(ww)

for b in range(B):
    samp = rng.choice(idx, size=len(idx), replace=True)

    t = y_treat[samp] == 1
    c = ~t

    # retention ATE
    ret_t = wmean(ret[samp][t], w[samp][t])
    ret_c = wmean(ret[samp][c], w[samp][c])
    ret_ates[b] = ret_t - ret_c

    # upgrade ATE
    upg_t = wmean(upg[samp][t], w[samp][t])
    upg_c = wmean(upg[samp][c], w[samp][c])
    upg_ates[b] = upg_t - upg_c

# 95% percentile intervals
ret_ci = np.quantile(ret_ates, [0.025, 0.975])
upg_ci = np.quantile(upg_ates, [0.025, 0.975])

print("\n--- Bootstrap 95% CIs (IPW ATE; weights fixed) ---")
print(f"Retention ATE (pp): {ate_retention * 100:.2f} | 95% CI: [{ret_ci[0]*100:.2f}, {ret_ci[1]*100:.2f}]")
print(f"Upgrade ATE (pp):   {ate_upgrade * 100:.2f} | 95% CI: [{upg_ci[0]*100:.2f}, {upg_ci[1]*100:.2f}]")

print("\nStep 4A.7 complete — bootstrap CIs computed.")


# -------------------------------------------------------------------
# PROPENSITY SCORE OVERLAP PLOT
# -------------------------------------------------------------------

import matplotlib.pyplot as plt
import seaborn as sns

print("\nGenerating propensity score overlap plot...")

plt.figure(figsize=(8, 5))

sns.kdeplot(
    df_model.loc[df_model[TREATMENT_COL] == 1, "propensity_clipped"],
    label="Treated",
    fill=True
)

sns.kdeplot(
    df_model.loc[df_model[TREATMENT_COL] == 0, "propensity_clipped"],
    label="Control",
    fill=True
)

plt.xlabel("Propensity Score (Clipped)")
plt.ylabel("Density")
plt.title("Propensity Score Overlap — Treated vs Control")
plt.legend()

plt.tight_layout()
plt.savefig("reports/propensity_overlap.png", dpi=300)
plt.close()

print("Saved: reports/propensity_overlap.png")
print("\nStep 4B.1 complete — overlap visualization generated.")

