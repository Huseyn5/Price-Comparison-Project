"""Read queries behind the website."""
from db import fts_query

SORTS = {
    "featured": "p.offer_count DESC, p.discount DESC, p.id DESC",
    "newest": "p.id DESC",
    "price-low": "p.best_price, p.id",
    "price-high": "p.best_price DESC, p.id",
    "discount": "p.discount DESC, p.id DESC",
}
COLUMNS = """p.id, p.name, p.brand, p.condition, p.image_key, p.best_price, p.regular_price, p.discount,
    p.offer_count, p.in_stock, p.updated_at, c.slug AS category, c.name AS category_name,
    (SELECT s.name FROM offers o JOIN stores s ON s.id = o.store_id
     WHERE o.product_id = p.id AND o.status = 'live'
     ORDER BY o.availability = 'out_of_stock', o.price LIMIT 1) AS best_store"""
SOURCE = "FROM products p JOIN categories c ON c.id = p.category_id"


def money(value):
    return None if value is None else value / 100


def image(key, size):
    return f"/images/{key}-{size}.webp" if key else None


def product(row):
    return {
        "id": row["id"], "name": row["name"], "brand": row["brand"], "condition": row["condition"],
        "category": row["category"], "category_name": row["category_name"],
        "image": image(row["image_key"], 320), "image_large": image(row["image_key"], 800),
        "price": money(row["best_price"]), "regular_price": money(row["regular_price"]),
        "discount": row["discount"], "offer_count": row["offer_count"],
        "in_stock": bool(row["in_stock"]), "best_store": row["best_store"],
    }


def conditions(filters, skip=()):
    """WHERE clause for the given filters. `skip` leaves some out, for the counts beside them."""
    where, params = ["p.offer_count > 0"], []

    def add(name, sql, value):
        if name not in skip and value not in (None, "", False):
            where.append(sql)
            params.append(value)

    text = filters.get("q")
    if text:
        # A search made only of punctuation matches nothing instead of failing.
        add("q", "p.id IN (SELECT rowid FROM products_fts WHERE products_fts MATCH ?)",
            fts_query(text) or '"\u0001"')
    add("category", "c.slug = ?", filters.get("category"))
    add("store", "p.id IN (SELECT o.product_id FROM offers o JOIN stores s ON s.id = o.store_id "
        "WHERE o.status = 'live' AND s.slug = ?)", filters.get("store"))
    add("price", "p.best_price >= ?", filters.get("min"))
    add("price", "p.best_price <= ?", filters.get("max"))
    add("in_stock", "p.in_stock = ?", filters.get("in_stock"))
    add("compare", "p.offer_count >= ?", filters.get("compare"))
    return " WHERE " + " AND ".join(where), params


def search(conn, filters, sort="featured", page=1, page_size=24):
    where, params = conditions(filters)
    total = conn.execute(f"SELECT COUNT(*) {SOURCE}{where}", params).fetchone()[0]
    rows = conn.execute(
        f"SELECT {COLUMNS} {SOURCE}{where} ORDER BY {SORTS[sort]} LIMIT ? OFFSET ?",
        [*params, page_size, (page - 1) * page_size],
    )
    items = [product(r) for r in rows]

    where, params = conditions(filters, skip=("category",))
    categories = conn.execute(
        f"SELECT c.slug, c.name, COUNT(*) AS count {SOURCE}{where} GROUP BY c.id ORDER BY c.position", params
    )
    categories = [dict(r) for r in categories]
    where, params = conditions(filters, skip=("store",))
    stores = conn.execute(
        "SELECT s.slug, s.name, COUNT(DISTINCT p.id) AS count FROM products p "
        "JOIN categories c ON c.id = p.category_id JOIN offers o ON o.product_id = p.id AND o.status = 'live' "
        f"JOIN stores s ON s.id = o.store_id{where} GROUP BY s.id ORDER BY s.name", params
    )
    return {
        "items": items, "total": total, "page": page,
        "pages": max(1, -(-total // page_size)),
        "categories": categories, "stores": [dict(r) for r in stores],
    }


def by_ids(conn, ids):
    marks = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT {COLUMNS} {SOURCE} WHERE p.id IN ({marks}) AND p.offer_count > 0", ids)
    found = {r["id"]: product(r) for r in rows}
    return [found[i] for i in ids if i in found]


def detail(conn, product_id):
    items = by_ids(conn, [product_id])
    if not items:
        return None
    item = items[0]
    offers = conn.execute(
        "SELECT o.*, s.name AS store FROM offers o JOIN stores s ON s.id = o.store_id "
        "WHERE o.product_id = ? AND o.status = 'live' ORDER BY o.availability = 'out_of_stock', o.price",
        (product_id,),
    ).fetchall()
    item["model"] = conn.execute("SELECT model FROM products WHERE id = ?", (product_id,)).fetchone()[0]
    item["offers"] = [
        {
            "id": o["id"], "store": o["store"], "name": o["name"], "url": o["url"],
            "price": money(o["price"]), "regular_price": money(o["regular_price"]),
            "availability": o["availability"], "checked_at": o["checked_at"],
            "history": [
                {"price": money(h["price"]), "at": h["recorded_at"]}
                for h in conn.execute(
                    "SELECT price, recorded_at FROM price_history WHERE offer_id = ? ORDER BY id", (o["id"],))
            ],
        }
        for o in offers
    ]
    return item


def home(conn):
    def section(extra, order, limit=12):
        rows = conn.execute(
            f"SELECT {COLUMNS} {SOURCE} WHERE p.offer_count > 0 AND {extra} ORDER BY {order} LIMIT ?", (limit,))
        return [product(r) for r in rows]

    tiles = conn.execute(
        "SELECT c.slug, c.name, COUNT(*) AS count, "
        "(SELECT p2.image_key FROM products p2 WHERE p2.category_id = c.id AND p2.image_key != '' "
        " AND p2.offer_count > 0 ORDER BY p2.offer_count DESC, p2.id LIMIT 1) AS image_key "
        f"{SOURCE} WHERE p.offer_count > 0 AND c.slug NOT IN ('other', 'accessories') "
        "GROUP BY c.id ORDER BY c.position"
    ).fetchall()
    return {
        "categories": [
            {"slug": t["slug"], "name": t["name"], "count": t["count"], "image": image(t["image_key"], 320)}
            for t in tiles
        ],
        "compare": section("p.offer_count > 1", "p.updated_at DESC"),
        "deals": section("p.discount >= 10 AND p.in_stock = 1", "p.discount DESC"),
        "recent": section("p.in_stock = 1", "p.updated_at DESC"),
    }
