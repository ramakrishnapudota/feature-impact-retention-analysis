# Data Validation Report — mart_user_feature_impact

**Generated:** 2026-02-28 00:12:19

## Summary Stats
- **rows:** 120,000
- **unique_users:** 120,000
- **exposed_rate:** 7.01%
- **eligible_rate:** 80.22%
- **adopt_rate:** 1.50%
- **retention_eligible:** 89.76%
- **upgrade_eligible:** 2.96%

## Checks
### Schema: required columns — PASS
All required columns present. Extra columns: None

### Uniqueness: user_id — PASS
120,000 rows; 120,000 unique users.

### Nulls: hard non-null fields — PASS
No nulls in hard-required fields.

### Nulls: soft fields — PASS
No unexpected nulls in covariates.

### Domain: binary flags — PASS
All binary flags are 0/1.

### Domain: segment — PASS
Segments present: ['Enterprise', 'Mid-Market', 'SMB']

### Domain: baseline_plan — PASS
Plans present: ['Business', 'Enterprise', 'Free', 'Pro']

### Logic: adopted implies exposed — PASS
No adopted users without exposure.

### Logic: upgraded_30d implies eligible window — PASS
No upgrades among ineligible users.

### Logic: retention for ineligible users — WARN
23731 ineligible users have retained_30d populated. Not used in analysis (we filter eligible_30d_window=1).

### Distributions (informational) — PASS
- exposed_flag rate: 7.01%
- eligible_30d_window rate: 80.22%
- adopted rate (overall): 1.50%
- retained_30d rate (eligible only): 89.76%
- upgraded_30d rate (eligible only): 2.96%
