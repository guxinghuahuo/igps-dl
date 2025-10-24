from __future__ import annotations
import os
from pathlib import Path
from dataclasses import dataclass

def _expand(p: str) -> str:
    return os.path.expandvars(os.path.expanduser(p))

@dataclass
class Settings:
    base_api: str = "https://prod.zh.igpsport.com/service/web-gateway"
    download_dir: Path = Path(_expand(os.getenv("DOWNLOAD_DIR", "~/igpsport")))
    page_size: int = int(os.getenv("IGPS_PAGE_SIZE", "20"))  # 该接口常见为 20
    req_type: int = int(os.getenv("IGPS_REQ_TYPE", "0"))
    sort: int = int(os.getenv("IGPS_SORT", "1"))

SETTINGS = Settings()
SETTINGS.download_dir.mkdir(parents=True, exist_ok=True)
