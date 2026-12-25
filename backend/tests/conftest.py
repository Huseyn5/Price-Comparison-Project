import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import db  # noqa: E402


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE", tmp_path / "test.db")
    monkeypatch.setattr(config, "IMAGE_DIR", tmp_path / "images")
    db.init_db()
    connection = db.open_db()
    yield connection
    connection.close()


@pytest.fixture
def listing():
    def make(**changes):
        base = {
            "url": "https://www.canadacomputers.com/en/monitors/1/a.html",
            "name": "ASUS ROG Strix XG27AQDMGR 27 OLED Gaming Monitor", "brand": "ASUS", "gtin": "",
            "model": "XG27AQDMGR", "price": 69900, "regular_price": 89900,
            "availability": "in_stock", "image": "", "category": "monitors",
        }
        return {**base, **changes}
    return make
