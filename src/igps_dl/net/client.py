from __future__ import annotations
import httpx, time
from typing import Callable, Any
from igps_dl.auth.cookies_store import load_cookies
from igps_dl.auth.web_token import load_auth_headers_cache, build_auth_headers_fallback

DEFAULT_TIMEOUT = httpx.Timeout(30.0, connect=30.0)

def build_client() -> httpx.Client:
    headers = load_auth_headers_cache()
    if not headers:
        headers = build_auth_headers_fallback()
    return httpx.Client(
        timeout=DEFAULT_TIMEOUT,
        cookies=load_cookies(),
        headers=headers,
        follow_redirects=True,
    )

def with_retry(fn: Callable[[], Any], retries: int = 3, backoff: float = 0.8):
    last = None
    for i in range(retries):
        try:
            return fn()
        except Exception as e:
            last = e
            time.sleep(backoff * (2 ** i))
    raise last
