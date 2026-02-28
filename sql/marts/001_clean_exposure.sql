-- Step 2A: Clean feature exposure (validity + earliest valid exposure per user)
-- Locked rules:
-- 1) exposure_date >= signup_date
-- 2) if churn_date exists, exposure_date <= churn_date
-- 3) dedupe exposures by keeping earliest valid exposure per user
-- Guarantee: exactly 1 row per user

DROP VIEW IF EXISTS v_feature_exposure_clean CASCADE;

CREATE VIEW v_feature_exposure_clean AS
WITH joined AS (
  SELECT
    fe.user_id,
    fe.exposure_date,
    fe.exposure_method,
    u.signup_date,
    s.churn_date
  FROM feature_exposure fe
  JOIN users u
    ON u.user_id = fe.user_id
  LEFT JOIN subscriptions s
    ON s.user_id = fe.user_id
),
valid AS (
  SELECT *
  FROM joined
  WHERE exposure_date >= signup_date
    AND (churn_date IS NULL OR exposure_date <= churn_date)
)
SELECT DISTINCT ON (user_id)
  user_id,
  exposure_date,
  exposure_method
FROM valid
ORDER BY user_id, exposure_date ASC, exposure_method ASC;
