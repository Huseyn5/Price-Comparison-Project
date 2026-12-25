"""The scraper. Run it beside the API:  python worker.py

Each store has its own thread and asks for one page at a time. Whenever a thread is free it
takes the most useful task: something a visitor is waiting for, then missing pictures, then a
daily refresh of the store's product list, then ageing prices, then products we don't know yet.
"""
import argparse
import logging
import queue
import sys
import threading
import time

import requests

import config
import images
import ingest
import jobs
from db import connect, init_db, now
from stores import STORES
from stores.base import Blocked, Gone, NotAllowed

log = logging.getLogger("worker")
ALIVE_SECONDS = 15


class StoreWorker(threading.Thread):
    def __init__(self, store, stop):
        super().__init__(name=store.slug, daemon=True)
        self.store, self.stop = store, stop
        self.urgent = queue.Queue()  # (job id, url)

    def run(self):
        while not self.stop.is_set():
            try:
                if not self.tick():
                    self.stop.wait(1)
            except Exception:
                log.exception("%s: unexpected error", self.store.slug)
                self.stop.wait(5)

    def tick(self):
        """Do one task. Returns False when there is nothing to do."""
        try:
            job_id, url = self.urgent.get_nowait()
        except queue.Empty:
            return self.background()
        found = False
        try:
            found = self.check(url)
        finally:  # whatever happens, the visitor's progress bar must reach the end
            with connect() as conn:
                jobs.step(conn, job_id, found)
        return True

    def background(self):
        with connect() as conn:
            store = conn.execute("SELECT * FROM stores WHERE slug = ?", (self.store.slug,)).fetchone()
            if store["paused_until"] > now():
                return False
            # Each thread fetches only pictures hosted by its own store.
            prefixes = [f"https://{h}/%" for h in (*self.store.hosts, *self.store.image_hosts)]
            picture = conn.execute(
                "SELECT id, image_source FROM products WHERE image_key = '' AND image_failed_at = 0 "
                f"AND offer_count > 0 AND ({' OR '.join(['image_source LIKE ?'] * len(prefixes))}) "
                "ORDER BY updated_at DESC LIMIT 1", prefixes,
            ).fetchone()
            url = None if picture else self.next_url(conn, store["id"])
        if picture:
            return self.fetch_image(picture["id"], picture["image_source"])
        if store["index_updated_at"] < now() - config.INDEX_FRESH:
            return self.refresh_index()
        if url:
            self.check(url)
            return True
        return False

    def next_url(self, conn, store_id):
        due = conn.execute(
            "SELECT o.url FROM offers o JOIN products p ON p.id = o.product_id "
            "WHERE o.store_id = ? AND o.status IN ('live', 'review') "
            "AND o.tried_at < ? - CASE WHEN p.last_viewed > ? THEN ? ELSE ? END "
            "ORDER BY p.last_viewed > ? DESC, o.tried_at LIMIT 1",
            (store_id, now(), now() - 7 * 24 * config.HOUR, config.POPULAR_FRESH, config.DEFAULT_FRESH,
             now() - 7 * 24 * config.HOUR),
        ).fetchone()
        if due:
            return due["url"]
        # Fill each category evenly, starting with models that several stores sell.
        new = conn.execute(
            "SELECT c.url FROM catalog_urls c JOIN categories k ON k.slug = c.category "
            "LEFT JOIN (SELECT category, COUNT(*) n FROM catalog_urls WHERE store_id = ? AND tried_at > 0 "
            "           GROUP BY category) t ON t.category = c.category "
            "WHERE c.store_id = ? AND c.tried_at = 0 AND c.category NOT IN ('accessories', 'other') "
            "AND c.title NOT LIKE 'used %' AND COALESCE(t.n, 0) < ? ORDER BY COALESCE(t.n, 0), k.position, c.shared DESC, c.rank DESC LIMIT 1",
            (store_id, store_id, config.SEED_PER_CATEGORY),
        ).fetchone()
        return new["url"] if new else None

    def check(self, url):
        """Open one product page and save it. Returns True when it produced a usable price."""
        gone = False
        try:
            listing = self.store.fetch(url)
            gone = listing["url"] != url  # moved: the new address replaces the old one
            with connect() as conn:
                product_id = ingest.save_listing(conn, self.store.slug, listing)
            log.info("%s: $%.2f %s", self.store.slug, listing["price"] / 100, listing["name"][:70])
            return product_id is not None
        except Gone:
            gone = True
        except Blocked as e:
            self.pause(e)
        except (NotAllowed, requests.RequestException) as e:
            log.warning("%s: %s", self.store.slug, e)
        finally:
            with connect() as conn:
                ingest.mark_tried(conn, url, gone)
        return False

    def pause(self, error):
        log.warning("%s refused us (%s). Leaving it alone for a while.", self.store.slug, error)
        with connect() as conn:
            ingest.pause_store(conn, self.store.slug)

    def refresh_index(self):
        try:
            entries = list(self.store.index())
        except (Blocked, Gone, NotAllowed, requests.RequestException) as e:
            self.pause(e)
            return False
        with connect() as conn:
            count = ingest.save_index(conn, self.store, entries)
            if not count:
                ingest.pause_store(conn, self.store.slug)
        log.info("%s: %d product links", self.store.slug, count)
        return True

    def fetch_image(self, product_id, source):
        key = ""
        try:
            data = self.store.client.get(source).content
            key = images.save(source, data)
        except Blocked as e:
            log.warning("%s: picture refused (%s)", self.store.slug, e)
        except Exception as e:  # damaged files raise many different errors; none matter to prices
            log.warning("%s: picture skipped (%s)", self.store.slug, e)
        with connect() as conn:
            conn.execute(
                "UPDATE products SET image_key = ?, image_failed_at = ? WHERE id = ?",
                (key, 0 if key else now(), product_id),
            )
        return True


def dispatch(workers):
    """Hand the next waiting job to the store threads."""
    with connect() as conn:
        job = jobs.claim(conn)
        if not job:
            return False
        urls = jobs.urls_for(conn, job)
        jobs.start(conn, job["id"], len(urls))
    log.info("%s %r: %d pages to check", job["kind"], job["payload"], len(urls))
    for slug, url in urls:
        workers[slug].urgent.put((job["id"], url))
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--minutes", type=float, help="stop after this long (default: keep running)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    init_db()
    with connect() as conn:
        row = conn.execute("SELECT heartbeat FROM worker_state").fetchone()
        if row and row["heartbeat"] > now() - ALIVE_SECONDS:
            sys.exit("Another worker is already running (or stopped seconds ago; try again shortly).")
        jobs.reset(conn)

    stop = threading.Event()
    workers = {slug: StoreWorker(store, stop) for slug, store in STORES.items()}
    for w in workers.values():
        w.start()
    log.info("Worker started. Press Ctrl+C to stop.")
    end = time.monotonic() + args.minutes * 60 if args.minutes else float("inf")
    try:
        while time.monotonic() < end:
            with connect() as conn:
                conn.execute("INSERT OR REPLACE INTO worker_state(id, heartbeat) VALUES (1, ?)", (now(),))
            if not dispatch(workers):
                time.sleep(1)
    except KeyboardInterrupt:
        pass
    stop.set()
    for w in workers.values():
        w.join(timeout=10)
    with connect() as conn:
        conn.execute("UPDATE worker_state SET heartbeat = 0")
    log.info("Worker stopped.")


if __name__ == "__main__":
    main()
