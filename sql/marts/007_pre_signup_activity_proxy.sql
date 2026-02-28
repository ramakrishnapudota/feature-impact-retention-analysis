-- 007_pre_signup_activity_proxy.sql
-- Purpose: Create universal behavioral proxy:
--          event_count_7d_post_signup = qualifying active events in [signup_date+1, signup_date+7]
-- Owner: Product Analytics
-- Date: 2026-02-18

CREATE OR REPLACE VIEW v_activity_7d_post_signup AS
SELECT
  u.user_id,
  COUNT(*)::int AS event_count_7d_post_signup
FROM users u
JOIN events e
  ON e.user_id = u.user_id
 AND e.event_timestamp::date >= (u.signup_date + INTERVAL '1 day')::date
 AND e.event_timestamp::date <= (u.signup_date + INTERVAL '7 day')::date
 AND e.event_type IN ('login','task_create','comment','invite_member','automation_create')
GROUP BY 1;
