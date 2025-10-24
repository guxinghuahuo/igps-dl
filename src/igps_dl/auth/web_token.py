from __future__ import annotations
import json, os
from pathlib import Path
from typing import Dict, Optional, Tuple

STORAGE_PATH = Path(os.path.expanduser("~")) / ".igps" / "igps_storage.json"
HEADERS_CACHE = Path(os.path.expanduser("~")) / ".igps" / "auth_headers.json"

CANDIDATE_KEYS = [
    "token", "accessToken", "access_token",
    "Authorization", "authorization",
    "webToken", "igpsToken", "auth", "AUTHORIZATION"
]

def _load_storage_json() -> Dict:
    if not STORAGE_PATH.exists():
        return {}
    return json.loads(STORAGE_PATH.read_text(encoding="utf-8"))

def find_token_in_storage_state() -> Tuple[Optional[str], Dict[str, str]]:
    """从 storage_state 里扫描 localStorage 的常见键，尽力找 token。"""
    data = _load_storage_json()
    kv: Dict[str, str] = {}
    for origin in data.get("origins", []):
        if "igpsport" not in origin.get("origin", ""):
            continue
        for item in origin.get("localStorage", []):
            kv[item.get("name","")] = item.get("value","")
    token = None
    for k in CANDIDATE_KEYS:
        v = kv.get(k)
        if v:
            token = v
            break
    # 值可能是 JSON，再解一次
    if token and token.strip().startswith("{"):
        try:
            obj = json.loads(token)
            for k in ["token", "accessToken", "access_token", "value"]:
                if obj.get(k):
                    token = obj[k]
                    break
        except Exception:
            pass
    return token, kv

def save_auth_headers_cache(h: Dict[str, str]) -> None:
    HEADERS_CACHE.parent.mkdir(parents=True, exist_ok=True)
    HEADERS_CACHE.write_text(json.dumps(h, ensure_ascii=False, indent=2), encoding="utf-8")

def load_auth_headers_cache() -> Dict[str, str]:
    if not HEADERS_CACHE.exists():
        return {}
    try:
        return json.loads(HEADERS_CACHE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def build_auth_headers_fallback() -> Dict[str, str]:
    """
    兜底：用 storage_state 里扫到的 token 拼 Authorization，再补 Origin/Referer。
    """
    token, _ = find_token_in_storage_state()
    headers = {
        "User-Agent": "igps-dl/0.1 (python-httpx)",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://app.igpsport.cn",
        "Referer": "https://app.igpsport.cn/",
    }
    if token:
        headers["Authorization"] = token if token.lower().startswith("bearer ") else f"Bearer {token}"
        # 一些网关也接受自定义头；多放几个名字通常安全
        headers.setdefault("x-access-token", token.replace("Bearer ", ""))
        headers.setdefault("token", token.replace("Bearer ", ""))
    return headers

def sniff_auth_headers_via_playwright(headful: bool = False, wait_ms: int = 4000) -> Dict[str, str]:
    """
    打开 app 页面，用 route 捕获对 web-gateway 的首个 XHR 请求头，提炼出鉴权相关字段并写入缓存。
    """
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        raise RuntimeError("Playwright 未安装或不可用，请先 `uv run python -m playwright install chromium`") from e

    if not STORAGE_PATH.exists():
        raise RuntimeError("未发现 storage_state 文件，请先运行 `igps login` 完成一次登录。")

    captured: Dict[str, str] = {}

    def pick_auth_headers(all_headers: Dict[str, str]) -> Dict[str, str]:
        # all_headers 的 key 是小写
        result: Dict[str, str] = {}
        for k, v in all_headers.items():
            kl = k.lower()
            if kl in ("authorization", "x-access-token", "token"):
                result[k.capitalize() if k == "authorization" else k] = v
        # 补上来源
        result["Origin"] = "https://app.igpsport.cn"
        result["Referer"] = "https://app.igpsport.cn/"
        result["User-Agent"] = "igps-dl/0.1 (python-httpx)"
        return result

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headful, args=["--disable-blink-features=AutomationControlled"])
        ctx = browser.new_context(storage_state=str(STORAGE_PATH))
        page = ctx.new_page()

        def _route(route, request):
            url = request.url
            if "/service/web-gateway/" in url:
                # 抓到第一条就够了
                hdrs = request.headers
                nonlocal captured
                captured = pick_auth_headers(hdrs)
                # 不阻断请求
                route.continue_()
            else:
                route.continue_()

        page.route("**/*", _route)
        page.goto("https://app.igpsport.cn/sport/history/list", wait_until="networkidle")
        page.wait_for_timeout(wait_ms)  # 给前端时间发起 XHR

        ctx.close()
        browser.close()

    if not captured:
        # 仍未捕获到就退回到 storage_state 的 token 拼头
        captured = build_auth_headers_fallback()

    save_auth_headers_cache(captured)
    return captured
