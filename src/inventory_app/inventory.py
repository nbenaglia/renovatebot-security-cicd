"""Very small in-memory inventory model."""

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class Item:
    sku: str
    name: str
    quantity: int = 0
    price: float = 0.0

    @property
    def value(self) -> float:
        return round(self.quantity * self.price, 2)


@dataclass
class Inventory:
    items: Dict[str, Item] = field(default_factory=dict)

    @classmethod
    def from_config(cls, config: dict) -> "Inventory":
        inv = cls()
        for raw in config.get("items", []):
            inv.add(Item(**raw))
        return inv

    def add(self, item: Item) -> None:
        if item.sku in self.items:
            self.items[item.sku].quantity += item.quantity
        else:
            self.items[item.sku] = item

    def remove(self, sku: str, quantity: int) -> None:
        item = self.items[sku]
        if quantity > item.quantity:
            raise ValueError(f"not enough stock for {sku}")
        item.quantity -= quantity

    def low_stock(self, threshold: int = 5) -> List[Item]:
        return [i for i in self.items.values() if i.quantity < threshold]

    @property
    def total_value(self) -> float:
        return round(sum(i.value for i in self.items.values()), 2)
