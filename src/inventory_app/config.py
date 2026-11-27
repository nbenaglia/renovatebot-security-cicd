"""Configuration loading.

!!! INTENTIONALLY VULNERABLE !!!
PyYAML 5.3.1 + ``yaml.load(..., Loader=yaml.FullLoader)`` is affected by
CVE-2020-14343: a crafted YAML document can execute arbitrary code, e.g.

    !!python/object/new:tuple
    - !!python/object/new:map
      - !!python/name:eval
      - ["__import__('os').system('id')"]

The fix is upgrading PyYAML to >= 5.4 AND using ``yaml.safe_load``.
"""

from pathlib import Path
from typing import Any, Dict, Union

import yaml


def load_config(source: Union[str, Path]) -> Dict[str, Any]:
    """Load a YAML config from a file path or a raw YAML string."""
    path = Path(source) if not isinstance(source, Path) else source
    text = path.read_text(encoding="utf-8") if path.is_file() else str(source)
    # Vulnerable on PyYAML < 5.4 (CVE-2020-14343). Kept on purpose for the demo.
    data = yaml.load(text, Loader=yaml.FullLoader)  # noqa: S506
    return data or {}
