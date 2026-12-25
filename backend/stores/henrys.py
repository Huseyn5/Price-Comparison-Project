import re
from urllib.parse import unquote

from .base import Store


class Henrys(Store):
    slug, name = "henrys", "Henry's"
    url = "https://www.henrys.com/"
    hosts = ("www.henrys.com",)
    image_hosts = ("images-us-prod.cms.commerce.dynamics.com",)
    # A camera shop: its "laptop" and "phone" items are cages, mounts and cables.
    categories = {"cameras", "headphones", "speakers", "storage", "accessories"}
    # Henry's own address redirects to its host's file server.
    sitemap_hosts = ("files-us-prod.cms.commerce.dynamics.com",)
    sitemaps = ("https://www.henrys.com/_msdyn365/sitemap/MA5pFi",)

    def __init__(self):
        super().__init__()
        self.client.hosts.update(self.sitemap_hosts)

    def parse_sitemap(self, xml):
        links = re.findall(r"<loc>(https://www\.henrys\.com/([^<]+)/(\d+)\.p)</loc>", xml)
        for url, slug, _id in sorted(links, key=lambda link: int(link[2])):  # newest last
            if "categories/" not in slug:  # duplicates of the short addresses
                yield url, unquote(slug).replace("-", " ").replace("/", " "), None
