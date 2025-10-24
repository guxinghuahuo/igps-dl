from __future__ import annotations
import os
import json
from pathlib import Path
from typing import Literal
from playwright.sync_api import sync_playwright

# 登录入口（你的环境是 .cn）
LOGIN_URL = "https://login.passport.igpsport.cn/login?lang=zh-Hans"

def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

def storage_path() -> Path:
    return Path(os.path.expanduser("~")) / ".igps" / "igps_storage.json"

def cookies_path() -> Path:
    return Path(os.path.expanduser("~")) / ".igps" / "cookies.json"

def headful_login(
    headful: bool = True,
    mode: Literal["manual", "auto"] = "manual",
    max_wait_sec: int = 600,
) -> Path:
    """
    打开浏览器让你手动登录；成功后把 storage_state + cookies 落盘。
    mode="manual": 完成登录后回到终端按回车保存（推荐，最稳）。
    mode="auto"  : 简单自动检测是否跳出 login.passport.* 域（可能误判）。
    """
    sp = storage_path()
    cp = cookies_path()
    _ensure_parent(sp)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=not headful,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )

        # 如果已有存档，后续也会用；此处新建空白上下文
        ctx = browser.new_context(accept_downloads=True)
        page = ctx.new_page()

        print(f"👉 正在打开登录页：{LOGIN_URL}")
        page.goto(LOGIN_URL, wait_until="networkidle")

        if mode == "manual":
            print(
                "\n=== 手动登录模式 ===\n"
                "1) 请在弹出的浏览器里完成手机号/验证码/二次验证；\n"
                "2) 成功后建议进入“我的/运动/个人中心”任一页面以确保会话落地；\n"
                "3) 完成后回到“终端窗口”按下回车，我将保存会话。\n"
            )
            try:
                input("💡 登录完成后按回车继续保存会话...")
            except KeyboardInterrupt:
                print("\n用户中断。")
                raise SystemExit(1)
        else:
            # 简单的自动检测：只要当前 host 不再是 login.passport.* 就认为成功
            # 注意：有可能网站流程变化而误判，因此默认不用它
            import time, urllib.parse
            deadline = time.time() + max_wait_sec
            print(f"⏳ 自动检测登录，最长等待 {max_wait_sec} 秒...")
            while time.time() < deadline:
                try:
                    page.wait_for_load_state("networkidle", timeout=5_000)
                except Exception:
                    pass
                host = urllib.parse.urlparse(page.url or "").netloc.lower()
                if host and not host.startswith("login.passport."):
                    break
                time.sleep(1.0)

        # 保存 storage_state（包含 cookies/localStorage 等）
        ctx.storage_state(path=str(sp))

        # 再把 cookies 单独导出给 httpx 使用
        cookies = ctx.cookies()
        with open(cp, "w", encoding="utf-8") as f:
            json.dump(cookies, f, ensure_ascii=False, indent=2)

        # 做个简单可视化统计，帮助你确认是否“真的登录成功”
        total = len(cookies)
        by_domain = {}
        for c in cookies:
            d = c.get("domain") or ""
            by_domain[d] = by_domain.get(d, 0) + 1

        print("✅ 登录流程结束，已保存会话：")
        print(f"  storage_state: {sp}")
        print(f"  cookies      : {cp}（共 {total} 条，域名分布：{by_domain}）")

        ctx.close()
        browser.close()
        return sp

def is_storage_available() -> bool:
    p = storage_path()
    try:
        return p.exists() and p.stat().st_size > 10
    except Exception:
        return False
