BEGIN;

CREATE TABLE IF NOT EXISTS users (
  user_id BIGINT PRIMARY KEY,
  signup_date DATE NOT NULL,
  country TEXT,
  segment TEXT,
  acquisition_channel TEXT,
  plan_type TEXT
);

CREATE TABLE IF NOT EXISTS feature_exposure (
  exposure_id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(user_id),
  exposure_date DATE NOT NULL,
  exposure_method TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS events (
  event_id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(user_id),
  event_type TEXT NOT NULL,
  event_timestamp TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS subscriptions (
  user_id BIGINT PRIMARY KEY REFERENCES users(user_id),
  current_plan TEXT NOT NULL,
  upgrade_date DATE,
  churn_date DATE
);

COMMIT;
