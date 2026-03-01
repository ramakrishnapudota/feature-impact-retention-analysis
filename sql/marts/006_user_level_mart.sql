-- Step 2E: Final user-level analysis mart
-- One row per user

DROP VIEW IF EXISTS mart_user_feature_impact;

CREATE VIEW mart_user_feature_impact AS
WITH base AS (
  SELECT
    a.user_id,
    a.signup_date,
    a.exposure_date_clean,
    CASE WHEN a.exposure_date_clean IS NOT NULL THEN 1 ELSE 0 END AS exposed_flag,
    a.anchor_date,
    a.eligible_30d_window,
    u.segment,
    u.country,
    u.acquisition_channel,
    COALESCE(u.plan_type, 'Pro') AS baseline_plan
  FROM v_user_anchor a
  JOIN users u ON u.user_id = a.user_id
),
pre_anchor_events AS (
  SELECT
    b.user_id,
    COUNT(e.event_id) AS event_count_pre_anchor
  FROM base b
  LEFT JOIN events e
    ON e.user_id = b.user_id
   AND e.event_timestamp::date BETWEEN b.signup_date
                                   AND (b.anchor_date - INTERVAL '1 day')::date
  GROUP BY b.user_id
),
post_signup_7d_events AS (
  SELECT
    u.user_id,
    COALESCE(a.event_count_7d_post_signup, 0) AS event_count_7d_post_signup
  FROM base u
  LEFT JOIN v_activity_7d_post_signup a
    ON a.user_id = u.user_id
),
post_signup_week2_events AS (
  SELECT
    u.user_id,
    COALESCE(a.event_count_8_14_post_signup, 0) AS event_count_8_14_post_signup
  FROM base u
  LEFT JOIN v_activity_8_14_post_signup a
    ON a.user_id = u.user_id
)
SELECT
  b.user_id,
  b.signup_date,
  b.exposure_date_clean,
  b.exposed_flag,
  b.anchor_date,
  b.eligible_30d_window,
  b.segment,
  b.country,
  b.acquisition_channel,
  b.baseline_plan,
  COALESCE(p.event_count_pre_anchor, 0) AS event_count_pre_anchor,
  ps.event_count_7d_post_signup,
  pw.event_count_8_14_post_signup,
  COALESCE(r.retained_30d, 0) AS retained_30d,
  ad.adopted,
  u30.upgraded_30d
FROM base b
LEFT JOIN pre_anchor_events p ON p.user_id = b.user_id
LEFT JOIN post_signup_7d_events ps ON ps.user_id = b.user_id
LEFT JOIN post_signup_week2_events pw ON pw.user_id = b.user_id
LEFT JOIN v_retention_30d r ON r.user_id = b.user_id
LEFT JOIN v_adoption ad ON ad.user_id = b.user_id
LEFT JOIN v_upgrade_30d u30 ON u30.user_id = b.user_id;
