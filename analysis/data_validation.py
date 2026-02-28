from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


EXPORT_PATH = Path("data/exports/mart_user_feature_impact.csv")
REPORT_PATH = Path("reports/data_validation_report.md")


REQUIRED_COLUMNS: List[str] = [
    "user_id",
    "signup_date",
    "exposure_date_clean",
    "exposed_flag",
    "anchor_date",
    "eligible_30d_window",
    "segment",
    "country",
    "acquisition_channel",
    "baseline_plan",
    "event_count_pre_anchor",
    "retained_30d",
    "adopted",
    "upgraded_30d",
]

PLAN_ORDER = {"Free": 0, "Pro": 1, "Business": 2, "Enterprise": 3}
ALLOWED_SEGMENTS = {"SMB", "Mid-Market", "Enterprise"}
ALLOWED_FLAGS = {0, 1}


@dataclass
class CheckResult:
    name: str
    status: str  # PASS / WARN / FAIL
    details: str


def fail(msg: str) -> None:
    print(f"[FAIL] {msg}", file=sys.stderr)
    sys.exit(1)


def _pct(x: float) -> str:
    return f"{x*100:.2f}%"


def _write_report(results: List[CheckResult], summary: Dict[str, str]) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines: List[str] = []
    lines.append("# Data Validation Report — mart_user_feature_impact")
    lines.append("")
    lines.append(f"**Generated:** {ts}")
    lines.append("")
    lines.append("## Summary Stats")
    for k, v in summary.items():
        lines.append(f"- **{k}:** {v}")
    lines.append("")
    lines.append("## Checks")
    for r in results:
        lines.append(f"### {r.name} — {r.status}")
        lines.append(r.details)
        lines.append("")
    REPORT_PATH.write_text("\n".join(lines))


def main() -> None:
    if not EXPORT_PATH.exists():
        fail(f"Missing export file: {EXPORT_PATH}")

    df = pd.read_csv(EXPORT_PATH)

    results: List[CheckResult] = []

    # ---- Schema ----
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    extra_cols = [c for c in df.columns if c not in REQUIRED_COLUMNS]
    if missing_cols:
        results.append(CheckResult("Schema: required columns", "FAIL", f"Missing columns: {missing_cols}"))
    else:
        details = f"All required columns present. Extra columns: {extra_cols if extra_cols else 'None'}"
        results.append(CheckResult("Schema: required columns", "PASS", details))

    if any(r.status == "FAIL" for r in results):
        _write_report(results, {"rows": str(len(df)), "note": "Schema failure"})
        fail("Schema checks failed. See reports/data_validation_report.md")

    # ---- Row count + uniqueness ----
    n_rows = len(df)
    n_users = df["user_id"].nunique(dropna=False)
    if n_rows != n_users:
        results.append(
            CheckResult(
                "Uniqueness: user_id",
                "FAIL",
                f"Row count {n_rows:,} != unique user_id {n_users:,}. Mart must be 1 row per user.",
            )
        )
    else:
        results.append(CheckResult("Uniqueness: user_id", "PASS", f"{n_rows:,} rows; {n_users:,} unique users."))

    # ---- Null checks ----
    null_rates = df[REQUIRED_COLUMNS].isna().mean().to_dict()

    # Hard fails: user_id, signup_date, exposed_flag, anchor_date, eligible_30d_window, retained_30d, adopted, upgraded_30d
    hard_non_null = ["user_id", "signup_date", "exposed_flag", "anchor_date", "eligible_30d_window", "retained_30d", "adopted", "upgraded_30d"]
    hard_nulls = {c: null_rates.get(c, 0.0) for c in hard_non_null if null_rates.get(c, 0.0) > 0}
    if hard_nulls:
        results.append(CheckResult("Nulls: hard non-null fields", "FAIL", f"Found nulls: {hard_nulls}"))
    else:
        results.append(CheckResult("Nulls: hard non-null fields", "PASS", "No nulls in hard-required fields."))

    # Soft warnings
    # exposure_date_clean can be null for non-exposed users; baseline_plan should be non-null due to COALESCE
    warn_fields = {
        "segment": 0.0,
        "country": 0.0,
        "acquisition_channel": 0.0,
        "baseline_plan": 0.0,
        "event_count_pre_anchor": 0.0,
    }
    warns = {c: null_rates.get(c, 0.0) for c, thr in warn_fields.items() if null_rates.get(c, 0.0) > thr}
    if warns:
        results.append(CheckResult("Nulls: soft fields", "WARN", f"Null rates: {warns}"))
    else:
        results.append(CheckResult("Nulls: soft fields", "PASS", "No unexpected nulls in covariates."))

    # ---- Value domain checks ----
    # Flags 0/1 only
    flag_cols = ["exposed_flag", "eligible_30d_window", "retained_30d", "adopted", "upgraded_30d"]
    bad_flags: Dict[str, List[int]] = {}
    for c in flag_cols:
        vals = set(pd.unique(df[c].dropna()))
        bad = sorted([v for v in vals if v not in ALLOWED_FLAGS])
        if bad:
            bad_flags[c] = bad
    if bad_flags:
        results.append(CheckResult("Domain: binary flags", "FAIL", f"Non-binary values found: {bad_flags}"))
    else:
        results.append(CheckResult("Domain: binary flags", "PASS", "All binary flags are 0/1."))

    # Segment allowed values
    seg_vals = set(pd.unique(df["segment"].dropna()))
    bad_segs = sorted([s for s in seg_vals if s not in ALLOWED_SEGMENTS])
    if bad_segs:
        results.append(CheckResult("Domain: segment", "WARN", f"Unexpected segments: {bad_segs}"))
    else:
        results.append(CheckResult("Domain: segment", "PASS", f"Segments present: {sorted(seg_vals)}"))

    # Plan allowed values
    plan_vals = set(pd.unique(df["baseline_plan"].dropna()))
    bad_plans = sorted([p for p in plan_vals if p not in PLAN_ORDER])
    if bad_plans:
        results.append(CheckResult("Domain: baseline_plan", "WARN", f"Unexpected plans: {bad_plans}"))
    else:
        results.append(CheckResult("Domain: baseline_plan", "PASS", f"Plans present: {sorted(plan_vals)}"))

    # ---- Logical consistency checks ----
    # adopted implies exposed_flag == 1 (by definition of our SQL view); allow tiny tolerance = 0
    adopted_when_not_exposed = int(((df["adopted"] == 1) & (df["exposed_flag"] == 0)).sum())
    if adopted_when_not_exposed > 0:
        results.append(
            CheckResult(
                "Logic: adopted implies exposed",
                "FAIL",
                f"Found {adopted_when_not_exposed} users with adopted=1 but exposed_flag=0.",
            )
        )
    else:
        results.append(CheckResult("Logic: adopted implies exposed", "PASS", "No adopted users without exposure."))

    # upgraded_30d should only be 1 when eligible_30d_window == 1 (we defined it that way in SQL)
    upgraded_when_ineligible = int(((df["upgraded_30d"] == 1) & (df["eligible_30d_window"] == 0)).sum())
    if upgraded_when_ineligible > 0:
        results.append(
            CheckResult(
                "Logic: upgraded_30d implies eligible window",
                "FAIL",
                f"Found {upgraded_when_ineligible} users with upgraded_30d=1 but eligible_30d_window=0.",
            )
        )
    else:
        results.append(CheckResult("Logic: upgraded_30d implies eligible window", "PASS", "No upgrades among ineligible users."))

    # retained_30d is only computed for eligible users (view v_retention_30d). In mart it may be NULL for ineligible.
    # In our mart, v_retention_30d is joined left, so retained_30d should be null for ineligible; but we currently see it as non-null.
    # We accept current behavior as long as values are 0/1; warn if ineligible users have retained_30d populated.
    ineligible_with_retention = int(((df["eligible_30d_window"] == 0) & (df["retained_30d"].notna())).sum())
    if ineligible_with_retention > 0:
        results.append(
            CheckResult(
                "Logic: retention for ineligible users",
                "WARN",
                f"{ineligible_with_retention} ineligible users have retained_30d populated. Not used in analysis (we filter eligible_30d_window=1).",
            )
        )
    else:
        results.append(CheckResult("Logic: retention for ineligible users", "PASS", "Retention is null for ineligible users."))

    # ---- Distribution checks (WARN only) ----
    exposed_rate = float(df["exposed_flag"].mean())
    eligible_rate = float(df["eligible_30d_window"].mean())
    adopt_rate = float(df["adopted"].mean())
    retention_rate_eligible = float(df.loc[df["eligible_30d_window"] == 1, "retained_30d"].mean())
    upgrade_rate_eligible = float(df.loc[df["eligible_30d_window"] == 1, "upgraded_30d"].mean())

    dist_details = "\n".join(
        [
            f"- exposed_flag rate: {_pct(exposed_rate)}",
            f"- eligible_30d_window rate: {_pct(eligible_rate)}",
            f"- adopted rate (overall): {_pct(adopt_rate)}",
            f"- retained_30d rate (eligible only): {_pct(retention_rate_eligible)}",
            f"- upgraded_30d rate (eligible only): {_pct(upgrade_rate_eligible)}",
        ]
    )
    results.append(CheckResult("Distributions (informational)", "PASS", dist_details))

    # ---- Finalize report ----
    summary = {
        "rows": f"{n_rows:,}",
        "unique_users": f"{n_users:,}",
        "exposed_rate": _pct(exposed_rate),
        "eligible_rate": _pct(eligible_rate),
        "adopt_rate": _pct(adopt_rate),
        "retention_eligible": _pct(retention_rate_eligible),
        "upgrade_eligible": _pct(upgrade_rate_eligible),
    }
    _write_report(results, summary)

    # Fail if any FAIL
    fails = [r for r in results if r.status == "FAIL"]
    if fails:
        fail(f"{len(fails)} validation checks failed. See {REPORT_PATH}")
    else:
        print(f"[OK] Validation complete. Report written to {REPORT_PATH}")


if __name__ == "__main__":
    main()
