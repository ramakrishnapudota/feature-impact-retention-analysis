-- 008_post_signup_week2_activity.sql
-- Purpose: Add a second universal behavioral proxy capturing early momentum
--          event_count_8_14_post_signup = qualifying active events in [signup_date+8, signup_date+14]
-- Owner: Product Analytics
-- Date: 2026-02-19

CREATE OR REPLACE VIEW v_activity_8_14_post_signup AS
SELECT
  u.user_id,
  COUNT(*)::int AS event_count_8_14_post_signup
FROM users u
JOIN events e
  ON e.user_id = u.user_id
 AND e.event_timestamp::date >= (u.signup_date + INTERVAL '8 day')::date
 AND e.event_timestamp::date <= (u.signup_date + INTERVAL '14 day')::date
 AND e.event_type IN ('login','task_create','comment','invite_member','automation_create')
GROUP BY 1;
