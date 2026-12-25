"""SQLite connection and schema. Prices are whole cents, times are unix seconds."""
import sqlite3
import time
from contextlib import contextmanager

import config

CATEGORIES = [
    ("laptops", "Laptops"),
    ("phones", "Phones"),
    ("tablets", "Tablets"),
    ("smartwatches", "Smartwatches"),
    ("monitors", "Monitors"),
    ("headphones", "Headphones"),
    ("speakers", "Speakers"),
    ("cameras", "Cameras"),
    ("graphics-cards", "Graphics cards"),
    ("storage", "Storage"),
    ("accessories", "Accessories"),
    ("other", "Other"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS stores (
    id INTEGER PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    index_updated_at INTEGER NOT NULL DEFAULT 0,
    paused_until INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    position INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    brand TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT '',
    gtin TEXT NOT NULL DEFAULT '',
    name_key TEXT NOT NULL DEFAULT '',
    condition TEXT NOT NULL DEFAULT 'new',
    category_id INTEGER NOT NULL REFERENCES categories(id),
    image_source TEXT NOT NULL DEFAULT '',
    image_key TEXT NOT NULL DEFAULT '',
    image_failed_at INTEGER NOT NULL DEFAULT 0,
    -- Summary of the live offers, kept up to date so listing and sorting stay fast.
    best_price INTEGER,
    regular_price INTEGER,
    discount INTEGER NOT NULL DEFAULT 0,
    offer_count INTEGER NOT NULL DEFAULT 0,
    in_stock INTEGER NOT NULL DEFAULT 0,
    last_viewed INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS products_category ON products(category_id, offer_count);
CREATE INDEX IF NOT EXISTS products_price ON products(best_price);
CREATE INDEX IF NOT EXISTS products_gtin ON products(gtin) WHERE gtin != '';
CREATE INDEX IF NOT EXISTS products_model ON products(model) WHERE model != '';
CREATE INDEX IF NOT EXISTS products_name_key ON products(name_key) WHERE name_key != '';

CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    store_id INTEGER NOT NULL REFERENCES stores(id),
    url TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    price INTEGER NOT NULL,
    regular_price INTEGER,
    currency TEXT NOT NULL DEFAULT 'CAD',
    availability TEXT NOT NULL DEFAULT 'unknown',   -- in_stock | out_of_stock | unknown
    matched_by TEXT NOT NULL DEFAULT 'new',         -- gtin | model | name | new
    status TEXT NOT NULL DEFAULT 'live',            -- live | review | rejected | gone
    review_reason TEXT NOT NULL DEFAULT '',
    checked_at INTEGER NOT NULL,
    tried_at INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS offers_product ON offers(product_id, status);
CREATE INDEX IF NOT EXISTS offers_product_store ON offers(product_id, store_id);
CREATE INDEX IF NOT EXISTS offers_due ON offers(store_id, status, tried_at);

CREATE TABLE IF NOT EXISTS price_history (
    id INTEGER PRIMARY KEY,
    offer_id INTEGER NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    price INTEGER NOT NULL,
    recorded_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS history_offer ON price_history(offer_id, recorded_at);

-- Every product link the stores publish in their sitemaps. Searches run against this.
CREATE TABLE IF NOT EXISTS catalog_urls (
    id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(id),
    url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    shared INTEGER NOT NULL DEFAULT 0,      -- same model number seen at another store
    rank INTEGER NOT NULL DEFAULT 0,        -- higher is newer
    seen_at INTEGER NOT NULL,
    tried_at INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS catalog_seed ON catalog_urls(store_id, category, tried_at, shared, rank);

CREATE TABLE IF NOT EXISTS scrape_jobs (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,                     -- search | product
    payload TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending', -- pending | running | done | failed
    done INTEGER NOT NULL DEFAULT 0,
    total INTEGER NOT NULL DEFAULT 0,
    found INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL,
    started_at INTEGER,
    finished_at INTEGER
);
CREATE INDEX IF NOT EXISTS jobs_lookup ON scrape_jobs(kind, payload, created_at);
CREATE INDEX IF NOT EXISTS jobs_status ON scrape_jobs(status);

CREATE TABLE IF NOT EXISTS worker_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    heartbeat INTEGER NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS products_fts USING fts5(
    name, brand, model, content='products', content_rowid='id', tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS products_ai AFTER INSERT ON products BEGIN
    INSERT INTO products_fts(rowid, name, brand, model) VALUES (new.id, new.name, new.brand, new.model);
END;
CREATE TRIGGER IF NOT EXISTS products_ad AFTER DELETE ON products BEGIN
    INSERT INTO products_fts(products_fts, rowid, name, brand, model)
    VALUES ('delete', old.id, old.name, old.brand, old.model);
END;
CREATE TRIGGER IF NOT EXISTS products_au AFTER UPDATE OF name, brand, model ON products BEGIN
    INSERT INTO products_fts(products_fts, rowid, name, brand, model)
    VALUES ('delete', old.id, old.name, old.brand, old.model);
    INSERT INTO products_fts(rowid, name, brand, model) VALUES (new.id, new.name, new.brand, new.model);
END;

CREATE VIRTUAL TABLE IF NOT EXISTS catalog_fts USING fts5(
    title, content='catalog_urls', content_rowid='id', tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS catalog_ai AFTER INSERT ON catalog_urls BEGIN
    INSERT INTO catalog_fts(rowid, title) VALUES (new.id, new.title);
END;
CREATE TRIGGER IF NOT EXISTS catalog_ad AFTER DELETE ON catalog_urls BEGIN
    INSERT INTO catalog_fts(catalog_fts, rowid, title) VALUES ('delete', old.id, old.title);
END;
CREATE TRIGGER IF NOT EXISTS catalog_au AFTER UPDATE OF title ON catalog_urls BEGIN
    INSERT INTO catalog_fts(catalog_fts, rowid, title) VALUES ('delete', old.id, old.title);
    INSERT INTO catalog_fts(rowid, title) VALUES (new.id, new.title);
END;
"""


def now():
    return int(time.time())


def open_db():
    conn = sqlite3.connect(config.DATABASE, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


@contextmanager
def connect():
    """One transaction: commits on success, rolls back on error, always closes."""
    conn = open_db()
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    from stores import STORES

    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")  # lets the API read while the worker writes
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT INTO categories(slug, name, position) VALUES (?, ?, ?) "
            "ON CONFLICT(slug) DO UPDATE SET name = excluded.name, position = excluded.position",
            [(slug, name, i) for i, (slug, name) in enumerate(CATEGORIES)],
        )
        conn.executemany(
            "INSERT INTO stores(slug, name, url) VALUES (?, ?, ?) "
            "ON CONFLICT(slug) DO UPDATE SET name = excluded.name, url = excluded.url",
            [(s.slug, s.name, s.url) for s in STORES.values()],
        )


def fts_query(text):
    """Turn free text into a safe FTS5 query: every word must match, as a prefix."""
    words = "".join(c if c.isalnum() else " " for c in text).split()
    # Dropping a final "s" lets "laptops" find "laptop"; the prefix match covers the reverse.
    words = [w[:-1] if len(w) > 3 and w.lower().endswith("s") else w for w in words]
    return " ".join(f'"{w}"*' for w in words[:12])
