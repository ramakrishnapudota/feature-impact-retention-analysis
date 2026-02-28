from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Dict, Tuple

import numpy as np
import pandas as pd


# -----------------------------
# Config
# -----------------------------
PLAN_ORDER: Dict[str, int] = {"Free": 0, "Pro": 1, "Business": 2, "Enterprise": 3}
PLANS = np.array(list(PLAN_ORDER.keys()), dtype=object)

ACTIVE_EVENT_TYPES = np.array(
    ["login", "task_create", "comment", "invite_member", "automation_create"], dtype=object
)

EXPOSURE_METHODS = np.array(
    ["targeted_email", "in_app_banner", "admin_toggle", "sales_enablement"], dtype=object
)
EXPOSURE_METHOD_P = np.array([0.40, 0.35, 0.15, 0.10], dtype=float)

SEGMENTS = np.array(["SMB", "Mid-Market", "Enterprise"], dtype=object)
SEGMENT_P = np.array([0.55, 0.30, 0.15], dtype=float)

COUNTRIES = np.array(["US", "UK", "CA", "AU", "DE", "IN", "Other"], dtype=object)
COUNTRY_P = np.array([0.55, 0.10, 0.08, 0.07, 0.07, 0.08, 0.05], dtype=float)

# Plan at signup (overall mix)
PLAN_P = np.array([0.45, 0.30, 0.20, 0.05], dtype=float)

# Missing plan_type injection
PLAN_MISSING_RATE = 0.025

# Exposure messiness
DUP_EXPOSURE_USER_RATE = 0.05   # % exposed users who get duplicates (2–4 rows)
INVALID_PRE_SIGNUP_EXPOSURE_ROW_RATE = 0.015  # % exposure rows made invalid (before signup)
# exposure after churn will occur naturally for some rows (we inject by shifting later)


@dataclass(frozen=True)
class DateWindow:
    start: date
    end: date  # inclusive


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _date_range_days(window: DateWindow) -> int:
    return (window.end - window.start).days + 1


def _draw_signup_dates(rng: np.random.Generator, n_users: int, window: DateWindow) -> np.ndarray:
    # Uniform signups across window for simplicity; realism comes from downstream processes
    n_days = _date_range_days(window)
    offsets = rng.integers(0, n_days, size=n_users)
    return (pd.to_datetime(window.start) + pd.to_timedelta(offsets, unit="D")).date.astype("O")


def _segment_channel(rng: np.random.Generator, segments: np.ndarray) -> np.ndarray:
    # Conditional acquisition channel by segment (simple, readable)
    out = np.empty(len(segments), dtype=object)
    for i, seg in enumerate(segments):
        if seg == "SMB":
            channels = np.array(["Organic", "Paid", "Partner", "Referral", "Sales"], dtype=object)
            p = np.array([0.35, 0.30, 0.15, 0.15, 0.05], dtype=float)
        elif seg == "Mid-Market":
            channels = np.array(["Sales", "Partner", "Organic", "Paid", "Referral"], dtype=object)
            p = np.array([0.35, 0.25, 0.15, 0.15, 0.10], dtype=float)
        else:  # Enterprise
            channels = np.array(["Sales", "Partner", "Organic", "Referral"], dtype=object)
            p = np.array([0.65, 0.25, 0.05, 0.05], dtype=float)
        out[i] = rng.choice(channels, p=p)
    return out


def _engagement_score(rng: np.random.Generator, n_users: int) -> np.ndarray:
    # Heavy tail: lognormal. Mean/scale tuned to produce clear power-user tail.
    return rng.lognormal(mean=0.0, sigma=1.0, size=n_users)


def _engagement_bucket(score: np.ndarray) -> np.ndarray:
    # Bucket by quantiles; top 5% are Power.
    q50, q85, q95 = np.quantile(score, [0.50, 0.85, 0.95])
    bucket = np.empty(score.shape[0], dtype=object)
    bucket[score < q50] = "Low"
    bucket[(score >= q50) & (score < q85)] = "Medium"
    bucket[(score >= q85) & (score < q95)] = "High"
    bucket[score >= q95] = "Power"
    return bucket


def _exposure_probability(plan: np.ndarray, segment: np.ndarray, bucket: np.ndarray) -> np.ndarray:
    # Base by plan
    base_map = {"Free": 0.08, "Pro": 0.18, "Business": 0.28, "Enterprise": 0.40}
    base = np.vectorize(base_map.get)(plan).astype(float)

    # Engagement multiplier
    em = {"Low": 0.6, "Medium": 1.0, "High": 1.5, "Power": 2.2}
    mult_eng = np.vectorize(em.get)(bucket).astype(float)

    # Segment multiplier
    sm = {"SMB": 0.9, "Mid-Market": 1.0, "Enterprise": 1.2}
    mult_seg = np.vectorize(sm.get)(segment).astype(float)

    p = base * mult_eng * mult_seg
    return np.clip(p, 0.0, 0.90)  # cap for realism


def _rollout_multiplier(signup_dates: np.ndarray, as_of: date) -> np.ndarray:
    # Staggered rollout relative to as_of: 180-day window
    # Rollout ramps from day 45 to day 160 from window start.
    # Users signing up earlier are more likely to be eligible; later signups less.
    # This is a simplification that still creates time-based exposure selection.
    start = as_of - timedelta(days=179)
    day_index = (pd.to_datetime(signup_dates) - pd.to_datetime(start)).days.values
    # ramp: <45 => ~0, 45-160 => linear 0.2..1.0, >160 => 1.0
    mult = np.where(
        day_index < 45,
        0.05,
        np.where(
            day_index <= 160,
            0.2 + 0.8 * ((day_index - 45) / (160 - 45)),
            1.0,
        ),
    )
    return mult.astype(float)


def _generate_exposures(
    rng: np.random.Generator,
    users_df: pd.DataFrame,
    as_of: date,
) -> pd.DataFrame:
    n = len(users_df)
    # For NULL plan_type, treat as Pro for exposure probability computation (unknown plan users often behave like mid-tier)
    plan_for_p = users_df["plan_type"].fillna("Pro").to_numpy(dtype=object)
    seg = users_df["segment"].to_numpy(dtype=object)
    bucket = users_df["engagement_bucket"].to_numpy(dtype=object)
    signup = users_df["signup_date"].to_numpy(dtype=object)

    p = _exposure_probability(plan_for_p, seg, bucket) * _rollout_multiplier(signup, as_of)
    exposed = rng.random(n) < p

    exposed_users = users_df.loc[exposed, ["user_id", "signup_date"]].copy()
    if exposed_users.empty:
        return pd.DataFrame(columns=["user_id", "exposure_date", "exposure_method"])

    # Exposure date: between signup and signup+90, skew later
    max_offset = 90
    # Use a beta distribution skewed to later days
    beta_draw = rng.beta(a=2.0, b=1.2, size=len(exposed_users))
    offsets = np.minimum((beta_draw * max_offset).astype(int), max_offset)
    exposure_dates = (pd.to_datetime(exposed_users["signup_date"]) + pd.to_timedelta(offsets, unit="D")).dt.date
    # Cap exposure at as_of to avoid generating future-dated exposures/events
    exposure_dates = exposure_dates.apply(lambda d: d if d <= as_of else as_of)

    exposure_methods = rng.choice(EXPOSURE_METHODS, p=EXPOSURE_METHOD_P, size=len(exposed_users))

    base_rows = pd.DataFrame(
        {
            "user_id": exposed_users["user_id"].to_numpy(dtype=np.int64),
            "exposure_date": exposure_dates.to_numpy(dtype=object),
            "exposure_method": exposure_methods.astype(object),
        }
    )

    # Duplicate exposures: for a subset of exposed users, add 1–3 extra rows
    dup_user_mask = rng.random(len(exposed_users)) < DUP_EXPOSURE_USER_RATE
    dup_users = exposed_users.loc[dup_user_mask, "user_id"].to_numpy(dtype=np.int64)

    dup_rows_list = []
    for uid in dup_users:
        k = int(rng.integers(1, 4))  # 1..3 extra rows
        # jitter around initial exposure date +/- 0..7 days
        base_date = base_rows.loc[base_rows["user_id"] == uid, "exposure_date"].iloc[0]
        jit = rng.integers(-1, 8, size=k)
        new_dates = [(pd.to_datetime(base_date) + pd.to_timedelta(int(j), unit="D")).date() for j in jit]
        new_methods = rng.choice(EXPOSURE_METHODS, p=EXPOSURE_METHOD_P, size=k)
        dup_rows_list.append(
            pd.DataFrame({"user_id": uid, "exposure_date": new_dates, "exposure_method": new_methods.astype(object)})
        )

    dup_rows = pd.concat(dup_rows_list, ignore_index=True) if dup_rows_list else pd.DataFrame(
        columns=["user_id", "exposure_date", "exposure_method"]
    )

    exposures = pd.concat([base_rows, dup_rows], ignore_index=True)

    # Inject invalid exposure before signup: shift a % of exposure rows earlier
    n_rows = len(exposures)
    n_invalid = int(np.floor(n_rows * INVALID_PRE_SIGNUP_EXPOSURE_ROW_RATE))
    if n_invalid > 0:
        idx = rng.choice(exposures.index.to_numpy(), size=n_invalid, replace=False)
        signup_map = users_df.set_index("user_id")["signup_date"]
        # shift to 1–14 days before signup
        shifts = rng.integers(1, 15, size=n_invalid)
        for i, sh in zip(idx, shifts):
            uid = int(exposures.at[i, "user_id"])
            sd = signup_map.loc[uid]
            exposures.at[i, "exposure_date"] = (pd.to_datetime(sd) - pd.to_timedelta(int(sh), unit="D")).date()

    return exposures.reset_index(drop=True)


def _churn_probability(plan: np.ndarray, bucket: np.ndarray, segment: np.ndarray) -> np.ndarray:
    # Base by plan (overall churn risk)
    base = np.vectorize({"Free": 0.28, "Pro": 0.18, "Business": 0.12, "Enterprise": 0.06}.get)(plan).astype(float)
    # Engagement lowers churn
    em = {"Low": 1.25, "Medium": 1.0, "High": 0.8, "Power": 0.6}
    mult_eng = np.vectorize(em.get)(bucket).astype(float)
    # Segment effect: SMB higher churn
    sm = {"SMB": 1.15, "Mid-Market": 0.95, "Enterprise": 0.80}
    mult_seg = np.vectorize(sm.get)(segment).astype(float)
    p = base * mult_eng * mult_seg
    return np.clip(p, 0.01, 0.60)


def _upgrade_probability(
    plan: np.ndarray,
    segment: np.ndarray,
    bucket: np.ndarray,
    exposed: np.ndarray,
    adopted: np.ndarray,
) -> np.ndarray:
    # Base upgrade propensity by starting plan (room to expand)
    base_map = {"Free": 0.07, "Pro": 0.09, "Business": 0.05, "Enterprise": 0.01}
    base = np.vectorize(base_map.get)(plan).astype(float)

    # Segment multiplier (mid-market expands more)
    sm = {"SMB": 0.85, "Mid-Market": 1.15, "Enterprise": 0.75}
    mult_seg = np.vectorize(sm.get)(segment).astype(float)

    # Engagement multiplier
    em = {"Low": 0.7, "Medium": 1.0, "High": 1.35, "Power": 1.6}
    mult_eng = np.vectorize(em.get)(bucket).astype(float)

    # Exposure + adoption boosts upgrades (treatment-related pathway)
    lift = np.ones_like(base)
    lift = np.where(exposed, lift * 1.20, lift)
    lift = np.where(adopted, lift * 1.45, lift)

    p = base * mult_seg * mult_eng * lift
    return np.clip(p, 0.0, 0.55)


def _pick_upgrade_plan(rng: np.random.Generator, current: str) -> str:
    # Upgrade to a higher plan uniformly among higher tiers
    cur_rank = PLAN_ORDER[current]
    higher = [p for p, r in PLAN_ORDER.items() if r > cur_rank]
    if not higher:
        return current
    return rng.choice(np.array(higher, dtype=object))


def _generate_subscriptions(
    rng: np.random.Generator,
    users_df: pd.DataFrame,
    exposures_df: pd.DataFrame,
    as_of: date,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    # Determine "any exposure exists" at user-level (raw; SQL will later validate)
    exposed_users = set(exposures_df["user_id"].unique()) if not exposures_df.empty else set()
    is_exposed = users_df["user_id"].isin(exposed_users).to_numpy()

    # Adopted later depends on events, but we need a latent adoption flag to generate events and upgrades coherently.
    # Adoption propensity: depends on engagement + plan + exposure.
    plan_for_adopt = users_df["plan_type"].fillna("Pro").to_numpy(dtype=object)
    bucket = users_df["engagement_bucket"].to_numpy(dtype=object)
    seg = users_df["segment"].to_numpy(dtype=object)

    base_adopt = np.vectorize({"Free": 0.10, "Pro": 0.18, "Business": 0.28, "Enterprise": 0.32}.get)(plan_for_adopt).astype(float)
    em = np.vectorize({"Low": 0.5, "Medium": 1.0, "High": 1.6, "Power": 2.1}.get)(bucket).astype(float)
    adopt_p = np.clip(base_adopt * em * np.where(is_exposed, 1.0, 0.0), 0.0, 0.85)
    adopted_latent = rng.random(len(users_df)) < adopt_p

    # Churn
    churn_p = _churn_probability(plan_for_adopt, bucket, seg)
    churned = rng.random(len(users_df)) < churn_p

    signup = pd.to_datetime(users_df["signup_date"])
    # churn date if churned: between +7 and +150, skew earlier for Free/Low
    churn_offsets = rng.integers(7, 151, size=len(users_df))
    churn_date = (signup + pd.to_timedelta(churn_offsets, unit="D")).dt.date
    churn_date = np.where(churned, churn_date.astype(object), None)

    # Ensure churn_date not after as_of
    churn_date = np.array(
        [
            (d if (d is None or d <= as_of) else as_of)
            for d in churn_date
        ],
        dtype=object,
    )

    # Upgrades
    upgrade_p = _upgrade_probability(plan_for_adopt, seg, bucket, is_exposed, adopted_latent)
    upgraded = rng.random(len(users_df)) < upgrade_p

    # Upgrade date: between signup and signup+120, skew earlier if adopted
    base_max = 120
    beta_a = np.where(adopted_latent, 1.4, 1.1)
    beta_b = np.where(adopted_latent, 2.0, 2.6)
    beta_draw = np.array([rng.beta(float(a), float(b)) for a, b in zip(beta_a, beta_b)])
    up_offsets = np.minimum((beta_draw * base_max).astype(int), base_max)
    upgrade_date = (signup + pd.to_timedelta(up_offsets, unit="D")).dt.date

    # If churned and upgrade after churn, keep (messy reality) but later SQL logic uses anchor window + plan increase requirement
    upgrade_date = np.where(upgraded, upgrade_date.astype(object), None)
    upgrade_date = np.array(
        [
            (d if (d is None or d <= as_of) else as_of)
            for d in upgrade_date
        ],
        dtype=object,
    )

    # Current plan after possible upgrade (mostly increases)
    current_plan = users_df["plan_type"].fillna("Pro").to_numpy(dtype=object).copy()
    for i in range(len(current_plan)):
        if upgrade_date[i] is not None:
            current_plan[i] = _pick_upgrade_plan(rng, str(current_plan[i]))

    subs = pd.DataFrame(
        {
            "user_id": users_df["user_id"].astype(np.int64),
            "current_plan": current_plan.astype(object),
            "upgrade_date": upgrade_date,
            "churn_date": churn_date,
        }
    )

    # Return subs + adopted_latent so events can be generated consistently
    adopted_df = pd.DataFrame({"user_id": users_df["user_id"].astype(np.int64), "adopted_latent": adopted_latent.astype(bool)})
    return subs, adopted_df


def _generate_events(
    rng: np.random.Generator,
    users_df: pd.DataFrame,
    exposures_df: pd.DataFrame,
    subs_df: pd.DataFrame,
    adopted_latent_df: pd.DataFrame,
    as_of: date,
    target_events: int,
) -> pd.DataFrame:
    # Build maps
    churn_map = subs_df.set_index("user_id")["churn_date"]
    signup_map = users_df.set_index("user_id")["signup_date"]
    adopted_map = adopted_latent_df.set_index("user_id")["adopted_latent"]
    plan_map = users_df.set_index("user_id")["plan_type"].fillna("Pro")
    seg_map = users_df.set_index("user_id")["segment"]
    bucket_map = users_df.set_index("user_id")["engagement_bucket"]

    # Earliest exposure date per user (raw, may be invalid; SQL will handle validity later)
    exp_min = exposures_df.groupby("user_id", as_index=True)["exposure_date"].min() if not exposures_df.empty else pd.Series(dtype=object)

    # Event rate parameters
    # baseline per-day rate by engagement bucket
    bucket_rate = {"Low": 0.03, "Medium": 0.08, "High": 0.16, "Power": 0.35}
    # plan multiplier
    plan_mult = {"Free": 0.85, "Pro": 1.0, "Business": 1.15, "Enterprise": 1.25}
    # segment multiplier
    seg_mult = {"SMB": 0.95, "Mid-Market": 1.0, "Enterprise": 1.05}

    user_ids = users_df["user_id"].to_numpy(dtype=np.int64)

    # First pass: compute expected events per user to allocate total volume
    expected = np.zeros(len(user_ids), dtype=float)
    active_days = np.zeros(len(user_ids), dtype=int)

    for i, uid in enumerate(user_ids):
        sd = signup_map.loc[uid]
        cd = churn_map.loc[uid]
        end = cd if cd is not None else as_of
        days = max(1, (end - sd).days + 1)
        active_days[i] = days

        b = str(bucket_map.loc[uid])
        p = str(plan_map.loc[uid])
        s = str(seg_map.loc[uid])

        rate = bucket_rate[b] * plan_mult[p] * seg_mult[s]
        expected[i] = rate * days

        # Treatment-related activity bump: if adopted, modest activity lift (supports retention lift)
        if bool(adopted_map.loc[uid]):
            expected[i] *= 1.18

    # Scale expected so total roughly matches target_events
    scale = (target_events / expected.sum()) if expected.sum() > 0 else 1.0
    expected_scaled = expected * scale

    # Sample event counts per user (Poisson around expected)
    n_events_user = rng.poisson(lam=np.clip(expected_scaled, 0.0, 2500.0))  # cap to avoid runaway
    total = int(n_events_user.sum())
    if total == 0:
        return pd.DataFrame(columns=["user_id", "event_type", "event_timestamp"])

    # Generate events per user
    rows = []
    rows_append = rows.append

    for uid, k, days in zip(user_ids, n_events_user, active_days):
        if k <= 0:
            continue

        sd = signup_map.loc[uid]
        cd = churn_map.loc[uid]
        end = cd if cd is not None else as_of

        # Sample event days within active window
        day_offsets = rng.integers(0, days, size=int(k))
        event_dates = (pd.to_datetime(sd) + pd.to_timedelta(day_offsets, unit="D")).date

        # Times within day
        seconds = rng.integers(0, 86400, size=int(k))
        event_ts = pd.to_datetime(event_dates) + pd.to_timedelta(seconds, unit="s")
        event_ts = np.minimum(event_ts, pd.to_datetime(end) + pd.Timedelta(hours=23, minutes=59, seconds=59))

        # Type mix depends on plan + segment; automation_create mostly appears for adopted users
        adopted = bool(adopted_map.loc[uid])
        base_types = np.array(["login", "task_create", "comment", "invite_member"], dtype=object)

        if adopted:
            # Ensure at least 1 automation_create in [exposure, exposure+14] if exposed
            exp_date = exp_min.get(uid, None)
            has_exp = exp_date is not None
            # Mix: add automation_create ~5-12% of events
            auto_share = float(rng.uniform(0.05, 0.12))
        else:
            has_exp = False
            auto_share = 0.0

        # Draw types
        if auto_share > 0:
            # multinomial over 5 types
            p_auto = auto_share
            p_rest = (1.0 - p_auto) / 4.0
            probs = np.array([p_rest, p_rest, p_rest, p_rest, p_auto], dtype=float)
            types = rng.choice(ACTIVE_EVENT_TYPES, size=int(k), p=probs)
        else:
            # no automation_create
            probs = np.array([0.34, 0.30, 0.26, 0.10], dtype=float)
            types = rng.choice(base_types, size=int(k), p=probs)

        # Force at least one automation_create in adoption window when adopted & exposed (supports locked adoption definition)
        if adopted and has_exp:
            exp_dt = pd.to_datetime(exp_date)
            start = exp_dt
            end14 = exp_dt + pd.Timedelta(days=14)
            # choose a timestamp in window
            forced_ts = start + pd.to_timedelta(int(rng.integers(0, int((end14 - start).total_seconds() + 1))), unit="s")
            # Cap forced adoption event at as_of_date to prevent future-dated events
            as_of_end = pd.to_datetime(as_of) + pd.Timedelta(hours=23, minutes=59, seconds=59)
            if forced_ts > as_of_end:
                forced_ts = as_of_end
            rows_append((uid, "automation_create", forced_ts))

        rows.extend([(int(uid), str(t), pd.Timestamp(ts).to_pydatetime()) for t, ts in zip(types, event_ts)])

    events_df = pd.DataFrame(rows, columns=["user_id", "event_type", "event_timestamp"])

    # Minor messiness: shuffle
    events_df = events_df.sample(frac=1.0, random_state=int(rng.integers(0, 2**31 - 1))).reset_index(drop=True)

    return events_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic SaaS product analytics data (Step 1B).")
    parser.add_argument("--n_users", type=int, default=120_000)
    parser.add_argument("--target_events", type=int, default=1_500_000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--as_of_date", type=str, default=None, help="YYYY-MM-DD; default = today()")
    parser.add_argument("--days", type=int, default=180, help="Signup window length in days")
    parser.add_argument("--out_dir", type=str, default="data/raw")
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)

    as_of = date.today() if args.as_of_date is None else date.fromisoformat(args.as_of_date)
    window = DateWindow(start=as_of - timedelta(days=args.days - 1), end=as_of)

    _ensure_dir(args.out_dir)

    # ----- Users -----
    user_id = np.arange(1, args.n_users + 1, dtype=np.int64)

    signup_dates = _draw_signup_dates(rng, args.n_users, window)
    segments = rng.choice(SEGMENTS, p=SEGMENT_P, size=args.n_users).astype(object)
    countries = rng.choice(COUNTRIES, p=COUNTRY_P, size=args.n_users).astype(object)
    acquisition = _segment_channel(rng, segments)
    plans = rng.choice(PLANS, p=PLAN_P, size=args.n_users).astype(object)

    engagement = _engagement_score(rng, args.n_users)
    bucket = _engagement_bucket(engagement)

    # Inject missing plan_type (NULL)
    plans_with_null = plans.copy()
    null_mask = rng.random(args.n_users) < PLAN_MISSING_RATE
    plans_with_null[null_mask] = None

    users_df = pd.DataFrame(
        {
            "user_id": user_id,
            "signup_date": signup_dates,
            "country": countries,
            "segment": segments,
            "acquisition_channel": acquisition,
            "plan_type": plans_with_null,
            # keep latent fields for generation only; we will NOT export engagement_score (not in raw schema)
            "engagement_bucket": bucket,
        }
    )

    # ----- Exposures -----
    exposures_df = _generate_exposures(rng, users_df, as_of)

    # ----- Subscriptions (and latent adoption flag for event generation) -----
    subs_df, adopted_latent_df = _generate_subscriptions(rng, users_df, exposures_df, as_of)

    # Inject some exposure-after-churn rows (edge case): shift a small % later than churn
    # This is row-level messiness that SQL will invalidate.
    if not exposures_df.empty:
        churn_map = subs_df.set_index("user_id")["churn_date"]
        idx = exposures_df.index.to_numpy()
        shift_mask = rng.random(len(idx)) < 0.007  # ~0.7% exposure rows moved after churn when churn exists
        shift_idx = idx[shift_mask]
        for i in shift_idx[:]:
            uid = int(exposures_df.at[i, "user_id"])
            cd = churn_map.loc[uid]
            if cd is None:
                continue
            # move exposure to 1–30 days after churn
            sh = int(rng.integers(1, 31))
            new_d = (pd.to_datetime(cd) + pd.to_timedelta(sh, unit="D")).date()
            exposures_df.at[i, "exposure_date"] = new_d if new_d <= as_of else as_of

    # ----- Events -----
    events_df = _generate_events(
        rng=rng,
        users_df=users_df,
        exposures_df=exposures_df,
        subs_df=subs_df,
        adopted_latent_df=adopted_latent_df,
        as_of=as_of,
        target_events=args.target_events,
    )

    # ----- Export (raw schema only) -----
    users_out = users_df.drop(columns=["engagement_bucket"])
    users_out.to_csv(os.path.join(args.out_dir, "users.csv"), index=False)

    exposures_df.to_csv(os.path.join(args.out_dir, "feature_exposure.csv"), index=False)
    events_df.to_csv(os.path.join(args.out_dir, "events.csv"), index=False)
    subs_df.to_csv(os.path.join(args.out_dir, "subscriptions.csv"), index=False)

    # Print a small run summary (for your terminal + later logging)
    print("== Synthetic data generated (CSV only) ==")
    print(f"as_of_date={as_of.isoformat()} signup_window_days={args.days}")
    print(f"users: {len(users_out):,}")
    print(f"feature_exposure rows: {len(exposures_df):,}")
    print(f"events rows: {len(events_df):,}")
    print(f"subscriptions: {len(subs_df):,}")
    print(f"output_dir: {args.out_dir}")


if __name__ == "__main__":
    main()
