CREATE SCHEMA catalog;
CREATE SCHEMA playlist;
CREATE SCHEMA statistics;

CREATE TABLE catalog.tracks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title varchar(120) NOT NULL CHECK (length(title)>0),
    artist varchar(120) NOT NULL CHECK (length(artist)>0),
    genre varchar(60) NOT NULL CHECK (length(genre)>0),
    duration_seconds integer NOT NULL CHECK (duration_seconds BETWEEN 1 AND 36000)
);
CREATE TABLE playlist.playlists (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(120) NOT NULL CHECK (length(name)>0)
);
CREATE TABLE playlist.playlist_tracks (
    playlist_id bigint NOT NULL REFERENCES playlist.playlists(id) ON DELETE CASCADE,
    track_id bigint NOT NULL,
    title_snapshot varchar(120) NOT NULL,
    PRIMARY KEY (playlist_id,track_id)
);
CREATE TABLE playlist.outbox (
    event_id uuid PRIMARY KEY,
    payload jsonb NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz
);
CREATE INDEX outbox_pending ON playlist.outbox(occurred_at) WHERE published_at IS NULL;
CREATE TABLE statistics.processed_events (
    event_id uuid PRIMARY KEY,
    processed_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE statistics.track_stats (
    track_id bigint PRIMARY KEY,
    additions bigint NOT NULL CHECK (additions >= 0)
);

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA catalog TO catalog_app;
GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA catalog TO catalog_app;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA catalog TO catalog_app;
GRANT USAGE ON SCHEMA playlist TO playlist_app;
GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA playlist TO playlist_app;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA playlist TO playlist_app;
GRANT USAGE ON SCHEMA statistics TO worker_app,catalog_app;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA statistics TO worker_app;
GRANT SELECT ON statistics.track_stats TO catalog_app;

INSERT INTO catalog.tracks(title,artist,genre,duration_seconds) VALUES
('Northern Lights','Demo Ensemble','Ambient',215),
('Circuit Breaker','Demo Ensemble','Electronic',189),
('Quiet Morning','Study Trio','Jazz',246);
