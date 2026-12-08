"""Rate limits key on the client address, so it must not be client-controlled."""

from types import SimpleNamespace

from app.core import client_ip as mod


def request(forwarded=None, host="10.0.0.1"):
    headers = {"X-Forwarded-For": forwarded} if forwarded else {}
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


def test_a_spoofed_first_entry_is_ignored():
    # The client claims to be 1.2.3.4; the proxy appended the real address
    assert mod.client_address(request("1.2.3.4, 198.51.100.7")) == "198.51.100.7"


def test_no_header_falls_back_to_the_socket_address():
    assert mod.client_address(request()) == "10.0.0.1"


def test_a_single_entry_is_the_proxys_view():
    assert mod.client_address(request("198.51.100.7")) == "198.51.100.7"


def test_hops_count_from_the_right(monkeypatch):
    monkeypatch.setattr(mod.settings, "TRUSTED_PROXY_HOPS", 2)
    assert mod.client_address(request("9.9.9.9, 198.51.100.7, 35.0.0.1")) == "198.51.100.7"


def test_zero_hops_ignores_the_header(monkeypatch):
    monkeypatch.setattr(mod.settings, "TRUSTED_PROXY_HOPS", 0)
    assert mod.client_address(request("198.51.100.7")) == "10.0.0.1"
