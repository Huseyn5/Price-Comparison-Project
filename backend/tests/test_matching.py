import pytest

import matching as m


@pytest.mark.parametrize("name, category", [
    ("Apple iPhone 17 256GB - Black (Unlocked)", "phones"),
    ("Clear Case for iPhone 17", "accessories"),
    ("iPhone 17 Silicone Case", "accessories"),
    ("Lenovo Tab One Tablet with Case, 8.7 HD", "tablets"),
    ("MSI Crosshair 18 Laptop, GeForce RTX 5070", "laptops"),
    ("GIGABYTE GeForce RTX 5060 Windforce 8GB", "graphics-cards"),
    ("Acer Nitro 30-Inch Curved Gaming Monitor", "monitors"),
    ("Samsung Galaxy Watch 8", "smartwatches"),
    ("Bose QuietComfort Headphones - Sandstone", "headphones"),
    ("Canon EOS R8 Mirrorless Camera Body", "cameras"),
    ("Arlo Indoor Privacy Camera 2K", "other"),
    ("LEGO Editions Soccer Ball", "other"),
])
def test_classify(name, category):
    assert m.classify(name) == category


def test_condition_and_carrier_plans():
    assert m.condition("Dell Latitude 5420 (Recertified)") == "refurbished"
    assert m.condition("Used Canon M6 II") == "used"
    assert m.condition("Canon EOS R8") == "new"
    assert m.is_carrier_plan("Freedom Mobile Apple iPhone 17 256GB")
    assert not m.is_carrier_plan("Apple iPhone 17 256GB Unlocked")


def test_identifiers():
    assert m.clean_gtin("0199275240782") == "199275240782"
    assert m.clean_gtin("199275240783") == ""      # wrong check digit
    assert m.clean_gtin("0000000000000") == ""
    assert m.clean_model("NX.KDEAA.00F") == "NXKDEAA00F"
    assert m.clean_model("BLACK") == ""


def test_price_problem():
    assert m.price_problem(5000, "laptops", [], None)
    assert m.price_problem(30000, "laptops", [90000, 95000], None)
    assert m.price_problem(20000, "laptops", [], 90000)
    assert not m.price_problem(80000, "laptops", [90000], 95000)
