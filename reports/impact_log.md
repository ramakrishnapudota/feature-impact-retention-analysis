# Feature Impact & Retention Analysis — Impact Log
**Style:** Internal Product Analytics log (auditable, step-based)  
**Project:** Smart Workflow Automation — Retention + Expansion Evaluation  
**Owner:** spartan  
**Repo:** feature_impact_retention  

---

## How to use this log
Each step should capture:
- What changed (data, logic, definitions)
- Row counts + deltas
- QA outcomes (passes/failures)
- Runtime notes (SQL/Python)
- Key topline metrics (raw + IPW where applicable)
- Risks, limitations, and next decisions

---

## Step 0 — Environment + Repo + Postgres + Empty Tables
**Date:** 2026-02-10  
**Goal:** Establish local dev environment and create empty raw tables.

### Completed
- PostgreSQL running locally (Homebrew service)
- DB created: `feature_impact_retention`
- Role/user confirmed: `fir_pa`
- Tables created via `sql/ddl/001_create_raw_tables.sql`
  - `users`
  - `feature_exposure`
  - `events`
  - `subscriptions`
- Tracking artifacts initialized
  - `analysis/metrics_log.csv` (header)
  - `reports/impact_log.md` (this file)

### Validation / Proof
- `psql -U fir_pa -d feature_impact_retention -h localhost -c "\dt"` returned 4 tables

### Notes / Risks
- Index creation deferred until after bulk load (Step 1/2) to reduce ingest time
- Mac setup risks: PATH issues, Homebrew service state, Postgres auth/host mismatch
- Python: pinned via local venv (Python 3.11.x)

### Outcome
- ✅ Step 0 complete: infrastructure is ready for synthetic data generation + load

---

## Step 2 — SQL Cohorts + User-Level Mart (placeholder)
## Step 3 — Python QA Gate + IPW Estimation (placeholder)
## Step 4 — Robustness + Segments + Placebo (placeholder)

---

## Step 1 — Synthetic Data Generation + Load
**Date:** 2026-02-12  
**Goal:** Generate realistic, biased SaaS dataset with structured messiness and load into Postgres.

### Data Generation Summary
- Users: 120,000
- Events: 1,501,924
- Exposure rows: 9,792
- Exposed users: 8,886
- Signup window: 180 days
- as_of_date (locked definition via max event timestamp): 2026-02-27

### Injected Data Realities
- Missing plan_type: 2.48%
- Duplicate exposure users: 5.04%
- Exposure before signup: 1.49%
- Staggered rollout (time-varying exposure probability)
- Engagement-driven exposure targeting
- Engagement-driven adoption probability
- Upgrade probability boosted by exposure + adoption
- Heavy-tail activity distribution (lognormal engagement)

### Critical Bug Discovered & Fixed
Issue:
- Future-dated events beyond as_of_date due to forced adoption event window.

Resolution:
- Capped exposure_date at as_of_date.
- Capped forced adoption event timestamp at as_of_date 23:59:59.
- Regenerated dataset and reloaded.
- Verified max(event_timestamp)::date = 2026-02-27.

### Validation
- All tables successfully reloaded via COPY.
- Foreign key integrity maintained.
- Counts consistent between CSV and Postgres.

### Risks / Notes
- Exposure probability is moderately low (~7.4% of users exposed); will validate treatment balance in Step 2.
- Right-censoring exclusion expected ~15% (to validate during cohort construction).
- True causal lift embedded (~3–6pp retention); IPW should partially attenuate raw lift.

### Outcome
- ✅ Step 1 complete.
- Dataset ready for SQL cleaning + cohort construction.


---

## Step 2 — SQL Cleaning + Cohort Construction + User-Level Mart
**Date:** 2026-02-15  
**Goal:** Implement locked exposure validity + anchor-date logic; construct 30-day outcomes and a one-row-per-user analysis mart.

### Key Transformations (SQL)
- Built `v_feature_exposure_clean`:
  - Invalid exposures removed:
    - exposure_date < signup_date
    - exposure_date > churn_date (if churn exists)
  - Deduplicated to earliest valid exposure per user (guaranteed 1 row/user using DISTINCT ON)
- Built `v_user_anchor`:
  - anchor_date = earliest valid exposure_date else signup_date
  - as_of_date derived from events (max event_timestamp)::date = 2026-02-27
  - eligible_30d_window enforced (anchor_date <= as_of_date - 30 days)
- Built outcome flags:
  - `v_retention_30d` (qualifying event in [anchor_date+1, anchor_date+30])
  - `v_adoption` (automation_create in [exposure_date_clean, exposure_date_clean+14])
  - `v_upgrade_30d` (upgrade_date in [anchor_date, anchor_date+30] AND plan increases)
- Built final mart:
  - `mart_user_feature_impact` (120,000 rows; 1 row/user)
  - Included behavioral covariate: `event_count_pre_anchor` (pre-treatment activity proxy)

### Row Counts / Cleaning Deltas
- users_total: 120,000
- exposure_rows_raw: 9,792
- exposure_rows_invalid: 605 (6.18% of exposure rows invalid)
- exposed_users_raw: 8,886
- exposed_users_clean (earliest valid): 8,409
- eligible_30d_window users: 96,269
- excluded_incomplete_window_pct: 19.78%

### Quick Signal Check (Correlation, not causal)
Eligible users only:
- Retention (30d):
  - Not exposed: 89.64%
  - Exposed: 94.98%
  - Raw lift: +5.34 pp
- Upgrade (30d):
  - Not exposed: 2.97%
  - Exposed: 2.46%
  - Raw delta: -0.51 pp

### Performance / Engineering Notes
- Rewrote retention logic from correlated EXISTS to set-based aggregation to avoid repeated scans on ~1.5M events.

### Risks / Notes
- Upgrade baseline plan inferred from signup plan (plan_type) with NULL treated as 'Pro'; limitations to be documented.
- Exposure targeting produces strong selection bias by design; Step 4 IPW should reduce imbalance and adjust lift estimates.

### Outcome
- ✅ Step 2 complete.
- Mart is ready for Python QA gate + IPW analysis.


---

## STEP 3 — Python QA Gate + Raw Effect Summary  
**Date:** 2026-02-17  
**Owner:** Product Analytics  

### Objective
Validate SQL mart integrity prior to causal modeling and quantify raw (unadjusted) exposure effects.

### Work Completed

**1. Export**
- Exported `mart_user_feature_impact` to:
  - `data/exports/mart_user_feature_impact.csv`
- File size: ~7.4MB  
- Rows: 120,000 users (1 per user)

**2. Python QA Gate**
- Implemented: `analysis/data_validation.py`
- Output: `reports/data_validation_report.md`
- Validations:
  - Schema integrity
  - 1 row per user constraint
  - Null audits
  - Flag domain checks (0/1 enforcement)
  - Anchor date logic sanity
  - Distribution summaries

**Issue Identified**
- `retained_30d` was NULL for ineligible users  
- Root cause: left join behavior in mart

**Fix Applied**
- Updated mart to `COALESCE(retained_30d, 0)`
- Re-exported mart
- QA re-run → PASS

**QA Status:** ✅ Passed

---

### Raw Effect Snapshot (Eligible Users Only)

- Eligible Users (full 30-day window): 96,269
- Raw Retention (Not Exposed): 89.64%
- Raw Retention (Exposed): 94.98%
- Raw Retention Lift: **+5.34 pp**

- Raw Upgrade Delta: **-0.51 pp**

### Segment-Level Raw Retention Lift (pp)
- SMB: +5.46
- Mid-Market: +4.88
- Enterprise: +5.30

---

### Interpretation (Pre-Causal Adjustment)

Observed lift likely inflated due to:
- Targeted rollout (power users overrepresented)
- Higher baseline engagement in exposed cohort

Causal inference required before rollout recommendation.


---

## Step 4 — Causal Adjustment (IPW) + Overlap Restoration
**Date:** 2026-02-18  
**Goal:** Estimate causal impact of Smart Workflow Automation using propensity score weighting.

### Initial Issue Identified
- Original behavioral proxy (`event_count_pre_anchor`) produced structural zeros for all controls.
- Resulted in positivity violation (near-deterministic propensities).
- IPW estimates unstable and not causally defensible.

### Resolution
- Introduced universal pre-treatment behavioral proxy:
  - `event_count_7d_post_signup`
  - Defined as qualifying active events in [signup_date+1, signup_date+7]
- Rebuilt mart and re-exported dataset.
- Refit logistic regression propensity model.

### Diagnostics (Eligible Users: 96,269)

**Propensity overlap:** Restored; no mass at 0/1  
**Weight stability:** Mean ≈ 1.00; max = 3.78  
**Balance improvement:**  
- Mean |SMD| before: 0.1055  
- Mean |SMD| after:  0.0118  

### Final IPW Results

30-day Retention:
- Raw lift: +5.34 pp
- IPW ATE: +2.57 pp
- 95% CI: [0.78, 4.19]

30-day Upgrade:
- Raw delta: -0.51 pp
- IPW ATE: -0.16 pp
- 95% CI: [-1.05, 0.93]

### Interpretation

After adjusting for observable selection bias, Smart Workflow Automation shows a modest but statistically positive short-term retention lift. No measurable short-term expansion impact detected.

### Status
- Causal adjustment complete
- Diagnostics validated
- Ready for robustness testing (Step 5)


---

## Step 5 — Robustness & Falsification Checks
**Date:** 2026-02-19  
**Goal:** Stress-test causal claims via additional behavioral controls and placebo testing.

### Added Controls
- Introduced second early behavioral proxy:
  - `event_count_8_14_post_signup`
- Updated propensity model to include:
  - log(event_count_7d_post_signup)
  - log(event_count_8_14_post_signup)

### Updated Global IPW Results

30-day Retention:
- IPW ATE: +2.00 pp
- 95% CI: [-0.05, 3.64]
- Effect attenuated relative to earlier specification

30-day Upgrade:
- IPW ATE: -0.29 pp
- Not statistically significant

Balance:
- Mean |SMD| improved from 0.1214 → 0.0148 (excellent covariate balance)

---

### Segment-Level Effects (IPW + Bootstrap)

Retention Lift (pp, 95% CI):

- Enterprise: +4.59 [1.63, 6.84]
- Mid-Market: +3.11 [0.25, 5.39]
- SMB: +1.70 [-0.89, 4.21]

Retention impact appears concentrated in larger accounts.

---

### Placebo Exposure Test (Improved Design)

Design:
- Treated users: placebo_anchor = exposure_date_clean − 14 days
- Controls: placebo_anchor = signup_date + 14 days

Result:
- Placebo Retention ATE: +4.50 pp

Interpretation:
- Non-zero placebo effect indicates residual confounding remains.
- Early engagement trajectory differences not fully captured by observed covariates.
- Observational IPW results should be interpreted as selection-adjusted associations, not definitive causal proof.

---

### Conclusion

Evidence suggests Smart Workflow Automation is associated with improved short-term retention, particularly in Enterprise and Mid-Market segments.

However, falsification testing indicates remaining unobserved confounding. Results are directionally informative but not sufficient for irreversible rollout decisions without experimental validation.

