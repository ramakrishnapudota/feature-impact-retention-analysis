-- Step 2D: Upgrade within 30 days of anchor date (expansion)
-- Locked:
-- upgraded_30d = 1 if upgrade_date in [anchor_date, anchor_date+30] AND plan increases

DROP VIEW IF EXISTS v_upgrade_30d;

CREATE VIEW v_upgrade_30d AS
WITH plan_rank AS (
  SELECT * FROM (VALUES
    ('Free', 0),
    ('Pro', 1),
    ('Business', 2),
    ('Enterprise', 3)
  ) AS t(plan, rank)
),
base AS (
  SELECT
    a.user_id,
    a.anchor_date,
    a.eligible_30d_window,
    COALESCE(u.plan_type, 'Pro') AS baseline_plan,
    s.current_plan,
    s.upgrade_date
  FROM v_user_anchor a
  JOIN users u ON u.user_id = a.user_id
  JOIN subscriptions s ON s.user_id = a.user_id
),
ranked AS (
  SELECT
    b.*,
    pr0.rank AS baseline_rank,
    pr1.rank AS current_rank
  FROM base b
  LEFT JOIN plan_rank pr0 ON pr0.plan = b.baseline_plan
  LEFT JOIN plan_rank pr1 ON pr1.plan = b.current_plan
)
SELECT
  user_id,
  CASE
    WHEN eligible_30d_window = 1
     AND upgrade_date IS NOT NULL
     AND upgrade_date BETWEEN anchor_date AND (anchor_date + INTERVAL '30 day')::date
     AND current_rank > baseline_rank
    THEN 1 ELSE 0
  END AS upgraded_30d
FROM ranked;
