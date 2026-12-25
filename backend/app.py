"""The website's API. It only reads stored data and queues work; it never scrapes by itself."""
import hmac
import logging
from functools import wraps

from flask import Flask, abort, g, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

import catalog
import config
import ingest
import jobs
from db import init_db, now, open_db

DIST = config.BASE_DIR.parent / "frontend" / "dist"


def get_db():
    if "db" not in g:
        g.db = open_db()
    return g.db


def number(name, kind=int, low=0, high=10**9, default=None):
    """Read a numeric query parameter. Bad input is a clear 400, never a silent guess."""
    raw = request.args.get(name, "").strip()
    if not raw:
        return default
    try:
        value = kind(raw)
    except ValueError:
        abort(400, f"'{name}' must be a number")
    if not low <= value <= high:  # also catches nan
        abort(400, f"'{name}' must be between {low} and {high}")
    return value


def admin_only(view):
    @wraps(view)
    def guarded(*args, **kwargs):
        if not config.ADMIN_TOKEN:
            abort(403, "Admin access is off. Set PC_ADMIN_TOKEN to turn it on.")
        if not hmac.compare_digest(request.headers.get("X-Admin-Token", "").encode(), config.ADMIN_TOKEN.encode()):
            abort(401, "Wrong or missing X-Admin-Token header")
        return view(*args, **kwargs)
    return guarded


def create_app():
    init_db()
    app = Flask(__name__, static_folder=None)
    CORS(app, origins=config.CORS_ORIGINS)

    @app.teardown_appcontext
    def close_db(_error):
        db = g.pop("db", None)
        if db:
            db.close()

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    @app.errorhandler(Exception)
    def crash(error):
        logging.exception("Unhandled error")
        return jsonify(error="Something went wrong on our side."), 500

    @app.get("/api/home")
    def home():
        return jsonify(catalog.home(get_db()))

    @app.get("/api/products")
    def products():
        sort = request.args.get("sort") or "featured"
        if sort not in catalog.SORTS:
            abort(400, "Unknown sort")
        low, high = number("min", float), number("max", float)
        filters = {
            "q": request.args.get("q", "").strip()[:100],
            "category": request.args.get("category"),
            "store": request.args.get("store"),
            "min": None if low is None else round(low * 100),
            "max": None if high is None else round(high * 100),
            "in_stock": request.args.get("in_stock") == "1",
            "compare": 2 if request.args.get("compare") == "1" else None,
        }
        return jsonify(catalog.search(
            get_db(), filters, sort, number("page", low=1, high=10**6, default=1),
            number("page_size", low=1, high=100, default=24)))

    @app.get("/api/products/<int:product_id>")
    def product(product_id):
        return jsonify(catalog.detail(get_db(), product_id) or abort(404, "Product not found"))

    @app.get("/api/compare")
    def compare():
        try:
            ids = [int(i) for i in request.args.get("ids", "").split(",")][:4]
        except ValueError:
            abort(400, "'ids' must be a list of numbers")
        items = [catalog.detail(get_db(), i) for i in dict.fromkeys(ids)]
        return jsonify(items=[i for i in items if i])

    # --- asking for fresh prices ---
    def queue_job(kind, payload):
        with get_db() as conn:
            job = jobs.request(conn, kind, payload)
        if not job:
            abort(503, "Too many searches are waiting. Try again in a minute.")
        return jsonify(job), 202

    @app.post("/api/searches")
    def start_search():
        body = request.get_json(silent=True)
        text = body.get("q") if isinstance(body, dict) else None
        text = " ".join(text.lower().split())[:100] if isinstance(text, str) else ""
        if len(text) < 2:
            abort(400, "Search for at least 2 characters")
        return queue_job("search", text)

    @app.post("/api/products/<int:product_id>/refresh")
    def refresh_product(product_id):
        with get_db() as conn:
            changed = conn.execute(
                "UPDATE products SET last_viewed = ? WHERE id = ?", (now(), product_id)).rowcount
        if not changed:
            abort(404, "Product not found")
        return queue_job("product", str(product_id))

    @app.get("/api/jobs/<int:job_id>")
    def job(job_id):
        return jsonify(jobs.get(get_db(), job_id) or abort(404, "Job not found"))

    @app.get("/api/status")
    def status():
        db = get_db()
        beat = db.execute("SELECT heartbeat FROM worker_state").fetchone()
        return jsonify(
            worker_online=bool(beat and beat["heartbeat"] > now() - 15),
            products=db.execute("SELECT COUNT(*) FROM products WHERE offer_count > 0").fetchone()[0],
            stores=[
                {**dict(r), "paused": r["paused"] == 1} for r in db.execute(
                    "SELECT s.slug, s.name, s.url, s.paused_until > ? AS paused, COUNT(o.id) AS offers, "
                    "MAX(o.checked_at) AS checked_at FROM stores s "
                    "LEFT JOIN offers o ON o.store_id = s.id AND o.status = 'live' GROUP BY s.id ORDER BY s.name",
                    (now(),))
            ],
        )

    # --- admin: listings held back because the price looked wrong ---
    @app.get("/api/admin/review")
    @admin_only
    def review_list():
        rows = get_db().execute(
            "SELECT o.id, o.name, o.url, o.price, o.review_reason AS reason, p.name AS product, s.name AS store "
            "FROM offers o JOIN products p ON p.id = o.product_id JOIN stores s ON s.id = o.store_id "
            "WHERE o.status = 'review' ORDER BY o.checked_at DESC LIMIT 200")
        return jsonify(items=[{**dict(r), "price": r["price"] / 100} for r in rows])

    @app.post("/api/admin/review/<int:offer_id>/<any(approve, reject):decision>")
    @admin_only
    def review_decide(offer_id, decision):
        with get_db() as conn:
            offer = conn.execute(
                "SELECT product_id, url FROM offers WHERE id = ? AND status = 'review'", (offer_id,)).fetchone()
            if not offer:
                abort(404, "Nothing to review with that id")
            conn.execute("UPDATE offers SET status = ? WHERE id = ?",
                         ("live" if decision == "approve" else "rejected", offer_id))
            if decision == "approve":
                ingest.record_price(conn, offer["url"], now())
            ingest.refresh_summary(conn, offer["product_id"])
        return jsonify(ok=True)

    # --- files ---
    @app.get("/images/<path:name>")
    def picture(name):
        return send_from_directory(config.IMAGE_DIR, name, max_age=31536000)

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def website(path):
        """Serve the built frontend, when there is one, so production needs a single address."""
        if path.startswith("api/") or not (DIST / "index.html").exists():
            abort(404, "Not found")
        return send_from_directory(DIST, path if path and (DIST / path).is_file() else "index.html")

    return app


if __name__ == "__main__":
    from waitress import serve

    logging.basicConfig(level=logging.INFO)
    logging.info("PriceCompare is running on http://%s:%s", config.HOST, config.PORT)
    serve(create_app(), host=config.HOST, port=config.PORT)
