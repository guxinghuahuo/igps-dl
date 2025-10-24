from __future__ import annotations
from pathlib import Path
from datetime import datetime
import httpx, os
from igps_dl.config import SETTINGS
from igps_dl.net.client import build_client, with_retry
from igps_dl.models.activity import ActivityDetail

DETAIL_API = f"{SETTINGS.base_api}/web-analyze/activity/queryActivityDetail"
DL_API     = f"{SETTINGS.base_api}/web-analyze/activity/getDownloadUrl"

def get_detail(ride_id: int) -> ActivityDetail:
    with build_client() as c:
        def do():
            r = c.get(f"{DETAIL_API}/{ride_id}")
            r.raise_for_status()
            j = r.json()
            if j.get("code") != 0:
                raise RuntimeError(f"detail api error: {j}")
            return ActivityDetail.model_validate(j["data"])
        return with_retry(do)

def get_download_url(ride_id: int) -> str:
    with build_client() as c:
        def do():
            r = c.get(f"{DL_API}/{ride_id}")
            r.raise_for_status()
            j = r.json()
            if j.get("code") != 0 or not j.get("data"):
                raise RuntimeError(f"download-url api error: {j}")
            return j["data"]
        return with_retry(do)

def _name_from_start_time(start: str) -> str:
    ts = datetime.strptime(start, "%Y-%m-%d %H:%M:%S")
    return ts.strftime("ride-0-%Y-%m-%d-%H-%M-%S.fit")

def download_fit(ride_id: int, dest_dir: Path | None = None) -> Path:
    dest_dir = dest_dir or SETTINGS.download_dir
    detail = get_detail(ride_id)
    url = get_download_url(ride_id)

    fname = _name_from_start_time(detail.startTime)
    outdir = dest_dir / str(ts_year(detail.startTime)) / str(ts_month(detail.startTime))
    outdir.mkdir(parents=True, exist_ok=True)
    outpath = outdir / fname

    if outpath.exists() and outpath.stat().st_size > 0:
        return outpath

    tmp = outpath.with_suffix(outpath.suffix + ".part")
    headers = {}
    pos = 0
    if tmp.exists():
        pos = tmp.stat().st_size
        if pos > 0:
            headers["Range"] = f"bytes={pos}-"

    # 下载 OSS 文件本身不需要 Authorization，但保留 UA
    with httpx.Client(timeout=60.0, headers={"User-Agent": "igps-dl/0.1"}, follow_redirects=True) as http:
        with http.stream("GET", url, headers=headers) as resp:
            if resp.status_code in (200, 206):
                mode = "ab" if "Range" in headers else "wb"
                with open(tmp, mode) as f:
                    for chunk in resp.iter_bytes():
                        f.write(chunk)
            else:
                resp.raise_for_status()

    os.replace(tmp, outpath)
    return outpath

def ts_year(start: str) -> int:
    return datetime.strptime(start, "%Y-%m-%d %H:%M:%S").year

def ts_month(start: str) -> int:
    return datetime.strptime(start, "%Y-%m-%d %H:%M:%S").month
