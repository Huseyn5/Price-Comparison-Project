"""Decide what a listing is, and whether two listings are the same product."""
import re

ACCESSORY = re.compile(
    r"\b(cases?|covers?|sleeves?|skins?|chargers?|charging|cables?|adapters?|adaptors?|"
    r"protectors?|mounts?|stands?|holders?|straps?|bands?|bags?|backpacks?|docks?|docking|"
    r"batter(?:y|ies)|filters?|caps?|hoods?|tripods?|remotes?|grips?|keyboards?|mouse|mice|"
    r"stylus|pens?|ear ?pads?|ear ?tips?|hubs?|enclosures?|tempered|folio|cleaning|"
    r"otterbox|lifeproof|spigen|pouch(?:es)?|(?:tele)?prompters?|gimbals?|tether\w*|video kit|cages?|rigs?|rails?|printers?|warranty|license|arms?|risers?|brackets?|housings?|kits? for|toner|ink)\b"
)
RULES = [  # first match wins
    ("graphics-cards", r"^(?!.*\b(laptops?|notebooks?|desktops?|pc)\b).*\b(graphics? cards?|video cards?|geforce|radeon)\b"),
    ("smartwatches", r"\b(smart ?watch(es)?|apple watch|galaxy watch|pixel watch|fitness tracker|garmin (fenix|venu|forerunner|epix|instinct))\b"),
    ("headphones", r"\b(headphones?|earphones?|earbuds?|headsets?|airpods|buds|in ear monitors?)\b"),
    ("monitors", r"\bmonitors?\b(?!.*\b(speakers?|baby)\b)"),
    ("laptops", r"\b(laptops?|notebooks?|macbook|chromebooks?|thinkpad|ideapad|vivobook|zenbook)\b"),
    ("tablets", r"\b(tablets?|ipad|galaxy tab)\b"),
    ("storage", r"\b(ssds?|hard drives?|hdds?|flash drives?|usb drives?|microsd\w*|sd cards?|memory cards?|nvme)\b"),
    ("speakers", r"\b(speakers?|soundbars?|sound bars?)\b"),
    ("cameras", r"\b(cameras?|camcorders?|mirrorless|dslr|gopro)\b(?!.*\b(security|doorbell|dash|backup|surveillance|outdoor|indoor)\b)"),
    ("phones", r"\b(iphone|smart ?phones?|cell ?phones?|galaxy [szaf]\d+|galaxy z|pixel \d+\w?)\b"),
]
RULES = [(slug, re.compile(p)) for slug, p in RULES]
NOT_CAMERA = re.compile(r"\b(security|doorbell|dash|backup|surveillance|outdoor|indoor|floodlight|solar)\b")
CARRIER = re.compile(r"\b(freedom mobile|rogers|bell mobility|bell|telus|fido|koodo|virgin plus|chatr|public mobile)\b")
REFURB = re.compile(r"\b(refurbished|refurb|recertified|renewed|certified pre owned|pre owned)\b")
USED = re.compile(r"\b(used|open ?box|demo|clearance unit)\b")

# Below these prices (in cents) a listing is almost certainly a part, a plan or a mistake.
PRICE_FLOOR = {
    "laptops": 10000, "phones": 3000, "tablets": 4000, "monitors": 4000,
    "graphics-cards": 4000, "cameras": 3000, "smartwatches": 1500,
}
STOPWORDS = {"the", "with", "and", "for", "a", "an", "in", "w", "new", "inch", "camera", "digital"}


def plain(text):
    """Lower-case words separated by single spaces."""
    return " ".join(re.sub(r"[^a-z0-9.]+", " ", text.lower().replace("’", "")).split())


def is_accessory(text):
    """Judge by the item itself: 'tablet with case' is a tablet, 'case for iPhone' is not a phone."""
    head = re.split(r"\b(?:with|w|for|includes?)\b", plain(text))[0]
    return bool(ACCESSORY.search(head))


def classify(text):
    words = plain(text).replace(".", " ")
    if is_accessory(text):
        return "accessories"
    if is_carrier_plan(text):
        return "other"
    for slug, pattern in RULES:
        if pattern.search(words):
            if slug == "cameras" and NOT_CAMERA.search(words):
                continue
            return slug
    return "other"


def condition(name):
    words = plain(name)
    if REFURB.search(words):
        return "refurbished"
    return "used" if USED.search(words) else "new"


def is_carrier_plan(name):
    return bool(CARRIER.search(plain(name)))


def clean_gtin(value):
    """A barcode with a valid check digit, without leading zeros, or ''."""
    digits = re.sub(r"\D", "", str(value or ""))
    if not 8 <= len(digits) <= 14 or not int(digits):
        return ""
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(reversed(digits)))
    return digits.lstrip("0") if total % 10 == 0 else ""


def clean_model(value):
    """Manufacturer model number without punctuation, or '' when too vague to match on."""
    model = re.sub(r"[^A-Z0-9]", "", str(value or "").upper())
    return model if len(model) >= 5 and re.search(r"\d", model) else ""


def clean_brand(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def name_key(brand, name):
    """The set of meaningful words. Equal keys mean equal names apart from order and filler."""
    words = {w.strip(".") for w in plain(f"{brand} {name}").split()} - STOPWORDS - {""}
    has_model = any(re.search(r"\d", w) for w in words)
    return " ".join(sorted(words)) if has_model and len(words) >= 4 else ""


def find_product(conn, listing):
    """Return (product_id, how it matched) or (None, 'new')."""
    same = "condition = ?"
    if listing["gtin"]:
        row = conn.execute(
            f"SELECT id FROM products WHERE gtin = ? AND {same}", (listing["gtin"], listing["condition"])
        ).fetchone()
        if row:
            return row["id"], "gtin"

    def compatible(row):
        # Two different valid barcodes are two different products, whatever the names say.
        if row["gtin"] and listing["gtin"]:
            return False
        return clean_brand(row["brand"]) == clean_brand(listing["brand"])

    if listing["model"] and listing["brand"]:
        for row in conn.execute(
            f"SELECT id, gtin, brand FROM products WHERE model = ? AND {same}",
            (listing["model"], listing["condition"]),
        ):
            if compatible(row):
                return row["id"], "model"

    if listing["name_key"]:
        for row in conn.execute(
            f"SELECT id, gtin, brand, model FROM products p WHERE name_key = ? AND {same} "
            "AND NOT EXISTS (SELECT 1 FROM offers o WHERE o.product_id = p.id AND o.store_id = ?)",
            (listing["name_key"], listing["condition"], listing["store_id"]),
        ):
            if row["model"] and listing["model"] and row["model"] != listing["model"]:
                continue
            if compatible(row):
                return row["id"], "name"
    return None, "new"


def price_problem(price, category, other_prices, last_price):
    """Explain why a price needs a human look, or return ''."""
    if price < PRICE_FLOOR.get(category, 0):
        return "price too low for this category"
    if other_prices:
        middle = sorted(other_prices)[len(other_prices) // 2]
        if price < middle * 0.5:
            return "less than half the price at other stores"
        if price > middle * 3:
            return "over three times the price at other stores"
    if last_price and price < last_price * 0.35:
        return "dropped more than 65% since the last check"
    return ""
