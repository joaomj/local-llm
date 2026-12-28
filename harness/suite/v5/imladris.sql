-- Imladris's schema and index triggers, copied from imladris src/imladris/store.py (commit 45bdc9e).
CREATE TABLE IF NOT EXISTS items (
    id        INTEGER PRIMARY KEY,
    source    TEXT NOT NULL,   -- finrod, x, web, paper
    source_id TEXT NOT NULL,   -- the source's own ID: message number, post ID, or URL
    author    TEXT NOT NULL CHECK (author IN ('me', 'finrod', 'other')),
    at        TEXT NOT NULL,   -- when it was said or published, ISO 8601 UTC
    seen_at   TEXT NOT NULL,   -- when the owner saved or received it, ISO 8601 UTC
    thread    TEXT,            -- the conversation, X thread, or paper it belongs to
    labels    TEXT NOT NULL DEFAULT '[]',  -- JSON array, such as X folder names
    title     TEXT,
    url       TEXT,
    text      TEXT NOT NULL,
    raw       TEXT,            -- the source's payload as JSON
    sha256    TEXT NOT NULL,   -- of title, url, labels, and text
    client    TEXT,            -- the token that wrote the row, set by the server
    UNIQUE (source, source_id, sha256)
);
CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
    title, text, content = 'items', content_rowid = 'id',
    tokenize = 'trigram remove_diacritics 1'
);
-- The newest version of each item.
CREATE VIEW IF NOT EXISTS latest AS
SELECT * FROM items WHERE id IN (SELECT max(id) FROM items GROUP BY source, source_id);
CREATE TRIGGER IF NOT EXISTS items_fts_insert AFTER INSERT ON items BEGIN
    INSERT INTO items_fts (rowid, title, text) VALUES (new.id, new.title, new.text);
END;
CREATE TRIGGER IF NOT EXISTS items_fts_delete AFTER DELETE ON items BEGIN
    INSERT INTO items_fts (items_fts, rowid, title, text)
    VALUES ('delete', old.id, old.title, old.text);
END;
