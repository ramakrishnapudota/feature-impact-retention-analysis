-- Step 2C: Adoption flag
-- Locked:
-- adopted = 1 if automation_create occurs in [exposure_date_clean, exposure_date_clean + 14]

DROP VIEW IF EXISTS v_adoption;

CREATE VIEW v_adoption AS
WITH exposed AS (
  SELECT user_id, exposure_date
  FROM v_feature_exposure_clean
),
auto_events AS (
  SELECT
    user_id,
    event_timestamp::date AS event_date
  FROM events
  WHERE event_type = 'automation_create'
),
joined AS (
  SELECT
    e.user_id,
    MAX(
      CASE
        WHEN a.event_date BETWEEN e.exposure_date
                              AND (e.exposure_date + INTERVAL '14 day')::date
        THEN 1 ELSE 0
      END
    ) AS adopted
  FROM exposed e
  LEFT JOIN auto_events a
    ON a.user_id = e.user_id
  GROUP BY e.user_id
)
SELECT
  u.user_id,
  COALESCE(j.adopted, 0) AS adopted
FROM users u
LEFT JOIN joined j
  ON u.user_id = j.user_id;
