-- Step 2B.2: 30-day retention flag (optimized, no correlated subquery)

DROP VIEW IF EXISTS v_retention_30d;

CREATE VIEW v_retention_30d AS
WITH eligible AS (
  SELECT user_id, anchor_date
  FROM v_user_anchor
  WHERE eligible_30d_window = 1
),
qual_events AS (
  SELECT
    e.user_id,
    e.event_timestamp::date AS event_date
  FROM events e
  WHERE e.event_type IN ('login','task_create','comment','invite_member','automation_create')
),
joined AS (
  SELECT
    el.user_id,
    MAX(
      CASE
        WHEN q.event_date BETWEEN (el.anchor_date + INTERVAL '1 day')::date
                             AND (el.anchor_date + INTERVAL '30 day')::date
        THEN 1 ELSE 0
      END
    ) AS retained_30d
  FROM eligible el
  LEFT JOIN qual_events q
    ON q.user_id = el.user_id
  GROUP BY el.user_id
)
SELECT user_id, COALESCE(retained_30d, 0) AS retained_30d
FROM joined;
