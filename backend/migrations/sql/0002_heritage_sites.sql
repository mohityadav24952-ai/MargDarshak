-- D-015: heritage visual library (ASI monuments + Wikimedia Commons attribution). Reference data only:
-- no user data, provenance STATIC. Images are attribution records (URLs), never stored binaries.
CREATE TABLE heritage_sites (
  id text PRIMARY KEY,                               -- dataset entity_uid, e.g. asi:AGRUP028_13
  name text NOT NULL,                                -- display name (Wikidata label, else ASI name)
  asi_name text NOT NULL,                            -- name exactly as in the ASI list
  location text, district text, state text, asi_circle text,
  lat double precision NOT NULL, lon double precision NOT NULL,
  city_id text REFERENCES locations(id),             -- nearest seeded city within 60 km
  city_distance_km numeric(6,1),
  category text NOT NULL,
  wikidata_id text UNIQUE,
  asi_monument_id text,
  commons_category text,
  is_unesco boolean NOT NULL DEFAULT false,
  sitelinks int NOT NULL DEFAULT 0,
  prominence_rank int NOT NULL,
  images jsonb NOT NULL DEFAULT '[]',                -- [{image_url, thumbnail_url, author, license, ...}]
  provenance text NOT NULL DEFAULT 'STATIC' CHECK (provenance = 'STATIC'),
  source text NOT NULL,
  search_text text NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX heritage_sites_city ON heritage_sites (city_id, prominence_rank);
CREATE INDEX heritage_sites_state ON heritage_sites (state, prominence_rank);
CREATE INDEX heritage_sites_search_trgm ON heritage_sites USING gin (search_text gin_trgm_ops);

ALTER TABLE heritage_sites ENABLE ROW LEVEL SECURITY;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    REVOKE ALL ON TABLE heritage_sites FROM anon;
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    REVOKE ALL ON TABLE heritage_sites FROM authenticated;
  END IF;
END $$;
