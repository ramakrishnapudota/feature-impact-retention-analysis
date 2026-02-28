from __future__ import annotations

from pathlib import Path
import pandas as pd
import numpy as np

EXPORT_PATH = Path("data/exports/mart_user_feature_impact.csv")
REPORT_PATH = Path("reports/raw_analysis_summary.md")


def pct(x: float) -> str:
    return f"{x*100:.2f}%"


def main() -> None:
    df = pd.read_csv(EXPORT_PATH)

    # Filter to eligible 30d window
    df = df[df["eligible_30d_window"] == 1].copy()

    # Overall raw lift
    grouped = df.groupby("exposed_flag").agg(
        users=("user_id", "count"),
        retention_30d=("retained_30d", "mean"),
        upgrade_30d=("upgraded_30d", "mean"),
    )

    retention_lift = grouped.loc[1, "retention_30d"] - grouped.loc[0, "retention_30d"]
    upgrade_lift = grouped.loc[1, "upgrade_30d"] - grouped.loc[0, "upgrade_30d"]

    # Segment breakdown (retention only)
    seg = (
        df.groupby(["segment", "exposed_flag"])
        .agg(
            users=("user_id", "count"),
            retention_30d=("retained_30d", "mean"),
        )
        .reset_index()
    )

    # Pivot for segment lift
    seg_pivot = seg.pivot(index="segment", columns="exposed_flag", values="retention_30d")
    seg_pivot["lift_pp"] = (seg_pivot[1] - seg_pivot[0]) * 100

    lines = []
    lines.append("# Raw Analysis Summary (Pre-IPW)")
    lines.append("")
    lines.append("## Overall (Eligible Users Only)")
    lines.append(f"- Retention lift: {pct(retention_lift)}")
    lines.append(f"- Upgrade lift: {pct(upgrade_lift)}")
    lines.append("")
    lines.append("## Segment-Level Retention Lift (pp)")
    for seg_name, row in seg_pivot.iterrows():
        lift_pp = row["lift_pp"]
        lines.append(f"- {seg_name}: {lift_pp:.2f} pp")

    REPORT_PATH.write_text("\n".join(lines))
    print("[OK] Raw analysis written to reports/raw_analysis_summary.md")


if __name__ == "__main__":
    main()
