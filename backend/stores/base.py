"""Polite HTTP access to a store, plus parsing of the product data it publishes."""
import html
import json
import re
import threading
import time
from urllib.parse import urljoin, urlsplit

import requests

import config


class Blocked(Exception):
    """The store refused us. We stop asking; we never work around it."""


class NotAllowed(Exception):
    """robots.txt or our own list of approved domains forbids this address."""


class Gone(Exception):
    """The page no longer exists or is no longer a product."""


class Robots:
    """robots.txt rules, including the * and $ wildcards Python's own parser ignores."""

    def __init__(self, text, agent="pricecomparebot"):
        groups, agents, in_rules = {}, [], False
        for line in text.splitlines():
            key, _, value = line.split("#")[0].partition(":")
            key, value = key.strip().lower(), value.strip()
            if key == "user-agent":
                if in_rules:
                    agents, in_rules = [], False
                agents.append(value.lower())
                groups.setdefault(value.lower(), [])
            elif key in ("allow", "disallow"):
                in_rules = True
                if value:
                    for a in agents:
                        groups[a].append((key == "allow", value))
        self.rules = groups.get(agent, groups.get("*", []))

    def allows(self, url):
        parts = urlsplit(url)
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        best = (-1, True)
        for allowed, rule in self.rules:
            pattern = re.escape(rule).replace(r"\*", ".*")
            if pattern.endswith(r"\$"):
                pattern = pattern[:-2] + "$"
            if re.match(pattern, path):
                best = max(best, (len(rule), allowed))  # longest rule wins, Allow breaks ties
        return best[1]


class Client:
    """Fetches from approved hosts only, one request at a time with a pause between."""

    def __init__(self, hosts):
        self.hosts = set(hosts)
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": config.USER_AGENT, "Accept-Language": "en-CA,en;q=0.8"}
        )
        self.robots = {}
        self.lock = threading.Lock()
        self.next_at = 0.0

    def _request(self, url):
        time.sleep(max(0.0, self.next_at - time.monotonic()))
        try:
            return self.session.get(url, timeout=config.REQUEST_TIMEOUT, allow_redirects=False)
        finally:
            self.next_at = time.monotonic() + config.REQUEST_DELAY

    def _check(self, url):
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in self.hosts:
            raise NotAllowed(f"{parts.hostname} is not an approved domain")
        if parts.hostname not in self.robots:
            r = self._request(f"https://{parts.hostname}/robots.txt")
            if r.status_code >= 500 or r.status_code in (403, 429):
                raise Blocked(f"robots.txt answered {r.status_code}")
            self.robots[parts.hostname] = Robots(r.text if r.ok else "")
        if not self.robots[parts.hostname].allows(url):
            raise NotAllowed(f"robots.txt disallows {url}")

    def get(self, url):
        """Return the response. Every redirect is checked against the approved domains."""
        with self.lock:
            for _ in range(4):
                self._check(url)
                r = self._request(url)
                if r.is_redirect:
                    url = urljoin(url, r.headers["Location"])
                    continue
                if r.status_code in (404, 410):
                    raise Gone(url)
                if r.status_code in (401, 403, 429, 503):
                    raise Blocked(f"{urlsplit(url).hostname} answered {r.status_code}")
                r.raise_for_status()
                r.final_url = url
                return r
            raise Gone(f"too many redirects: {url}")


def json_ld_product(page):
    """The schema.org Product block of a page, or None."""
    for block in re.findall(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", page, re.S | re.I):
        try:
            data = json.loads(block, strict=False)
        except ValueError:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data])
        for item in items:
            if isinstance(item, dict) and item.get("@type") in ("Product", ["Product"]):
                return item
    return None


def cents(value):
    try:
        amount = round(float(str(value).replace(",", "").replace("$", "")) * 100)
    except ValueError:
        return None
    return amount if amount > 0 else None


def first(value):
    return (value[0] if value else None) if isinstance(value, list) else value


class Store:
    slug = name = url = ""
    hosts = ()          # product pages may only come from here
    image_hosts = ()    # and pictures only from here
    sitemaps = ()
    categories = None   # limit a specialist shop to what it really sells; None means everything

    def __init__(self):
        self.client = Client({*self.hosts, *self.image_hosts})

    # --- index -----------------------------------------------------------
    def parse_sitemap(self, xml):
        """Yield (url, title, category) for each product link."""
        raise NotImplementedError

    def index(self):
        for sitemap in self.sitemaps:
            r = self.client.get(sitemap)
            r.encoding = "utf-8"
            yield from self.parse_sitemap(r.text)

    # --- product pages ---------------------------------------------------
    def fetch(self, url):
        r = self.client.get(url)
        r.encoding = "utf-8"
        if urlsplit(r.final_url).hostname not in self.hosts:
            raise NotAllowed(r.final_url)
        return self.parse(r.text, r.final_url)

    def parse(self, page, url):
        data = json_ld_product(page)
        offer = first(data.get("offers")) if data else None
        price = cents(offer.get("price", offer.get("lowPrice"))) if offer else None
        if not price or not data.get("name"):
            raise Gone(f"no price on {url}")
        if offer.get("priceCurrency", "CAD") != "CAD":
            raise Gone(f"not priced in CAD: {url}")
        brand = data.get("brand") or ""
        image = first(data.get("image")) or ""
        if isinstance(image, dict):
            image = image.get("url", "")
        stock = str(offer.get("availability", "")).rsplit("/", 1)[-1].lower()
        return {
            "url": url,
            "name": html.unescape(html.unescape(str(data["name"]))).strip(),
            "brand": html.unescape(brand.get("name", "") if isinstance(brand, dict) else str(brand)),
            "gtin": next((data[k] for k in ("gtin13", "gtin12", "gtin14", "gtin8", "gtin") if data.get(k)), ""),
            "model": data.get("mpn") or "",
            "price": price,
            "regular_price": self.regular_price(page, offer),
            "availability": {
                "instock": "in_stock", "limitedavailability": "in_stock", "onlineonly": "in_stock",
                "outofstock": "out_of_stock", "soldout": "out_of_stock", "discontinued": "out_of_stock",
                "backorder": "out_of_stock", "preorder": "out_of_stock",
            }.get(stock, "unknown"),
            "image": self.image_url(html.unescape(image)),
            "category": None,  # None: work it out from the name
        }

    def regular_price(self, page, offer):
        return None

    def image_url(self, url):
        return url
