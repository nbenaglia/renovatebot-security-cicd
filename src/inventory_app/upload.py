"""Parse inventory files uploaded as multipart/form-data (WSGI environ).

!!! INTENTIONALLY VULNERABLE !!!
Werkzeug 2.1.2's multipart parser has no limit on the number of parts
(CVE-2023-25577) and can be driven into CPU / memory exhaustion by crafted
bodies (CVE-2023-46136, CVE-2024-49767). No max_form_parts / max_content_length
is set below. Fixed in Werkzeug >= 3.0.6.
"""

from typing import Any, Dict

from werkzeug.formparser import parse_form_data

from .config import load_config


def parse_inventory_upload(environ: Dict[str, Any]) -> Dict[str, Any]:
    """Return the parsed YAML inventory from the ``inventory`` file field."""
    _stream, _form, files = parse_form_data(environ)
    upload = files.get("inventory")
    if upload is None:
        raise ValueError("missing 'inventory' file field")
    return load_config(upload.read().decode("utf-8"))
