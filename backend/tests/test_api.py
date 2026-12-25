import time

import pytest

import app as app_module
import catalog
import config
import ingest
import jobs
from db import now


@pytest.fixture
def client(conn, listing):
    cc = "https://www.canadacomputers.com/en/x/{}/a.html"
    ingest.save_listing(conn, "canada-computers", listing())
    ingest.save_listing(conn, "visions", listing(url="https://www.visions.ca/a", price=64900))
    ingest.save_listing(conn, "canada-computers", listing(
        url=cc.format(2), name="Acer Swift 14 Laptop", brand="Acer", model="NXABC123", category="laptops",
        price=120000, regular_price=None, availability="out_of_stock"))
    conn.commit()
    return app_module.create_app().test_client()


def names(response):
    assert response.status_code == 200, response.json
    return [i["brand"] for i in response.json["items"]]


def test_search_filter_and_sort(client):
    assert names(client.get("/api/products?q=laptops")) == ["Acer"]        # plural finds singular
    assert names(client.get("/api/products?q=xg27")) == ["ASUS"]           # start of a model number
    assert names(client.get("/api/products?category=monitors")) == ["ASUS"]
    assert names(client.get("/api/products?store=visions")) == ["ASUS"]
    assert names(client.get("/api/products?min=700&max=")) == ["Acer"]     # an empty box is no limit
    assert names(client.get("/api/products?in_stock=1")) == ["ASUS"]
    assert names(client.get("/api/products?sort=price-high")) == ["Acer", "ASUS"]
    assert names(client.get("/api/products?q=%22*()")) == []


def test_counts_ignore_their_own_filter(client):
    data = client.get("/api/products?category=laptops").json
    assert {c["slug"]: c["count"] for c in data["categories"]} == {"laptops": 1, "monitors": 1}
    assert [s["slug"] for s in data["stores"]] == ["canada-computers"]


@pytest.mark.parametrize("query", ["min=abc", "min=nan", "max=-1", "page=0", "sort=bad", "page_size=9999"])
def test_bad_input_is_a_400(client, query):
    assert client.get(f"/api/products?{query}").status_code == 400


def test_detail_compare_and_home(client):
    asus = client.get("/api/products?q=asus").json["items"][0]
    detail = client.get(f"/api/products/{asus['id']}").json
    assert [o["price"] for o in detail["offers"]] == [649.0, 699.0]
    assert detail["offers"][0]["history"][0]["price"] == 649.0
    assert client.get("/api/products/999").status_code == 404
    assert len(client.get(f"/api/compare?ids={asus['id']},999").json["items"]) == 1
    assert client.get("/api/compare?ids=x").status_code == 400
    assert len(client.get("/api/home").json["compare"]) == 1


def test_search_jobs_are_shared_and_limited(client, monkeypatch):
    first = client.post("/api/searches", json={"q": "iPhone  17"})
    assert first.status_code == 202
    assert client.post("/api/searches", json={"q": "iphone 17"}).json["id"] == first.json["id"]
    assert client.post("/api/searches", json={"q": " "}).status_code == 400
    assert client.post("/api/searches", json=["x"]).status_code == 400
    monkeypatch.setattr(config, "MAX_PENDING_JOBS", 1)
    assert client.post("/api/searches", json={"q": "pixel"}).status_code == 503


def test_job_picks_links_and_finishes(client, conn):
    store = conn.execute("SELECT id FROM stores WHERE slug = 'visions'").fetchone()[0]
    for i, (title, category) in enumerate([("iPhone 17 256GB", "phones"), ("iPhone 17 case", "accessories")]):
        conn.execute("INSERT INTO catalog_urls(store_id, url, title, category, seen_at) VALUES (?,?,?,?,0)",
                     (store, f"https://www.visions.ca/{i}", title, category))
    conn.commit()
    job = client.post("/api/searches", json={"q": "iphone"}).json
    claimed = jobs.claim(conn)
    assert jobs.urls_for(conn, claimed) == [("visions", "https://www.visions.ca/0")]
    jobs.start(conn, job["id"], 1)
    jobs.step(conn, job["id"], True)
    conn.commit()
    assert client.get(f"/api/jobs/{job['id']}").json == {
        "id": job["id"], "status": "done", "done": 1, "total": 1, "found": 1, "error": ""}


def test_product_refresh_only_rechecks_old_prices(client, conn):
    assert client.post("/api/products/1/refresh").status_code == 202
    job = jobs.claim(conn)
    conn.commit()
    assert jobs.urls_for(conn, job) == []
    conn.execute("UPDATE offers SET tried_at = ?", (now() - 2 * config.HOUR,))
    conn.commit()
    assert len(jobs.urls_for(conn, job)) == 2
    assert client.post("/api/products/999/refresh").status_code == 404


def test_admin_is_locked(client, conn, listing, monkeypatch):
    assert client.get("/api/admin/review").status_code == 403
    monkeypatch.setattr(config, "ADMIN_TOKEN", "test-token")
    assert client.get("/api/admin/review").status_code == 401
    ingest.save_listing(conn, "visions", listing(url="https://www.visions.ca/b", price=100))
    conn.commit()
    headers = {"X-Admin-Token": "test-token"}
    held = client.get("/api/admin/review", headers=headers).json["items"]
    assert len(held) == 1
    url = f"/api/admin/review/{held[0]['id']}/approve"
    assert client.post(url, headers=headers).status_code == 200
    assert client.post(url, headers=headers).status_code == 404


def test_pictures_cannot_escape_their_folder(client):
    assert client.get("/images/../test.db").status_code == 404
    assert client.get("/images/%2e%2e/test.db").status_code == 404


def test_filters_stay_fast_with_many_products(conn):
    conn.executemany(
        "INSERT INTO products(name, category_id, best_price, offer_count, in_stock, created_at, updated_at) "
        "VALUES (?, 1, ?, 1, 1, 1, 1)", [(f"Laptop {i}", 1000 + i) for i in range(5000)])
    conn.execute("INSERT INTO offers(product_id, store_id, url, name, price, checked_at) "
                 "SELECT id, 1 + id % 3, 'u' || id, name, best_price, 1 FROM products")
    conn.commit()
    start = time.perf_counter()
    result = catalog.search(conn, {"q": "laptop", "store": "visions", "min": 1000, "in_stock": True})
    assert result["total"] > 1000
    assert time.perf_counter() - start < 0.5  # normally about 10 ms; the slow version took seconds
