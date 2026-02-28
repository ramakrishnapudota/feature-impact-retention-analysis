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
**Date:** 2026-02-27  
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

## Step 1 — Synthetic Data Generation + Load (placeholder)
**Date:** TBD  
**Goal:** Generate 100K+ users and 1M+ events with realistic messiness; load into Postgres.

### Planned QA Checks
- Row counts meet scale targets
- Expected missingness (plan_type ~2–3%)
- Duplicate exposure rate (~5%)
- Invalid exposure rates (pre-signup 1–2%, post-churn edge cases)
- Heavy-tail activity present (outliers)
- Recent signups excluded later by 30-day censoring rule

---

## Step 2 — SQL Cohorts + User-Level Mart (placeholder)
## Step 3 — Python QA Gate + IPW Estimation (placeholder)
## Step 4 — Robustness + Segments + Placebo (placeholder)

