"""HTML report rendering and remote price fetching."""

from typing import Dict

import requests
from jinja2 import Template

from .inventory import Inventory

_REPORT_TEMPLATE = Template(
    """<html><body>
<h1>Inventory report</h1>
<table>
{% for item in items %}<tr {{ {'data-sku': item.sku}|xmlattr }}><td>{{ item.name }}</td><td>{{ item.quantity }}</td><td>{{ item.value }}</td></tr>
{% endfor %}</table>
<p>Total value: {{ total }}</p>
</body></html>"""
)


def render_report(inventory: Inventory) -> str:
    return _REPORT_TEMPLATE.render(
        items=list(inventory.items.values()), total=inventory.total_value
    )


def fetch_prices(url: str, timeout: float = 5.0) -> Dict[str, float]:
    """Fetch a ``{sku: price}`` JSON map from a remote endpoint."""
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return {str(k): float(v) for k, v in response.json().items()}
