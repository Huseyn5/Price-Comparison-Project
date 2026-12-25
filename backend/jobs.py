"""The queue between the website and the scraper. The API adds jobs, the worker takes them."""
import config
import matching
from db import fts_query, now


def as_dict(row):
    return {k: row[k] for k in ("id", "status", "done", "total", "found", "error")}


def get(conn, job_id):
    row = conn.execute("SELECT * FROM scrape_jobs WHERE id = ?", (job_id,)).fetchone()
    return as_dict(row) if row else None


def request(conn, kind, payload):
    """Queue a check, or return the recent job that already covers it. None when the queue is full."""
    conn.execute("BEGIN IMMEDIATE")  # two people searching at once must not queue it twice
    row = conn.execute(
        "SELECT * FROM scrape_jobs WHERE kind = ? AND payload = ? AND status != 'failed' "
        "AND created_at > ? ORDER BY id DESC LIMIT 1",
        (kind, payload, now() - config.SEARCH_FRESH),
    ).fetchone()
    if row:
        return as_dict(row)
    waiting = conn.execute("SELECT COUNT(*) FROM scrape_jobs WHERE status = 'pending'").fetchone()[0]
    if waiting >= config.MAX_PENDING_JOBS:
        return None
    job_id = conn.execute(
        "INSERT INTO scrape_jobs(kind, payload, created_at) VALUES (?, ?, ?)", (kind, payload, now())
    ).lastrowid
    return get(conn, job_id)


def reset(conn):
    """After a restart: resume recent jobs, drop ones nobody is waiting for any more."""
    conn.execute(
        "UPDATE scrape_jobs SET status = CASE WHEN created_at > ? THEN 'pending' ELSE 'failed' END, "
        "done = 0, total = 0, found = 0 WHERE status IN ('pending', 'running')", (now() - 600,),
    )


def claim(conn):
    row = conn.execute("SELECT * FROM scrape_jobs WHERE status = 'pending' ORDER BY id LIMIT 1").fetchone()
    if row:
        conn.execute(
            "UPDATE scrape_jobs SET status = 'running', started_at = ? WHERE id = ?", (now(), row["id"])
        )
    return row


def start(conn, job_id, total):
    conn.execute("UPDATE scrape_jobs SET total = ? WHERE id = ?", (total, job_id))
    finish_if_done(conn, job_id)


def step(conn, job_id, found):
    conn.execute(
        "UPDATE scrape_jobs SET done = done + 1, found = found + ? WHERE id = ?", (int(found), job_id)
    )
    finish_if_done(conn, job_id)


def finish_if_done(conn, job_id):
    conn.execute(
        "UPDATE scrape_jobs SET status = 'done', finished_at = ? WHERE id = ? AND done >= total",
        (now(), job_id),
    )


def urls_for(conn, job):
    """Which pages a job should open, as (store slug, url)."""
    if job["kind"] == "product":
        rows = conn.execute(
            "SELECT s.slug, o.url FROM offers o JOIN stores s ON s.id = o.store_id "
            "WHERE o.product_id = ? AND o.status IN ('live', 'review') AND o.tried_at < ? "
            "AND s.paused_until < ?",
            (int(job["payload"]), now() - config.SEARCH_FRESH, now()),
        )
        return [tuple(r) for r in rows]

    match = fts_query(job["payload"])
    if not match:
        return []
    wants_accessory = matching.is_accessory(job["payload"])
    picked = []
    for store in conn.execute("SELECT id, slug FROM stores WHERE paused_until < ?", (now(),)).fetchall():
        rows = conn.execute(
            "SELECT c.url FROM catalog_fts f JOIN catalog_urls c ON c.id = f.rowid "
            "LEFT JOIN offers o ON o.url = c.url AND o.status = 'live' "
            "WHERE catalog_fts MATCH ? AND c.store_id = ? AND (c.category = 'accessories') <= ? "
            # A page that gave us nothing last time gets a week's rest.
            "AND c.tried_at < CASE WHEN o.id IS NULL THEN ? ELSE ? END "
            "ORDER BY (c.category = 'accessories') = ? DESC, c.category = 'other', c.shared DESC, "
            "c.rank DESC LIMIT ?",
            (match, store["id"], wants_accessory, now() - 7 * 24 * config.HOUR,
             now() - config.SEARCH_FRESH, wants_accessory, config.SEARCH_URLS_PER_STORE),
        )
        picked += [(store["slug"], r["url"]) for r in rows]
    return picked
