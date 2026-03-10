# Feature Impact & Retention Analysis  
**Observational Causal Inference in a Simulated B2B SaaS Environment**

Author: Spartan  
Tech Stack: PostgreSQL · Python · pandas · numpy · scikit-learn · matplotlib  
Environment: MacBook Air · VS Code · Local PostgreSQL (Homebrew)

---

## Problem Statement

This project evaluates whether a newly launched premium feature — **Smart Workflow Automation** — causally improves short-term user retention and upgrades in a B2B SaaS product.

Because the feature rollout was **targeted toward high-engagement accounts**, naive comparisons between exposed and non-exposed users are biased. The objective of this project is to:

- Construct clean production-style cohorts in SQL  
- Quantify raw feature impact  
- Correct for selection bias using propensity score weighting  
- Diagnose model validity (overlap + balance)  
- Estimate heterogeneous treatment effects  
- Perform falsification testing  
- Deliver an executive-ready recommendation  

This is not a churn prediction project. The goal is structured causal reasoning in an observational setting.

---

## Business Context (Simulated)

Company: B2B workflow / collaboration SaaS  
Plans: Free · Pro · Business · Enterprise  
Feature: Smart Workflow Automation  
Rollout: Targeted toward high-engagement and high-value accounts  

### Leadership Questions

1. Does exposure increase 30-day retention?  
2. Does it increase upgrades within 30 days?  
3. Is the observed lift causal or driven by targeting bias?  
4. Which segments benefit most?  
5. Should rollout expand?

---

## Dataset

Synthetic dataset designed to mimic real SaaS data conditions:

- 120,000 users  
- 1.5M+ event records  
- 9,792 exposure records  
- Staggered rollout  
- Engagement-driven exposure probability  
- Heavy-tailed activity distribution  
- Injected data imperfections:
  - Duplicate exposures  
  - Invalid exposure timing  
  - Missing plan types  
  - Right-censoring effects  

All transformations and metrics are reproducible.

---

## Workflow Overview

1. Synthetic data generation  
2. SQL exposure validation and cohort construction  
3. User-level analysis mart creation  
4. QA validation of schema and logic  
5. Raw effect estimation  
6. Propensity score modeling (logistic regression)  
7. Inverse probability weighting (IPW)  
8. Balance diagnostics (SMD)  
9. Bootstrap confidence intervals  
10. Segment-level heterogeneous effects  
11. Placebo falsification test  
12. Executive interpretation  

---

## Data Engineering (SQL Layer)

All cohort logic implemented in PostgreSQL.

### Exposure Validity

- exposure_date ≥ signup_date  
- exposure_date ≤ churn_date (if churn exists)  
- Deduplicated to earliest valid exposure per user  

### Anchor Date

- Exposed users: anchor_date = exposure_date_clean  
- Non-exposed users: anchor_date = signup_date  

### Right-Censoring

Only users with a full 30-day observation window retained.  
Eligible users: 96,269

### Outcome Definitions

**30-day Retention**  
Qualifying active event in [anchor_date + 1, anchor_date + 30]

**30-day Upgrade**  
Plan rank increase within [anchor_date, anchor_date + 30]

A clean one-row-per-user mart was constructed for modeling.

---

## Raw Signal (Before Adjustment)

Among eligible users:

- Raw 30-day retention lift: **+5.34 percentage points**
- Raw 30-day upgrade delta: **-0.51 percentage points**

Because rollout was engagement-targeted, these estimates are biased.

---

## Causal Adjustment Strategy

To correct for selection bias:

- Logistic regression propensity modeling  
- Stabilized inverse probability weighting (IPW)  
- Covariates:
  - Segment  
  - Country  
  - Acquisition channel  
  - Baseline plan  
  - Early lifecycle engagement:
    - log(1 + event_count_7d_post_signup)
    - log(1 + event_count_8_14_post_signup)

### Balance Diagnostics

Mean absolute standardized mean difference (SMD):

- Before weighting: 0.1214  
- After weighting:  0.0148  

Indicates near-perfect balance on observed covariates.

---

## Results

### Raw vs Adjusted Retention Lift

The naive retention lift attenuates materially after bias correction.

![Raw vs IPW Retention Lift](reports/retention_raw_vs_ipw.png)

- Raw lift: +5.34 pp  
- IPW-adjusted lift: +2.00 pp  
- 95% CI: [-0.05, +3.64]  

Interpretation:  
Selection bias accounted for a meaningful portion of the naive effect.

---

### Segment-Level Retention Impact

Retention impact varies by customer segment.

![Segment HTE](reports/segment_retention_hte.png)

Retention lift (IPW-adjusted):

- Enterprise: +4.59 pp [1.63, 6.84]  
- Mid-Market: +3.11 pp [0.25, 5.39]  
- SMB: +1.70 pp [-0.89, 4.21]  

Impact is concentrated in larger organizations.

---

### Propensity Score Overlap

Common support was validated before interpreting IPW results.

![Propensity Overlap](reports/propensity_overlap_global.png)

- No mass at 0 or 1  
- Stable weight distribution  
- Strong overlap  

Supports the technical validity of the weighting approach.

---

## Falsification (Placebo Test)

Improved placebo design:

- Treated users: pseudo-anchor = exposure_date − 14 days  
- Controls: pseudo-anchor = signup_date + 14 days  

Placebo retention ATE:
+4.50 percentage points

Interpretation:  
Non-zero placebo signal indicates residual unobserved confounding.  
Results represent **selection-adjusted associations**, not definitive causal proof.

---

## Executive Interpretation

- Smart Workflow Automation is directionally associated with improved short-term retention.
- Effect attenuates after bias correction.
- Impact strongest in Enterprise and Mid-Market segments.
- No short-term upgrade impact detected.
- Observational evidence should be validated experimentally before irreversible rollout decisions.

---

## Repository Structure

feature_impact_retention/

sql/  
- ddl/  
- marts/  
- indexes/  

analysis/  
- ipw_core.py  
- run_ipw_global.py  
- run_ipw_segment.py  
- run_placebo_test.py  
- make_summary_plots.py  

data/  
- raw/  
- exports/  

reports/  
- impact_log.md  
- causal_analysis_summary.md  
- summary plots  

README.md  

---

## Reproducibility

To reproduce:

1. Start local PostgreSQL  
2. Execute SQL DDL and mart scripts  
3. Export user-level mart  
4. Run:

python -m analysis.run_ipw_global  
python -m analysis.run_ipw_segment  
python -m analysis.run_placebo_test  
python analysis/make_summary_plots.py  

All outputs are deterministic given the synthetic dataset.

---

## Skills Demonstrated

SQL  
- Cohort construction  
- Exposure validation  
- Deduplication  
- Right-censoring logic  
- User-level mart engineering  

Python  
- Logistic regression  
- Propensity score weighting  
- Covariate balance diagnostics  
- Bootstrap confidence intervals  
- Heterogeneous treatment effects  
- Falsification testing  
- Modular analytics pipeline design  

Analytical  
- Selection bias correction  
- Causal inference reasoning  
- Responsible interpretation of uncertainty  
- Executive-ready documentation  

---

## Production Next Steps

- Randomized holdout experiment  
- 60/90-day retention analysis  
- Time-based rollout validation  
- Doubly robust estimation  
- Ongoing monitoring of causal drift  

---