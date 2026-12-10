"""Network access policy for the editor/runtime HTTP API.

The API has no user accounts. It is meant for the Brewie touchscreen
(loopback) and for browsers on the home network that load the Brewie's own
UI. This module enforces the parts of that model a browser cannot bypass:

* Host allow-list: refuse requests whose Host header is a public DNS name.
  This defeats DNS rebinding, where a malicious site points its own domain at
  the Brewie's LAN address so the browser treats the API as same-origin.
* CORS: only reflect origins on the same host as the request (any port, so
  the UI on :8080 can call the API on :8081), plus explicit extra origins.

A non-browser client on the LAN can still forge an Origin header; protecting
against that requires authentication and is out of scope for this policy.
"""

import ipaddress
import os
from urllib.parse import urlparse

# Suffixes that are resolved only inside the home network (mDNS, router DNS,
# RFC 8375) and therefore cannot be registered by an outside attacker.
LOCAL_NAME_SUFFIXES = (".local", ".lan", ".home.arpa", ".internal")


def _split_env(name):
    raw = os.environ.get(name, "")
    return [item.strip().lower().rstrip(".") for item in raw.split(",") if item.strip()]


def _normalize_host(hostname):
    return (hostname or "").strip().lower().rstrip(".")


def is_ip_literal(hostname):
    try:
        ipaddress.ip_address(_normalize_host(hostname).strip("[]"))
        return True
    except ValueError:
        return False


def is_loopback_host(hostname):
    host = _normalize_host(hostname)
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def host_is_allowed(hostname):
    """Return whether a request Host name may reach the API."""
    host = _normalize_host(hostname)
    if not host:
        return False
    if is_loopback_host(host) or is_ip_literal(host):
        return True
    if "." not in host:
        # Single-label names ("brewie") come from the router or hosts file.
        return True
    if host.endswith(LOCAL_NAME_SUFFIXES):
        return True
    return host in _split_env("BREWIE_ALLOWED_HOSTS")


def request_hostname(host_header):
    """Extract the host name from a Host header value (with optional port)."""
    return urlparse("//" + (host_header or "")).hostname


def origin_matches_host(origin, host_header):
    """Same host name (any port), or both sides are loopback aliases."""
    origin_host = urlparse(origin or "").hostname
    request_host = request_hostname(host_header)
    if not origin_host or not request_host:
        return False
    if _normalize_host(origin_host) == _normalize_host(request_host):
        return True
    return is_loopback_host(origin_host) and is_loopback_host(request_host)


def origin_is_allowed(origin, host_header):
    """Return whether a browser Origin may call this API."""
    if not origin:
        return False
    if origin_matches_host(origin, host_header):
        return True
    normalized = origin.strip().lower().rstrip("/")
    return normalized in {item.rstrip("/") for item in _split_env("BREWIE_ALLOWED_ORIGINS")}
