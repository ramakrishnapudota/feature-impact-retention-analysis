"""
make_summary_plots.py

Generates recruiter-friendly summary plots:
1) Raw vs IPW-adjusted retention lift (pp)
2) Segment-level IPW retention lift (pp) with 95% CIs

Outputs:
- reports/retention_raw_vs_ipw.png
- reports/segment_retention_hte.png
"""

from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt


REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def load_key_metrics(metrics_path: str = "analysis/metrics_log.csv"):
    """
    Pulls raw and IPW retention lift from metrics_log if present.
    Falls back to the final locked values if parsing fails.
    """
    raw_lift_pp = 5.34
    ipw_lift_pp = 2.00
    ipw_ci_low_pp = -0.05
    ipw_ci_high_pp = 3.64

    try:
        df = pd.read_csv(metrics_path)

        # Raw lift from Step 2
        step2 = df[df["step_name"].eq("step_2_sql_mart_build")].tail(1)
        if not step2.empty and "raw_lift_pp" in step2.columns:
            val = step2["raw_lift_pp"].iloc[0]
            if pd.notna(val):
                raw_lift_pp = float(val)

        # IPW lift from Step 5 robustness suite
        step5 = df[df["step_name"].eq("step_5_robustness_suite")].tail(1)
        if not step5.empty and "ipw_lift_pp" in step5.columns:
            val = step5["ipw_lift_pp"].iloc[0]
            if pd.notna(val):
                ipw_lift_pp = float(val)

        # CI is stored in notes for Step 4/5 in this project; keep locked values
        # unless you decide later to store CI columns explicitly in metrics_log.

    except Exception:
        # fall back to defaults
        pass

    return raw_lift_pp, ipw_lift_pp, ipw_ci_low_pp, ipw_ci_high_pp


def plot_raw_vs_ipw(raw_lift_pp: float, ipw_lift_pp: float, ci_low: float, ci_high: float):
    labels = ["Raw (correlation)", "IPW adjusted"]
    values = [raw_lift_pp, ipw_lift_pp]

    plt.figure(figsize=(7.5, 4.5))
    bars = plt.bar(labels, values)

    # Add CI whiskers for IPW only
    ipw_idx = 1
    plt.errorbar(
        x=ipw_idx,
        y=ipw_lift_pp,
        yerr=[[ipw_lift_pp - ci_low], [ci_high - ipw_lift_pp]],
        fmt="none",
        capsize=6,
        linewidth=1.5,
    )

    plt.axhline(0, linewidth=1)
    plt.ylabel("Retention lift (percentage points)")
    plt.title("30-day Retention Lift: Raw vs IPW Adjusted")

    # Annotate bar values
    for i, v in enumerate(values):
        plt.text(i, v + 0.15, f"{v:.2f} pp", ha="center", va="bottom")

    plt.tight_layout()
    outpath = REPORTS_DIR / "retention_raw_vs_ipw.png"
    plt.savefig(outpath, dpi=300)
    plt.close()
    print(f"Saved: {outpath}")


def plot_segment_hte():
    """
    Segment results (final) from run_ipw_segment output.
    Hard-coded to match the committed Step 5 results.

    If you later decide to persist segment outputs to a CSV, we can read them here instead.
    """
    seg_df = pd.DataFrame(
        {
            "segment": ["Enterprise", "Mid-Market", "SMB"],
            "ret_ate_pp": [4.59, 3.11, 1.70],
            "ci_low_pp": [1.63, 0.25, -0.89],
            "ci_high_pp": [6.84, 5.39, 4.21],
        }
    )

    seg_df = seg_df.sort_values("ret_ate_pp", ascending=False).reset_index(drop=True)

    x = range(len(seg_df))
    y = seg_df["ret_ate_pp"].values
    yerr_low = y - seg_df["ci_low_pp"].values
    yerr_high = seg_df["ci_high_pp"].values - y

    plt.figure(figsize=(7.5, 4.5))
    plt.bar(seg_df["segment"], y)
    plt.errorbar(
        x=list(x),
        y=y,
        yerr=[yerr_low, yerr_high],
        fmt="none",
        capsize=6,
        linewidth=1.5,
    )

    plt.axhline(0, linewidth=1)
    plt.ylabel("Retention lift (percentage points)")
    plt.title("Segment-level 30-day Retention Lift (IPW ATE, 95% CI)")

    for i, v in enumerate(y):
        plt.text(i, v + 0.15, f"{v:.2f} pp", ha="center", va="bottom")

    plt.tight_layout()
    outpath = REPORTS_DIR / "segment_retention_hte.png"
    plt.savefig(outpath, dpi=300)
    plt.close()
    print(f"Saved: {outpath}")


def main():
    raw_lift_pp, ipw_lift_pp, ci_low, ci_high = load_key_metrics()
    plot_raw_vs_ipw(raw_lift_pp, ipw_lift_pp, ci_low, ci_high)
    plot_segment_hte()


if __name__ == "__main__":
    main()
