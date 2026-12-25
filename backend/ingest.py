"""Save what the worker finds: match listings to products, track prices, keep summaries."""
import re
from urllib.parse import urlsplit

import config
import matching
from db import now
from stores import STORES


def category_of(store, hint, name):
    category = hint or matching.classify(name)
    return category if store.categories is None or category in store.categories else "other"


def model_candidates(title):
    """Model numbers usually end a product link, split by dashes: try the last few words joined."""
    words = re.findall(r"[a-z0-9]+", title.lower())
    for n in range(1, 5):
        joined = "".join(words[-n:])
        if 7 <= len(joined) <= 24 and re.search(r"\d", joined) and re.search(r"[a-z]", joined):
            yield joined


def save_index(conn, store, entries):
    """Replace a store's list of product links and flag models that other stores sell too."""
    store_id = conn.execute("SELECT id FROM stores WHERE slug = ?", (store.slug,)).fetchone()[0]
    stamp, rows = now(), []
    for rank, (url, title, category) in enumerate(entries):
        rows.append((store_id, url, title, category_of(store, category, title.split(" | ")[0]), rank, stamp))
    if not rows:
        return 0  # an empty sitemap is a store problem, not a reason to forget everything
    conn.executemany(
        "INSERT INTO catalog_urls(store_id, url, title, category, rank, seen_at) VALUES (?,?,?,?,?,?) "
        "ON CONFLICT(url) DO UPDATE SET title = excluded.title, category = excluded.category, "
        "rank = excluded.rank, seen_at = excluded.seen_at",
        rows,
    )
    conn.execute("DELETE FROM catalog_urls WHERE store_id = ? AND seen_at < ?", (store_id, stamp))
    conn.execute("UPDATE stores SET index_updated_at = ? WHERE id = ?", (stamp, store_id))
    mark_shared(conn)
    return len(rows)


def mark_shared(conn):
    by_model = {}
    for row in conn.execute("SELECT id, store_id, title FROM catalog_urls WHERE category != 'accessories'"):
        for model in model_candidates(row["title"]):
            by_model.setdefault(model, []).append((row["store_id"], row["id"]))
    shared = {
        url_id
        for urls in by_model.values()
        if len({store for store, _ in urls}) > 1
        for _, url_id in urls
    }
    conn.execute("UPDATE catalog_urls SET shared = 0 WHERE shared = 1")
    conn.executemany("UPDATE catalog_urls SET shared = 1 WHERE id = ?", [(i,) for i in shared])


def save_listing(conn, store_slug, listing):
    """Store one parsed product page. Returns the product id, or None when it was turned away."""
    store = conn.execute("SELECT id FROM stores WHERE slug = ?", (store_slug,)).fetchone()
    if urlsplit(listing["url"]).hostname not in STORES[store_slug].hosts:
        return None
    if matching.is_carrier_plan(listing["name"]):
        return None  # phone prices tied to a contract cannot be compared

    category = category_of(STORES[store_slug], listing["category"], listing["name"])
    listing = {
        **listing,
        "store_id": store["id"],
        "gtin": matching.clean_gtin(listing["gtin"]),
        "model": matching.clean_model(listing["model"]),
        "condition": matching.condition(listing["name"]),
        "name_key": matching.name_key(listing["brand"], listing["name"]),
    }
    regular = listing["regular_price"]
    if not regular or regular <= listing["price"]:
        regular = None
    stamp = now()

    offer = conn.execute("SELECT * FROM offers WHERE url = ?", (listing["url"],)).fetchone()
    if offer:
        product_id, matched_by = offer["product_id"], offer["matched_by"]
    else:
        product_id, matched_by = matching.find_product(conn, listing)
        if product_id is None:
            product_id = conn.execute(
                "INSERT INTO products(name, brand, condition, category_id, created_at, updated_at) "
                "VALUES (?, ?, ?, (SELECT id FROM categories WHERE slug = ?), ?, ?)",
                (listing["name"], listing["brand"], listing["condition"], category, stamp, stamp),
            ).lastrowid
    conn.execute(
        "UPDATE products SET gtin = CASE gtin WHEN '' THEN :gtin ELSE gtin END, "
        "model = CASE model WHEN '' THEN :model ELSE model END, "
        "name_key = CASE name_key WHEN '' THEN :name_key ELSE name_key END, "
        # A picture that failed is replaced by the next store's.
        "image_failed_at = CASE WHEN image_key = '' AND image_source != :image THEN 0 ELSE image_failed_at END, "
        "image_source = CASE WHEN image_source = '' OR (image_failed_at > 0 AND :image != '') THEN :image "
        "ELSE image_source END WHERE id = :id",
        {**{k: listing[k] for k in ("gtin", "model", "name_key", "image")}, "id": product_id},
    )

    if offer and offer["price"] == listing["price"] and offer["status"] != "gone":
        status, reason = offer["status"], offer["review_reason"]  # keep an earlier decision
    else:
        others = [
            r["price"] for r in conn.execute(
                "SELECT price FROM offers WHERE product_id = ? AND status = 'live' AND url != ?",
                (product_id, listing["url"]),
            )
        ]
        reason = matching.price_problem(
            listing["price"], category, others, offer["price"] if offer else None
        )
        status = "review" if reason else "live"

    conn.execute(
        "INSERT INTO offers(product_id, store_id, url, name, price, regular_price, availability, "
        "matched_by, status, review_reason, checked_at, tried_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT(url) DO UPDATE SET name = excluded.name, price = excluded.price, "
        "regular_price = excluded.regular_price, availability = excluded.availability, "
        "status = excluded.status, review_reason = excluded.review_reason, "
        "checked_at = excluded.checked_at, tried_at = excluded.tried_at",
        (product_id, store["id"], listing["url"], listing["name"], listing["price"], regular,
         listing["availability"], matched_by, status, reason, stamp, stamp),
    )
    if status == "live":
        record_price(conn, listing["url"], stamp)
    refresh_summary(conn, product_id)
    return product_id if status == "live" else None


def record_price(conn, url, stamp):
    """Add a history point, but only when the price differs from the last one."""
    offer = conn.execute("SELECT id, price FROM offers WHERE url = ?", (url,)).fetchone()
    last = conn.execute(
        "SELECT price FROM price_history WHERE offer_id = ? ORDER BY id DESC LIMIT 1", (offer["id"],)
    ).fetchone()
    if not last or last["price"] != offer["price"]:
        conn.execute(
            "INSERT INTO price_history(offer_id, price, recorded_at) VALUES (?, ?, ?)",
            (offer["id"], offer["price"], stamp),
        )


def refresh_summary(conn, product_id):
    offers = conn.execute(
        "SELECT price, regular_price, availability FROM offers WHERE product_id = ? AND status = 'live' "
        "ORDER BY availability = 'out_of_stock', price", (product_id,),
    ).fetchall()
    best = offers[0] if offers else None
    price = best["price"] if best else None
    regular = best["regular_price"] if best else None
    conn.execute(
        "UPDATE products SET best_price = ?, regular_price = ?, discount = ?, offer_count = ?, "
        "in_stock = ?, updated_at = ? WHERE id = ?",
        (price, regular, round((regular - price) * 100 / regular) if regular else 0, len(offers),
         any(o["availability"] == "in_stock" for o in offers), now(), product_id),
    )


def mark_tried(conn, url, gone=False):
    """Remember an attempt so a failing page is not requested again straight away."""
    conn.execute("UPDATE catalog_urls SET tried_at = ? WHERE url = ?", (now(), url))
    conn.execute("UPDATE offers SET tried_at = ? WHERE url = ?", (now(), url))
    if gone:
        offer = conn.execute("SELECT id, product_id FROM offers WHERE url = ?", (url,)).fetchone()
        if offer:
            conn.execute("UPDATE offers SET status = 'gone' WHERE id = ?", (offer["id"],))
            refresh_summary(conn, offer["product_id"])


def pause_store(conn, slug):
    conn.execute("UPDATE stores SET paused_until = ? WHERE slug = ?", (now() + config.BLOCK_PAUSE, slug))
