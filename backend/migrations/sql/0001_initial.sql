-- §7.2 DDL (first migration) + DECISIONS D-001 amendments (Supabase).
-- Executed by migrations/versions/0001_initial.py and by the integration-test schema builder.
-- Extensions are created by the migration (not here) so a per-test schema can reuse them.

-- Reference data -------------------------------------------------------
CREATE TABLE locations (
  id text PRIMARY KEY,
  kind text NOT NULL CHECK (kind IN ('city','rail_station','airport','bus_point')),
  name text NOT NULL,
  alt_names text[] NOT NULL DEFAULT '{}',
  code text,
  city_id text REFERENCES locations(id),
  state text, country text NOT NULL DEFAULT 'IN',
  lat double precision, lon double precision,
  popularity int NOT NULL DEFAULT 0,
  hub_rank int,
  has_airport boolean NOT NULL DEFAULT false,
  has_major_station boolean NOT NULL DEFAULT false,
  source text NOT NULL,
  search_text text NOT NULL
);
CREATE INDEX locations_search_trgm ON locations USING gin (search_text gin_trgm_ops);
CREATE INDEX locations_code ON locations (code);
CREATE INDEX locations_city ON locations (city_id);

CREATE TABLE transfer_times (
  from_location_id text REFERENCES locations(id),
  to_location_id text REFERENCES locations(id),
  minutes int NOT NULL CHECK (minutes > 0),
  distance_km numeric(7,1),
  provenance text NOT NULL CHECK (provenance IN ('STATIC','ESTIMATED')),
  PRIMARY KEY (from_location_id, to_location_id)
);

CREATE TABLE providers (
  id text PRIMARY KEY,
  mode text NOT NULL CHECK (mode IN ('FLIGHT','TRAIN','BUS','HOTEL','ANY')),
  display_name text NOT NULL,
  capabilities text[] NOT NULL,
  is_simulated boolean NOT NULL,
  enabled boolean NOT NULL DEFAULT true,
  attribution text,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE trains (
  number text PRIMARY KEY,
  name text NOT NULL,
  train_type text,
  classes text[] NOT NULL DEFAULT '{}',
  running_days smallint,
  dataset_version text NOT NULL,
  timetable_year smallint
);

CREATE TABLE train_stops (
  train_number text REFERENCES trains(number) ON DELETE CASCADE,
  seq int NOT NULL,
  station_id text NOT NULL REFERENCES locations(id),
  arrival_time time, departure_time time,
  day_offset smallint NOT NULL DEFAULT 0,
  distance_km int,
  PRIMARY KEY (train_number, seq)
);
CREATE INDEX train_stops_station ON train_stops (station_id, train_number, seq);

CREATE TABLE hotels (
  id text PRIMARY KEY,
  city_id text NOT NULL REFERENCES locations(id),
  kind text NOT NULL CHECK (kind IN ('hotel','hostel','guest_house','motel')),
  name text NOT NULL,
  lat double precision NOT NULL, lon double precision NOT NULL,
  address text, website text, stars smallint,
  tags jsonb NOT NULL DEFAULT '{}',
  osm_version int, fetched_at timestamptz NOT NULL
);
CREATE INDEX hotels_city_kind ON hotels (city_id, kind);

-- Sessions and search --------------------------------------------------
CREATE TABLE app_sessions (
  id uuid PRIMARY KEY,
  token_hash bytea UNIQUE,                       -- D-001: nullable (Supabase-JWT sessions)
  user_id uuid,                                  -- D-001: Supabase auth user (sub)
  demo_mode boolean NOT NULL DEFAULT true,
  mode_changed_at timestamptz,
  preferences jsonb NOT NULL DEFAULT '{}',
  ip_hash bytea,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT session_has_identity CHECK (token_hash IS NOT NULL OR user_id IS NOT NULL)
);
CREATE UNIQUE INDEX app_sessions_user ON app_sessions (user_id) WHERE user_id IS NOT NULL;

CREATE TABLE search_sessions (
  id uuid PRIMARY KEY,
  session_id uuid NOT NULL REFERENCES app_sessions(id) ON DELETE CASCADE,
  is_demo boolean NOT NULL,
  trip_direction text NOT NULL DEFAULT 'outbound' CHECK (trip_direction IN ('outbound','return')),
  outbound_journey_id uuid,
  status text NOT NULL CHECK (status IN ('collecting','ready','searching','results','failed')),
  requirements jsonb NOT NULL DEFAULT '{}',
  requirements_version int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX search_sessions_owner ON search_sessions (session_id, created_at DESC);

CREATE TABLE chat_messages (
  id bigserial PRIMARY KEY,
  search_session_id uuid NOT NULL REFERENCES search_sessions(id) ON DELETE CASCADE,
  role text NOT NULL CHECK (role IN ('user','assistant','system')),
  content text NOT NULL,
  meta jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX chat_messages_session ON chat_messages (search_session_id, id);

CREATE TABLE search_runs (
  id uuid PRIMARY KEY,
  search_session_id uuid NOT NULL REFERENCES search_sessions(id) ON DELETE CASCADE,
  requirements_version int NOT NULL,
  requirements_snapshot jsonb NOT NULL,
  status text NOT NULL CHECK (status IN ('queued','running','completed','failed','stale')),
  progress jsonb NOT NULL DEFAULT '[]',
  stats jsonb NOT NULL DEFAULT '{}',
  error text,
  heartbeat_at timestamptz,
  started_at timestamptz, finished_at timestamptz
);
CREATE INDEX search_runs_session ON search_runs (search_session_id, started_at DESC);

CREATE TABLE journey_options (
  id uuid PRIMARY KEY,
  search_run_id uuid NOT NULL REFERENCES search_runs(id) ON DELETE CASCADE,
  rank int NOT NULL,
  label text CHECK (label IN ('recommended','cheapest','fastest','comfort','alternative')),
  signature text NOT NULL,
  score numeric(8,4) NOT NULL,
  cost_min_minor bigint NOT NULL, cost_max_minor bigint NOT NULL,
  duration_min int NOT NULL, transfers int NOT NULL,
  depart_at timestamptz, arrive_at timestamptz,
  risk_level text NOT NULL CHECK (risk_level IN ('SAFE','TIGHT','RISKY')),
  provenance_summary text NOT NULL,
  contains_simulated boolean NOT NULL,
  legs jsonb NOT NULL,
  reasons jsonb NOT NULL,
  derived_from_option_id uuid REFERENCES journey_options(id),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX journey_options_rank ON journey_options (search_run_id, rank) WHERE derived_from_option_id IS NULL;

-- Journeys and booking -------------------------------------------------
CREATE TABLE journeys (
  id uuid PRIMARY KEY,
  session_id uuid NOT NULL REFERENCES app_sessions(id) ON DELETE CASCADE,
  source_option_id uuid REFERENCES journey_options(id) ON DELETE SET NULL,
  parent_journey_id uuid REFERENCES journeys(id) ON DELETE SET NULL,
  is_demo boolean NOT NULL,
  title text NOT NULL,
  origin_id text NOT NULL REFERENCES locations(id),
  destination_id text NOT NULL REFERENCES locations(id),
  start_at timestamptz, end_at timestamptz,
  passengers int NOT NULL CHECK (passengers BETWEEN 1 AND 9),
  status text NOT NULL,
  version int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX journeys_owner ON journeys (session_id, created_at DESC);
ALTER TABLE search_sessions ADD CONSTRAINT search_sessions_outbound_fk
  FOREIGN KEY (outbound_journey_id) REFERENCES journeys(id) ON DELETE SET NULL;

CREATE TABLE journey_travellers (
  id uuid PRIMARY KEY,
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE,
  idx smallint NOT NULL,
  full_name text NOT NULL,
  age smallint CHECK (age BETWEEN 0 AND 120),
  traveller_type text NOT NULL CHECK (traveller_type IN ('adult','child','infant')),
  UNIQUE (journey_id, idx)
);

CREATE TABLE journey_legs (
  id uuid PRIMARY KEY,
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE,
  is_demo boolean NOT NULL,
  seq int NOT NULL,
  kind text NOT NULL CHECK (kind IN ('transport','stay')),
  mode text NOT NULL CHECK (mode IN ('FLIGHT','TRAIN','BUS','HOTEL','CAB')),
  offer_provider_id text NOT NULL REFERENCES providers(id),
  offer_snapshot jsonb NOT NULL,
  from_location_id text REFERENCES locations(id),
  to_location_id text REFERENCES locations(id),
  depart_at timestamptz, arrive_at timestamptz,
  price_min_minor bigint, price_max_minor bigint,
  provenance jsonb NOT NULL,
  booking_mode text NOT NULL CHECK (booking_mode IN ('SUPPLIER','SANDBOX','SIMULATED','HANDOFF','NONE')),
  handoff_url text,
  status text NOT NULL CHECK (status IN ('NOT_STARTED','AWAITING_INFO','AWAITING_APPROVAL','PROCESSING',
    'HANDOFF_REQUIRED','AWAITING_EXTERNAL_CONFIRMATION','CONFIRMED','FAILED','DISRUPTED',
    'CANCELLATION_PENDING_APPROVAL','CANCELLING','CANCELLED','CANCEL_FAILED','REPLACED')),
  active_booking_id uuid,
  is_active boolean NOT NULL DEFAULT true,
  replaced_by_leg_id uuid REFERENCES journey_legs(id),
  version int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT simulated_only_in_demo CHECK (booking_mode <> 'SIMULATED' OR is_demo)
);
CREATE UNIQUE INDEX journey_legs_active_seq ON journey_legs (journey_id, seq) WHERE is_active;

CREATE TABLE leg_dependencies (
  upstream_leg_id uuid REFERENCES journey_legs(id) ON DELETE CASCADE,
  downstream_leg_id uuid REFERENCES journey_legs(id) ON DELETE CASCADE,
  kind text NOT NULL CHECK (kind IN ('connection','check_in')),
  hub_location_id text REFERENCES locations(id),
  min_buffer_min int NOT NULL,
  PRIMARY KEY (upstream_leg_id, downstream_leg_id)
);

CREATE TABLE bookings (
  id uuid PRIMARY KEY,
  leg_id uuid NOT NULL REFERENCES journey_legs(id) ON DELETE CASCADE,
  attempt_no int NOT NULL,
  executor_provider_id text REFERENCES providers(id),
  idempotency_key text NOT NULL UNIQUE,
  status text NOT NULL CHECK (status IN ('PROCESSING','UNKNOWN','AWAITING_EXTERNAL_CONFIRMATION','CONFIRMED','FAILED',
    'CANCELLING','CANCELLED','CANCEL_FAILED','SUPERSEDED')),
  confirmation_source text CHECK (confirmation_source IN ('SUPPLIER','SANDBOX','SIMULATED','USER_REPORTED')),
  supplier_ref text,
  amount_minor bigint,
  price_basis jsonb NOT NULL DEFAULT '{}',
  fare_rules jsonb NOT NULL DEFAULT '{}',
  last_error jsonb,
  requested_at timestamptz NOT NULL DEFAULT now(),
  confirmed_at timestamptz, cancelled_at timestamptz,
  version int NOT NULL DEFAULT 0,
  UNIQUE (leg_id, attempt_no),
  CONSTRAINT confirmed_has_source CHECK (status <> 'CONFIRMED' OR confirmation_source IS NOT NULL)
);
CREATE UNIQUE INDEX bookings_supplier_ref ON bookings (leg_id, supplier_ref) WHERE supplier_ref IS NOT NULL;
ALTER TABLE journey_legs ADD CONSTRAINT legs_active_booking_fk FOREIGN KEY (active_booking_id) REFERENCES bookings(id);

CREATE TABLE saga_executions (
  id uuid PRIMARY KEY,
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE,
  kind text NOT NULL CHECK (kind IN ('BOOK','RECOVERY','CANCEL')),
  status text NOT NULL CHECK (status IN ('RUNNING','PAUSED','RECOVERY_NEEDED','COMPLETED','COMPENSATED','FAILED','SUPERSEDED')),
  trigger jsonb NOT NULL DEFAULT '{}',
  version int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_active_saga_per_journey ON saga_executions (journey_id)
  WHERE status IN ('RUNNING','PAUSED','RECOVERY_NEEDED');

CREATE TABLE approvals (
  id uuid PRIMARY KEY,
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE,
  saga_id uuid REFERENCES saga_executions(id),
  kind text NOT NULL CHECK (kind IN ('CANCEL_CONFIRMED','PRICE_INCREASE','RECOVERY_PLAN')),
  summary jsonb NOT NULL,
  payload_hash text NOT NULL,
  status text NOT NULL CHECK (status IN ('PENDING','APPROVED','REJECTED','EXPIRED','VOIDED')),
  expires_at timestamptz NOT NULL,
  decided_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX approvals_pending ON approvals (journey_id) WHERE status = 'PENDING';

CREATE TABLE saga_steps (
  id uuid PRIMARY KEY,
  saga_id uuid NOT NULL REFERENCES saga_executions(id) ON DELETE CASCADE,
  seq int NOT NULL,
  action text NOT NULL CHECK (action IN ('BOOK_LEG','CANCEL_BOOKING','RECONCILE_STATUS','REQUOTE_LEG')),
  leg_id uuid REFERENCES journey_legs(id),
  booking_id uuid REFERENCES bookings(id),
  is_compensation boolean NOT NULL DEFAULT false,
  compensates_step_id uuid REFERENCES saga_steps(id),
  approval_id uuid REFERENCES approvals(id),
  idempotency_key text NOT NULL UNIQUE,
  status text NOT NULL CHECK (status IN ('PENDING','WAITING_APPROVAL','RUNNING','UNKNOWN','RECONCILING','SUCCEEDED',
    'FAILED','SKIPPED','NEEDS_ATTENTION')),
  attempts int NOT NULL DEFAULT 0,
  max_attempts int NOT NULL DEFAULT 3,
  next_attempt_at timestamptz NOT NULL DEFAULT now(),
  lease_until timestamptz,
  result jsonb, error jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (saga_id, seq)
);
CREATE INDEX saga_steps_due ON saga_steps (next_attempt_at) WHERE status IN ('PENDING','RECONCILING','UNKNOWN','RUNNING');

CREATE TABLE booking_events (
  id bigserial PRIMARY KEY,
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE,
  leg_id uuid, booking_id uuid, saga_id uuid, saga_step_id uuid,
  type text NOT NULL,
  from_status text, to_status text,
  actor text NOT NULL CHECK (actor IN ('user','system','supplier','simulator','demo_injector')),
  payload jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX booking_events_journey ON booking_events (journey_id, id);

CREATE TABLE recovery_cases (
  id uuid PRIMARY KEY,
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE,
  saga_id uuid REFERENCES saga_executions(id),
  trigger_event_id bigint REFERENCES booking_events(id),
  status text NOT NULL CHECK (status IN ('OPEN','OPTIONS_READY','AWAITING_APPROVAL','EXECUTING','RESOLVED','ABANDONED')),
  options jsonb NOT NULL DEFAULT '[]',
  options_generated_at timestamptz,
  recommendation_text text,
  chosen_option_id text,
  approval_id uuid REFERENCES approvals(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_open_case_per_journey ON recovery_cases (journey_id) WHERE status NOT IN ('RESOLVED','ABANDONED');

-- Operations -----------------------------------------------------------
CREATE TABLE api_idempotency (
  session_id uuid NOT NULL REFERENCES app_sessions(id) ON DELETE CASCADE,
  key text NOT NULL,
  endpoint text NOT NULL,
  request_hash text NOT NULL,
  status_code int,
  response_body jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (session_id, key)
);

CREATE TABLE sim_ledger (
  idempotency_key text PRIMARY KEY,
  provider_id text NOT NULL REFERENCES providers(id),
  operation text NOT NULL CHECK (operation IN ('book','cancel')),
  client_reference text NOT NULL,
  status text NOT NULL CHECK (status IN ('CONFIRMED','REJECTED','CANCELLED','CANCEL_REJECTED')),
  supplier_ref text,
  payload jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX sim_ledger_client ON sim_ledger (client_reference);

CREATE TABLE provider_cache (
  cache_key text PRIMARY KEY,
  provider_id text NOT NULL,
  query jsonb NOT NULL,
  response jsonb NOT NULL,
  fetched_at timestamptz NOT NULL,
  expires_at timestamptz NOT NULL
);
CREATE INDEX provider_cache_expiry ON provider_cache (expires_at);

CREATE TABLE usage_counters (
  scope text NOT NULL,
  key text NOT NULL,
  window_start timestamptz NOT NULL,
  count int NOT NULL DEFAULT 0,
  PRIMARY KEY (scope, key, window_start)
);

CREATE TABLE notifications (
  id bigserial PRIMARY KEY,
  session_id uuid NOT NULL REFERENCES app_sessions(id) ON DELETE CASCADE,
  journey_id uuid REFERENCES journeys(id) ON DELETE CASCADE,
  kind text NOT NULL, severity text NOT NULL CHECK (severity IN ('info','warning','critical')),
  title text NOT NULL, body text NOT NULL,
  is_demo boolean NOT NULL,
  read_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX notifications_unread ON notifications (session_id, created_at DESC) WHERE read_at IS NULL;

CREATE TABLE demo_scenarios (
  id text PRIMARY KEY,
  title text NOT NULL, description text NOT NULL,
  setup jsonb NOT NULL,
  faults jsonb NOT NULL,
  sort_order int NOT NULL DEFAULT 0
);

CREATE TABLE demo_faults (
  id uuid PRIMARY KEY,
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE,
  target jsonb NOT NULL,
  fault_type text NOT NULL CHECK (fault_type IN ('REJECT','TIMEOUT_THEN_CONFIRM','TIMEOUT_THEN_FAIL','DUPLICATE_CONFIRM',
    'CANCEL_FAIL','PRICE_CHANGED','DISRUPT_AFTER_CONFIRM')),
  params jsonb NOT NULL DEFAULT '{}',
  remaining_uses int NOT NULL DEFAULT 1,
  due_at timestamptz,
  fired_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX demo_faults_due ON demo_faults (journey_id, due_at) WHERE fired_at IS NULL;

-- RAG ------------------------------------------------------------------
CREATE TABLE policy_documents (
  id uuid PRIMARY KEY,
  slug text NOT NULL UNIQUE,
  title text NOT NULL, publisher text NOT NULL,
  doc_type text NOT NULL,
  content_kind text NOT NULL CHECK (content_kind IN ('summary','verbatim_public')),
  source_url text NOT NULL,
  version_label text NOT NULL,
  fetched_at date NOT NULL,
  content_hash text NOT NULL,
  is_active boolean NOT NULL DEFAULT true
);

CREATE TABLE policy_chunks (
  id uuid PRIMARY KEY,
  document_id uuid NOT NULL REFERENCES policy_documents(id) ON DELETE CASCADE,
  chunk_index int NOT NULL,
  heading_path text NOT NULL,
  content text NOT NULL,
  embedding vector(768),
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', heading_path || ' ' || content)) STORED,
  UNIQUE (document_id, chunk_index)
);
CREATE INDEX policy_chunks_embedding ON policy_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX policy_chunks_tsv ON policy_chunks USING gin (tsv);

-- D-001: lock down Supabase Data API (PostgREST) — RLS on, no policies, no grants to API roles.
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = current_schema() LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t.tablename);
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
      EXECUTE format('REVOKE ALL ON TABLE %I FROM anon', t.tablename);
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
      EXECUTE format('REVOKE ALL ON TABLE %I FROM authenticated', t.tablename);
    END IF;
  END LOOP;
END $$;
