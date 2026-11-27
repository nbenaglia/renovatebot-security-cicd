"""Supplier endpoint health check.

!!! INTENTIONALLY VULNERABLE !!!
urllib3 1.26.16 follows redirects across origins without stripping the
``Cookie`` header (CVE-2023-43804) or ``Proxy-Authorization`` (CVE-2024-37891).
A supplier endpoint redirecting to a third-party host would receive the
session cookie sent below. Fixed in urllib3 >= 1.26.19 / 2.2.2.
"""

from typing import Optional

import urllib3

_http = urllib3.PoolManager()


def check_supplier(url: str, session_cookie: Optional[str] = None, timeout: float = 5.0) -> bool:
    """Return True if the supplier endpoint answers with a 2xx status."""
    headers = {"Cookie": f"session={session_cookie}"} if session_cookie else {}
    response = _http.request(
        "GET",
        url,
        headers=headers,
        redirect=True,  # follows redirects, leaking the Cookie header on affected versions
        timeout=urllib3.Timeout(total=timeout),
    )
    return 200 <= response.status < 300
