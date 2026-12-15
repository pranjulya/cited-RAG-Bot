"""Shared HTTP request construction for outbound provider calls."""

from __future__ import annotations

from urllib.request import Request


def json_bearer_request(url: str, body: bytes, api_key: str) -> Request:
    """POST JSON with a bearer token that is not copied onto redirects.

    urllib's redirect handler copies ordinary headers and only drops
    content-length and content-type. An unredirected Authorization header
    is sent on the first hop and omitted from every later hop.
    """
    request = Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    request.add_unredirected_header("Authorization", f"Bearer {api_key}")
    return request
