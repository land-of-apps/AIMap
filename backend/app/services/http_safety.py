"""HTTP clients for talking to servers AIMap scans.

A scanned server is not trusted. If AIMap followed its redirects anywhere, a
scanned server could point AIMap's requests at an address only AIMap can
reach (a cloud metadata service, an internal admin page), and the live probe
would even store the answer. Redirects that stay on the same scheme, host and
port are still followed (many servers redirect /mcp to /mcp/); any other
redirect stops the request with CrossHostRedirect.
"""
from typing import Any

import httpx


class CrossHostRedirect(httpx.RequestError):
    """A scanned server answered with a redirect to another scheme, host or port."""


def _origin(url: httpx.URL) -> tuple[str, str, int | None]:
    return (url.scheme, url.host, url.port)


async def _refuse_cross_host_redirect(response: httpx.Response) -> None:
    # Called for every response, before httpx follows a redirect.
    if response.has_redirect_location:
        target = response.request.url.join(response.headers["Location"])
        if _origin(target) != _origin(response.request.url):
            raise CrossHostRedirect(
                f"Not following a redirect from {response.request.url} to another host: {target}",
                request=response.request,
            )


def scanner_client(**kwargs: Any) -> httpx.AsyncClient:
    """An httpx.AsyncClient that follows only same-host redirects."""
    kwargs["follow_redirects"] = True
    hooks = dict(kwargs.pop("event_hooks", None) or {})
    hooks["response"] = [*hooks.get("response", []), _refuse_cross_host_redirect]
    return httpx.AsyncClient(event_hooks=hooks, **kwargs)
