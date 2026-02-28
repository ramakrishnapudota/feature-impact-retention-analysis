-- Step 2A.2: Anchor date + right-censoring eligibility (30-day window)
-- Locked:
-- - anchor_date = earliest valid exposure_date if exists else signup_date
-- - as_of_date = max(events.event_timestamp)::date
-- - exclude users without full 30-day window:
--     anchor_date <= as_of_date - interval '30 days'

DROP VIEW IF EXISTS v_user_anchor;

CREATE VIEW v_user_anchor AS
WITH as_of AS (
  SELECT max(event_timestamp)::date AS as_of_date
  FROM events
)
SELECT
  u.user_id,
  u.signup_date,
  ce.exposure_date AS exposure_date_clean,
  CASE
    WHEN ce.exposure_date IS NOT NULL THEN ce.exposure_date
    ELSE u.signup_date
  END AS anchor_date,
  a.as_of_date,
  CASE
    WHEN (CASE WHEN ce.exposure_date IS NOT NULL THEN ce.exposure_date ELSE u.signup_date END)
         <= (a.as_of_date - INTERVAL '30 days')
    THEN 1 ELSE 0
  END AS eligible_30d_window
FROM users u
CROSS JOIN as_of a
LEFT JOIN v_feature_exposure_clean ce
  ON ce.user_id = u.user_id;
