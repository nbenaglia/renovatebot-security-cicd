from unittest import mock

from inventory_app import healthcheck


def _fake_response(status):
    resp = mock.Mock()
    resp.status = status
    return resp


def test_check_supplier_ok_sends_cookie():
    with mock.patch.object(healthcheck._http, "request", return_value=_fake_response(200)) as req:
        assert healthcheck.check_supplier("https://supplier.example/health", "abc")
    assert req.call_args.kwargs["headers"] == {"Cookie": "session=abc"}


def test_check_supplier_failure():
    with mock.patch.object(healthcheck._http, "request", return_value=_fake_response(503)):
        assert not healthcheck.check_supplier("https://supplier.example/health")
