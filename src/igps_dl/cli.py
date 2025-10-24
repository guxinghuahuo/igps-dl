from typer import Typer, Option
from rich import print as rprint
from rich.table import Table

from igps_dl.auth.playwright_login import headful_login, is_storage_available
from igps_dl.spiders.activities import list_activities
from igps_dl.downloader.downloaders import download_fit
from igps_dl.config import SETTINGS

app = Typer(help="iGPSPORT 批量导出工具（自用）", no_args_is_help=True)

@app.command("hello")
def hello():
    rprint("[bold green]igps-dl CLI 就绪！[/bold green]")

@app.command("login")
def login(
    headless: bool = Option(False, "--headless", help="无头浏览器（默认关闭，便于手动过验证码/扫码）"),
    auto: bool = Option(False, "--auto", help="自动检测登录完成（默认手动回车确认）"),
    wait: int = Option(600, "--wait", help="（仅 --auto 生效）最大等待秒数"),
):
    mode = "auto" if auto else "manual"
    sp = headful_login(headful=not headless, mode=mode, max_wait_sec=wait)
    if is_storage_available():
        rprint(f"[bold green]✅ Cookie/Storage 已就绪：{sp}[/bold green]")
    else:
        rprint("[bold red]❌ 未检测到有效的登录存档[/bold red]")

@app.command("auth-cache")
def auth_cache(headful: bool = Option(False, "--headful", help="嗅探时显示浏览器窗口")):
    """用 Playwright 嗅探真实 XHR 请求头并缓存到 ~/.igps/auth_headers.json。"""
    from igps_dl.auth.web_token import sniff_auth_headers_via_playwright, HEADERS_CACHE
    hdrs = sniff_auth_headers_via_playwright(headful=headful)
    rprint("[bold green]已更新鉴权头缓存[/bold green] →", HEADERS_CACHE)
    # 为安全仅预览 Authorization 开头
    auth = hdrs.get("Authorization") or hdrs.get("authorization")
    if auth:
        rprint("Authorization 预览：", auth[:40] + ("..." if len(auth) > 40 else ""))
    else:
        rprint("[yellow]未捕获到 Authorization；已使用 fallback 头。若仍 403，请在浏览器里刷新列表页后再执行本命令。[/yellow]")

@app.command("debug-auth")
def debug_auth():
    """打印当前生效的鉴权请求头（已脱敏）。"""
    from igps_dl.auth.web_token import load_auth_headers_cache, build_auth_headers_fallback, HEADERS_CACHE
    hdrs = load_auth_headers_cache() or build_auth_headers_fallback()
    rprint("缓存文件：", HEADERS_CACHE)
    for k in ["Authorization", "authorization", "x-access-token", "token", "Origin", "Referer"]:
        v = hdrs.get(k)
        if not v:
            continue
        pv = (v[:40] + ("..." if len(v) > 40 else "")) if k.lower() in ("authorization", "x-access-token", "token") else v
        rprint(f"{k}: {pv}")

@app.command("list")
def list_cmd(
    from_date: str = Option(None, "--from-date", help="开始日期 YYYY-MM-DD"),
    to_date: str   = Option(None, "--to-date",   help="结束日期 YYYY-MM-DD"),
    page_size: int = Option(20, help="分页大小（接口通常为20）"),
    show: int      = Option(10, help="最多展示前 N 条"),
):
    acts = list(list_activities(from_date=from_date, to_date=to_date, page_size=page_size))
    rprint(f"[bold]共发现 {len(acts)} 条活动[/bold]")
    table = Table(title="Activities")
    table.add_column("rideId", justify="right")
    table.add_column("date")
    table.add_column("title")
    table.add_column("distance(m)")
    for a in acts[:show]:
        table.add_row(str(a.rideId), a.startTime, a.title, f"{a.rideDistance:.0f}")
    from rich.console import Console
    Console().print(table)

@app.command("download")
def download_cmd(
    ride_id: int = Option(None, help="指定单个 rideId 下载（若不指定则按筛选批量）"),
    from_date: str = Option(None, "--from-date", help="开始日期 YYYY-MM-DD"),
    to_date: str   = Option(None, "--to-date",   help="结束日期 YYYY-MM-DD"),
    out: str       = Option(str(SETTINGS.download_dir), help="输出目录"),
    limit: int     = Option(0, help="最多下载前 N 条（0 表示不限制）"),
):
    from pathlib import Path
    outdir = Path(out); outdir.mkdir(parents=True, exist_ok=True)

    if ride_id:
        p = download_fit(ride_id, dest_dir=outdir)
        rprint(f"✅ 下载完成：{p}")
        return

    acts = list(list_activities(from_date=from_date, to_date=to_date))
    if limit and limit > 0:
        acts = acts[:limit]
    rprint(f"计划下载 {len(acts)} 条 .fit")

    ok, fail = 0, []
    for a in acts:
        try:
            p = download_fit(a.rideId, dest_dir=outdir)
            rprint(f"[green]✓[/green] {a.rideId} -> {p.name}")
            ok += 1
        except Exception as e:
            rprint(f"[red]✗[/red] {a.rideId} 失败：{e}")
            fail.append(a.rideId)
    rprint(f"[bold]完成：成功 {ok}，失败 {len(fail)}[/bold]")
    if fail:
        rprint(f"失败 rideId: {fail}")

if __name__ == "__main__":
    app()
