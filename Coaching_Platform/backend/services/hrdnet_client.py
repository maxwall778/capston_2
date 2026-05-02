# backend/services/hrdnet_client.py
import httpx
import xmltodict
from typing import Optional

HRDNET_API_KEY = "45c312f3-2132-415f-9ef6-b7993b58725a"
HRDNET_URL = "https://www.work24.go.kr/cm/openApi/call/hr/callOpenApiSvcInfo310L01.do"

def search_training_courses(keyword: str, ncs_cd: str = "", page_num: int = 1, page_size: int = 5) -> list[dict]:
    params = {
        "authKey": HRDNET_API_KEY,
        "returnType": "XML",
        "outType": "1",
        "pageNum": page_num,
        "pageSize": page_size,
        "srchTraProcessNm": keyword,
        "srchNcsMainCd": ncs_cd,
        "srchTraTargetSe": "0",  # 전체
    }
    try:
        resp = httpx.get(HRDNET_URL, params=params, timeout=10)
        resp.raise_for_status()
        parsed = xmltodict.parse(resp.text)
        scn_list = parsed.get("HRDNet", {}).get("srchList", {}).get("scn_list", [])
        if isinstance(scn_list, dict):
            scn_list = [scn_list]
        return [
            {
                "title": c.get("title", ""),
                "start": c.get("traStartDate", ""),
                "end": c.get("traEndDate", ""),
                "url": c.get("titleLink", ""),
                "ncs_cd": c.get("ncsCd", ""),
                "satisfaction": c.get("stdgScor", ""),
            }
            for c in scn_list
        ]
    except Exception:
        return []
