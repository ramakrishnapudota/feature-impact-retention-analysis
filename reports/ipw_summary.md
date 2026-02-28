# Step 4 — Causal Impact Analysis (IPW)

**Date:** 2026-02-18  
**Method:** Logistic Regression + Stabilized Inverse Probability Weighting (IPW)  
**Population:** Eligible users with full 30-day window (N = 96,269)  
**Treatment:** Valid exposure to Smart Workflow Automation (exposed_flag = 1)

---

## Objective

Estimate the causal impact of exposure to **Smart Workflow Automation** on:

1. **30-day retention** (any qualifying active event in [anchor_date+1, anchor_date+30])  
2. **30-day upgrade** (plan increases in [anchor_date, anchor_date+30])

Adjust for selection bias from targeted rollout using propensity score weighting.

---

## Propensity Model Specification

**Model:** Logistic regression (sklearn), no tuning  
**Target:** exposed_flag

**Pre-treatment covariates:**
- Segment
- Country
- Acquisition channel
- Baseline plan (NULL plan_type imputed to 'Pro' per Step 2 assumption)
- **log(1 + event_count_7d_post_signup)**  
  - Defined as qualifying active events in [signup_date+1, signup_date+7]

**Rationale for behavioral proxy choice:**  
An initial proxy (`event_count_pre_anchor`) was found to be structurally zero for all controls, producing positivity violations (near-deterministic propensities). We replaced it with a universal, fixed post-signup activity proxy to restore common support.

---

## Diagnostics

### Propensity Overlap
- Observed common support between treated and control propensity distributions.
- Plot saved to: `reports/propensity_overlap.png`

### Weight Stability (Stabilized + Clipped)
- Mean weight: ~1.00  
- Max weight: 3.78  
Conclusion: weights are stable (no extreme tail amplification).

### Covariate Balance (SMD)
Mean |SMD| before weighting: **0.1055**  
Mean |SMD| after weighting: **0.0118**

Conclusion: weighting achieved near-perfect balance on observed covariates.

---

## Results (Eligible Users)

### 30-day Retention
- Raw lift (correlation): **+5.34 pp**
- IPW ATE: **+2.57 pp**
- 95% CI (bootstrap; weights fixed): **[+0.78, +4.19]**

Interpretation: A modest, statistically positive retention lift remains after adjustment for observable selection bias.

---

### 30-day Upgrade
- Raw delta (correlation): **-0.51 pp**
- IPW ATE: **-0.16 pp**
- 95% CI (bootstrap; weights fixed): **[-1.05, +0.93]**

Interpretation: No statistically significant upgrade impact within 30 days.

---

## Business Interpretation

Smart Workflow Automation appears to improve short-term retention, but does not drive measurable short-term expansion. The gap between raw (+5.34 pp) and adjusted (+2.57 pp) retention lift indicates substantial selection bias in the targeted rollout.

---

## Limitations

- Bootstrap CIs hold propensity model and weights fixed (does not re-fit model per resample)
- Observational adjustment cannot eliminate unobserved confounding
- Short window (30 days) may understate longer-term monetization impact

---

## Next Analyses (Robustness)

- 60-day retention sensitivity
- Segment-level heterogeneous effects (SMB / Mid-Market / Enterprise)
- Placebo exposure test (fake exposure date should show ~no lift)

