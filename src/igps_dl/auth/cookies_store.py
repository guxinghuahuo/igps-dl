from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Iterable, Mapping, Any

from httpx import Cookies

def cookies_path() -> Path:
    return Path(os.path.expanduser("~")) / ".igps" / "cookies.json"

def load_cookies() -> Cookies:
    p = cookies_path()
    c = Cookies()
    if not p.exists():
        return c
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Playwright cookies 是列表：[{name, value, domain, path, ...}]
    for item in data:
        name = item.get("name")
        value = item.get("value")
        domain = item.get("domain")
        path = item.get("path", "/")
        if name and value:
            # httpx 的 Cookies 不需要 domain/path 时也能用，但加上更稳
            c.set(name, value, domain=domain, path=path)
    return c
