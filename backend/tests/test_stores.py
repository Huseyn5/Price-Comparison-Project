import io
import json

import pytest
from PIL import Image

import images
from stores import STORES
from stores.base import Client, Gone, NotAllowed, Robots

CC_URL = "https://www.canadacomputers.com/en/windows-laptops/292232/lenovo-83ka006ycc.html"


def page(extra="", **changes):
    data = {
        "@type": "Product", "name": "Lenovo IdeaPad 15.3&quot;", "mpn": "83KA006YCC", "sku": "ED300-X1",
        "gtin13": "199275240782", "brand": {"@type": "Brand", "name": "Lenovo"},
        "image": "https://www.visions.ca/media/a.jpeg?optimize=high",
        "offers": {"price": 999, "priceCurrency": "CAD", "availability": "https://schema.org/InStock",
                   "priceSpecification": {"priceType": "https://schema.org/StrikethroughPrice", "price": 1499}},
        **changes,
    }
    return f'<script type="application/ld+json">{json.dumps(data)}</script>{extra}'


def test_canada_computers_page():
    got = STORES["canada-computers"].parse(page(), CC_URL)
    assert (got["name"], got["price"], got["regular_price"]) == ('Lenovo IdeaPad 15.3"', 99900, 149900)
    assert (got["category"], got["availability"], got["model"]) == ("laptops", "in_stock", "83KA006YCC")


def test_visions_page():
    extra = '<span data-price-amount="1299.99" data-price-type="oldPrice">'
    got = STORES["visions"].parse(page(extra), "https://www.visions.ca/x")
    assert (got["model"], got["regular_price"]) == ("ED300-X1", 129999)
    assert got["image"] == "https://www.visions.ca/media/a.jpeg"


@pytest.mark.parametrize("bad", [
    "<html>nothing here</html>", page(offers={"price": 0}), page(offers={"price": 5, "priceCurrency": "USD"}),
])
def test_page_without_a_usable_price(bad):
    with pytest.raises(Gone):
        STORES["henrys"].parse(bad, "https://www.henrys.com/a/1.p")


def test_sitemaps():
    cc = list(STORES["canada-computers"].parse_sitemap(
        f"<loc><![CDATA[{CC_URL}]]></loc><loc><![CDATA[https://www.canadacomputers.com/en/brand/12-x]]></loc>"))
    assert cc == [(CC_URL, "lenovo 83ka006ycc", "laptops")]
    vis = list(STORES["visions"].parse_sitemap(
        "<url><loc>https://www.visions.ca/tv-x1</loc><image:title>LG TV</image:title></url>"
        "<url><loc>https://www.visions.ca/b</loc><image:title>A + B</image:title></url>"
        "<url><loc>https://www.visions.ca/brand/lg</loc></url>"))
    assert vis == [("https://www.visions.ca/tv-x1", "LG TV | tv x1", None)]


def test_robots_wildcards():
    robots = Robots("User-agent: *\nDisallow: *?*=*\nDisallow: /shop/\nAllow: /shop/category\nDisallow: /*.php$\n"
                    "User-agent: BadBot\nDisallow: /\n")
    assert robots.allows("https://x/a") and robots.allows("https://x/shop/category/tv")
    assert not robots.allows("https://x/a?b=1")
    assert not robots.allows("https://x/shop/cart")
    assert not robots.allows("https://x/index.php") and robots.allows("https://x/index.php5")


class Reply:
    status_code, text, ok = 302, "", True
    is_redirect, headers = True, {"Location": "https://evil.example/login"}


def test_redirect_to_unknown_domain_is_refused(monkeypatch):
    client = Client(["www.visions.ca"])
    client.robots["www.visions.ca"] = Robots("")
    monkeypatch.setattr(client, "_request", lambda url: Reply())
    with pytest.raises(NotAllowed):
        client.get("https://www.visions.ca/a")
    with pytest.raises(NotAllowed):
        client.get("http://www.visions.ca/a")


def test_pictures_become_trimmed_white_squares():
    source = Image.new("RGBA", (900, 500), (0, 0, 0, 0))
    source.paste((200, 0, 0, 255), (300, 200, 600, 300))
    data = io.BytesIO()
    source.save(data, "PNG")
    square = images.normalise(data.getvalue())
    assert square.size == (330, 330)
    assert square.getpixel((0, 0)) == (255, 255, 255) and square.getpixel((165, 165)) == (200, 0, 0)
