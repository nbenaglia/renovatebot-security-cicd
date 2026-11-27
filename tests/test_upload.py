import pytest
from werkzeug.test import EnvironBuilder

from inventory_app.upload import parse_inventory_upload

YAML = b"items:\n  - {sku: U1, name: Upload, quantity: 1, price: 2.0}\n"


def _environ(data):
    return EnvironBuilder(method="POST", data=data).get_environ()


def test_parse_inventory_upload():
    from io import BytesIO

    cfg = parse_inventory_upload(_environ({"inventory": (BytesIO(YAML), "inv.yaml")}))
    assert cfg["items"][0]["sku"] == "U1"


def test_parse_inventory_upload_missing_field():
    with pytest.raises(ValueError):
        parse_inventory_upload(_environ({"other": "x"}))
