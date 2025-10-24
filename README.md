# igps-dl

自用脚本：登录 iGPSPORT 云端，枚举活动并批量下载（FIT/GPX/TCX）。
- 环境：Conda + uv
- 自动化：Playwright（人机协作登录，保存 Cookie）
- 直连：httpx（可选，后续通过抓包识别接口）