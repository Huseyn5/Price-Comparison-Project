import ingest

VISIONS = "https://www.visions.ca/asus-xg27aqdmgr"


def save(conn, store, listing):
    result = ingest.save_listing(conn, store, listing)
    conn.commit()
    return result


def one(conn, sql, *args):
    return conn.execute(sql, args).fetchone()


def test_same_model_at_two_stores_is_one_product(conn, listing):
    a = save(conn, "canada-computers", listing())
    b = save(conn, "visions", listing(url=VISIONS, name="ASUS 27 inch OLED", model="xg27aq-dmgr", price=64900))
    assert a == b
    p = one(conn, "SELECT * FROM products")
    assert (p["best_price"], p["offer_count"], p["discount"]) == (64900, 2, 28)


def test_different_barcode_brand_or_condition_stays_apart(conn, listing):
    first = save(conn, "canada-computers", listing(gtin="199275240782"))
    ids = {
        first,
        save(conn, "visions", listing(url=VISIONS + "1", gtin="4006381333931")),
        save(conn, "visions", listing(url=VISIONS + "2", brand="Acer")),
        save(conn, "visions", listing(url=VISIONS + "3", name="Refurbished ASUS XG27AQDMGR Monitor")),
    }
    assert len(ids) == 4


def test_name_match_needs_every_word(conn, listing):
    a = save(conn, "visions", listing(url=VISIONS, brand="Canon", model="", category="cameras",
                                      name="Canon EOS R8 Mirrorless Camera Body"))
    same = save(conn, "henrys", listing(url="https://www.henrys.com/a/1.p", brand="CANON", model="",
                                        category="cameras", name="Canon EOS R8 Body Mirrorless"))
    other = save(conn, "henrys", listing(url="https://www.henrys.com/b/2.p", brand="CANON", model="",
                                         category="cameras", name="Canon EOS R8 II Body Mirrorless"))
    assert a == same != other


def test_history_records_only_changes(conn, listing):
    for price in (69900, 69900, 59900):
        save(conn, "canada-computers", listing(price=price))
    assert [r["price"] for r in conn.execute("SELECT price FROM price_history")] == [69900, 59900]
    assert one(conn, "SELECT COUNT(*) FROM offers")[0] == 1


def test_suspicious_price_is_hidden_until_approved(conn, listing):
    save(conn, "canada-computers", listing())
    assert save(conn, "visions", listing(url=VISIONS, price=9900)) is None
    p = one(conn, "SELECT * FROM products")
    assert (p["best_price"], p["offer_count"]) == (69900, 1)
    conn.execute("UPDATE offers SET status = 'live' WHERE url = ?", (VISIONS,))
    save(conn, "visions", listing(url=VISIONS, price=9900))  # same price: the approval stands
    assert one(conn, "SELECT status FROM offers WHERE url = ?", VISIONS)["status"] == "live"


def test_unapproved_domain_and_plans_are_refused(conn, listing):
    assert save(conn, "visions", listing(url="https://visions.ca.cheap-deals.example/x")) is None
    assert save(conn, "visions", listing(url=VISIONS, name="Freedom Mobile iPhone 17")) is None
    assert one(conn, "SELECT COUNT(*) FROM offers")[0] == 0


def test_gone_offer_leaves_the_site(conn, listing):
    save(conn, "canada-computers", listing())
    ingest.mark_tried(conn, listing()["url"], gone=True)
    assert one(conn, "SELECT offer_count FROM products")[0] == 0


def test_out_of_stock_is_not_the_best_price(conn, listing):
    save(conn, "canada-computers", listing())
    save(conn, "visions", listing(url=VISIONS, price=60000, availability="out_of_stock"))
    assert one(conn, "SELECT best_price FROM products")[0] == 69900


def test_failed_picture_is_replaced_by_another_store(conn, listing):
    save(conn, "canada-computers", listing(image="https://a/1.jpg"))
    save(conn, "visions", listing(url=VISIONS, image="https://b/2.jpg"))
    assert one(conn, "SELECT image_source FROM products")[0] == "https://a/1.jpg"
    conn.execute("UPDATE products SET image_failed_at = 5")
    save(conn, "visions", listing(url=VISIONS, image="https://b/2.jpg"))
    assert tuple(one(conn, "SELECT image_source, image_failed_at FROM products")) == ("https://b/2.jpg", 0)


def test_specialist_shop_keeps_to_its_categories(conn, listing):
    save(conn, "henrys", listing(url="https://www.henrys.com/a/1.p", name="Nanuk 923 15 Laptop", category=None))
    slug = one(conn, "SELECT c.slug FROM products p JOIN categories c ON c.id = p.category_id")[0]
    assert slug == "other"
