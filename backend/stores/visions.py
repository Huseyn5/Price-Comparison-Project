import html
import re

from .base import Store, cents


class Visions(Store):
    slug, name = "visions", "Visions Electronics"
    url = "https://www.visions.ca/"
    hosts = ("www.visions.ca",)
    sitemaps = tuple(f"https://www.visions.ca/media/sitemap-1-{n}.xml" for n in (1, 2, 3))

    def parse_sitemap(self, xml):
        for block in re.findall(r"<url>.*?</url>", xml, re.S):
            url = re.search(r"<loc>(https://www\.visions\.ca/[^<]+)</loc>", block)
            title = re.search(r"<image:title>([^<]+)</image:title>", block)
            # Only product pages carry a picture title. Titles with " + " are bundles.
            if url and title and " + " not in html.unescape(title.group(1)):
                slug = url.group(1).rsplit("/", 1)[-1].replace("-", " ")
                yield url.group(1), f"{html.unescape(title.group(1))} | {slug}", None

    def parse(self, page, url):
        listing = super().parse(page, url)
        sku = re.search(r'"sku":\s*"([^"]+)"', page)
        listing["model"] = sku.group(1) if sku else ""  # Visions uses the maker's model number
        return listing

    def regular_price(self, page, offer):
        old = re.search(r'data-price-amount="([\d.]+)"\s+data-price-type="oldPrice"', page)
        return cents(old.group(1)) if old else None

    def image_url(self, url):
        return url.split("?")[0]  # robots.txt disallows addresses with a query string
