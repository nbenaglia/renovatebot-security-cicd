import pytest

from inventory_app.config import load_config
from inventory_app.inventory import Inventory, Item
from inventory_app.report import render_report

YAML = """
items:
  - {sku: X1, name: Widget, quantity: 2, price: 1.5}
  - {sku: X2, name: Gadget, quantity: 10, price: 3.0}
"""


def test_load_config_from_string():
    cfg = load_config(YAML)
    assert len(cfg["items"]) == 2


def test_inventory_totals_and_low_stock():
    inv = Inventory.from_config(load_config(YAML))
    assert inv.total_value == 33.0
    assert [i.sku for i in inv.low_stock(5)] == ["X1"]


def test_add_merges_and_remove_checks_stock():
    inv = Inventory()
    inv.add(Item("S", "Screw", 5, 0.1))
    inv.add(Item("S", "Screw", 5, 0.1))
    assert inv.items["S"].quantity == 10
    with pytest.raises(ValueError):
        inv.remove("S", 11)


def test_render_report():
    html = render_report(Inventory.from_config(load_config(YAML)))
    assert "Widget" in html and "Total value: 33.0" in html
