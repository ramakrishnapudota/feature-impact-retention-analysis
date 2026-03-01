# Smart Workflow Automation — Feature Impact & Retention Analysis (Summary)

**Project:** Feature Impact & Retention Analysis  
**Feature:** Smart Workflow Automation (premium)  
**Method:** Observational causal inference using propensity score weighting (IPW)  
**Data:** Synthetic B2B SaaS dataset with targeted rollout + selection bias (120k users; 1.5M events)  
**Primary window:** 30-day retention from anchor date (locked definitions)

---

## Business Questions

1) Does exposure improve 30-day retention?  
2) Does exposure increase upgrades within 30 days?  
3) Is observed lift causal vs selection bias?  
4) Which segments benefit most?  
5) Should rollout expand?

---

## Key Definitions (Locked)

- **Anchor date:** earliest valid exposure date; otherwise signup date  
- **Valid exposure:** exposure_date ≥ signup_date; exposure_date ≤ churn_date (if present); earliest valid exposure per user  
- **30-day retention:** any qualifying active event in [anchor_date+1, anchor_date+30]  
- **Upgrade:** plan rank increases (Free < Pro < Business < Enterprise) within [anchor_date, anchor_date+30]  
- **Right-censoring:** only users with full 30-day window included (eligible users: 96,269)

---

## Executive Takeaways

### Retention
- **Raw (eligible) retention lift:** +5.34 pp (correlation only; biased due to targeted rollout)
- **Selection-adjusted IPW estimate (final specification):** **+2.00 pp**
- **95% CI (bootstrap; weights fixed):** **[-0.05, +3.64]**

Interpretation: After adjusting for observed selection drivers, retention lift attenuates materially and becomes borderline in statistical confidence.

### Expansion (Upgrade)
- **IPW upgrade effect (final):** **-0.29 pp**
- No statistically meaningful upgrade impact detected within 30 days.

---

## Methods (What was done)

### Propensity Score Weighting (IPW)
- **Propensity model:** logistic regression (no tuning)
- **Covariates:**
  - Segment, country, acquisition channel, baseline plan
  - Early lifecycle engagement proxies:
    - log(1 + event_count_7d_post_signup)
    - log(1 + event_count_8_14_post_signup)

### Diagnostics
- **Common support / overlap:** validated via propensity overlap plot
- **Weight stability:** stabilized weights; no extreme tails in final model
- **Balance improvement (SMD):**
  - Mean |SMD| before: 0.1214
  - Mean |SMD| after:  0.0148

---

## Segment Heterogeneity (IPW + Bootstrap CIs)

**Retention ATE (pp, 95% CI):**
- **Enterprise:** +4.59  [1.63, 6.84]
- **Mid-Market:** +3.11 [0.25, 5.39]
- **SMB:** +1.70 [-0.89, 4.21]

Interpretation: retention impact is concentrated in larger accounts, consistent with automation value scaling with workflow complexity.

---

## Robustness / Falsification (Placebo Test)

**Improved placebo design:**
- Treated: placebo_anchor = exposure_date_clean − 14 days (clamped to signup_date if earlier)
- Control: placebo_anchor = signup_date + 14 days

**Result:**
- **Placebo retention ATE:** +4.50 pp (expected ≈ 0 under no residual confounding)

Interpretation: Non-zero placebo signal indicates remaining unobserved confounding (e.g., latent engagement trajectory, account readiness, admin behaviors). Therefore, IPW results should be treated as **selection-adjusted associations**, not definitive causal proof.

---

## Recommendation (Simulated)

- Rollout expansion is directionally supported for **Enterprise and Mid-Market**, where adjusted retention impact is strongest.
- Do not expect short-term upgrade lift; expansion case should focus on retention/stickiness.
- For a definitive causal decision, recommend an experiment or quasi-experiment (e.g., randomized rollout slice, geo/time-based holdout).

---

## Artifacts (Reproducible)

- Global IPW: `python -m analysis.run_ipw_global`
- Segment HTE: `python -m analysis.run_ipw_segment`
- Placebo test: `python -m analysis.run_placebo_test`
- Logs: `reports/impact_log.md`, `analysis/metrics_log.csv`
