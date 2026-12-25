import re

from .base import Store, cents, first

SEGMENTS = {
    "laptops": "gaming-laptops windows-laptops business-laptops chromebooks refurbished-laptops macbooks",
    "phones": "smartphones refurbished-cell-phones",
    "tablets": "android-tablets ipads refurbished-tablets",
    "smartwatches": "smart-watches",
    "monitors": "monitors 25-29-gaming-monitors 30-45-gaming-monitors 24-under-gaming-monitors "
                "46-inch-and-larger 25-29-home-office-monitors 24-under-home-office-monitors "
                "30-45-home-office-monitors portable-monitors",
    "headphones": "gaming-headsets over-ear-headphones on-ear-headphones true-wireless-earphones "
                  "in-ear-earbuds-headphones home-office-headsets",
    "speakers": "portable-bluetooth-speakers soundbars 2-0-speakers active-studio-monitors",
    "cameras": "action-cameras mirrorless-cameras dslr-cameras",
    "graphics-cards": "powered-by-nvidia powered-by-amd graphics-cards",
    "storage": "desktop-laptop-internal-ssds external-ssds external-hard-drives flash-drives "
               "microsd-cards desktop-internal-hard-drives",
}
CATEGORY = {segment: slug for slug, segments in SEGMENTS.items() for segment in segments.split()}


class CanadaComputers(Store):
    slug, name = "canada-computers", "Canada Computers"
    url = "https://www.canadacomputers.com/en/"
    hosts = ("www.canadacomputers.com",)
    image_hosts = ("ccimg1.canadacomputers.com",)
    sitemaps = (
        "https://www.canadacomputers.com/1_en_0_sitemap.xml",
        "https://www.canadacomputers.com/1_en_1_sitemap.xml",
    )

    def parse_sitemap(self, xml):
        for url, segment, text in re.findall(
            r"(https://www\.canadacomputers\.com/en/([a-z0-9-]+)/\d+/([a-z0-9-]+)\.html)", xml
        ):
            yield url, text.replace("-", " "), CATEGORY.get(segment)

    def parse(self, page, url):
        listing = super().parse(page, url)
        segment = re.search(r"/en/([a-z0-9-]+)/\d+/", url)
        listing["category"] = CATEGORY.get(segment.group(1)) if segment else None
        return listing

    def regular_price(self, page, offer):
        spec = first(offer.get("priceSpecification")) or {}
        return cents(spec.get("price")) if "Strikethrough" in str(spec.get("priceType")) else None
