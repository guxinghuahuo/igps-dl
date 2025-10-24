from __future__ import annotations
from typing import Generator, Iterable, Optional
from datetime import datetime
from igps_dl.config import SETTINGS
from igps_dl.models.activity import ActivityListResp, ActivityRow
from igps_dl.net.client import build_client, with_retry

LIST_API = f"{SETTINGS.base_api}/web-analyze/activity/queryMyActivity"

def _parse_date_dot(s: str) -> datetime:
    return datetime.strptime(s, "%Y.%m.%d")

def list_activities(from_date: Optional[str] = None, to_date: Optional[str] = None, page_size: int = SETTINGS.page_size) -> Generator[ActivityRow, None, None]:
    params = {"pageNo": 1, "pageSize": page_size, "reqType": SETTINGS.req_type, "sort": SETTINGS.sort}
    dt_from = datetime.strptime(from_date, "%Y-%m-%d").date() if from_date else None
    dt_to   = datetime.strptime(to_date, "%Y-%m-%d").date() if to_date else None

    with build_client() as client:
        def first_page():
            r = client.get(LIST_API, params=params)
            r.raise_for_status()
            j = r.json()
            if j.get("code") != 0:
                raise RuntimeError(f"API error: {j}")
            return j["data"]

        data = with_retry(first_page)
        page = ActivityListResp.model_validate(data)
        total_page = page.totalPage or 1
        yield from _filter_rows(page.rows, dt_from, dt_to)

        for p in range(2, total_page + 1):
            params["pageNo"] = p
            def next_page():
                r = client.get(LIST_API, params=params)
                r.raise_for_status()
                return r.json()["data"]
            data = with_retry(next_page)
            page = ActivityListResp.model_validate(data)
            yield from _filter_rows(page.rows, dt_from, dt_to)

def _filter_rows(rows: Iterable[ActivityRow], dt_from, dt_to):
    for row in rows:
        d = _parse_date_dot(row.startTime).date()
        if dt_from and d < dt_from:
            continue
        if dt_to and d > dt_to:
            continue
        yield row
