"""Command line entry point."""

import argparse
import sys

from .config import load_config
from .inventory import Inventory
from .report import render_report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="inventory-app")
    parser.add_argument("config", help="path to the inventory YAML file")
    parser.add_argument("--threshold", type=int, default=5)
    parser.add_argument("--html", action="store_true", help="print an HTML report")
    args = parser.parse_args(argv)

    inventory = Inventory.from_config(load_config(args.config))

    if args.html:
        print(render_report(inventory))
        return 0

    for item in inventory.items.values():
        print(f"{item.sku:<8} {item.name:<20} qty={item.quantity:<5} value={item.value}")
    print(f"Total value: {inventory.total_value}")
    low = inventory.low_stock(args.threshold)
    if low:
        print("Low stock: " + ", ".join(i.sku for i in low), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
