import httpx
from typing import Optional

KMOOC_API_KEY = "62eb617cc2ca2a88db904d8fb5394cd5d82147a7bd5881174b5a5b8f39006556"
KMOOC_BASE_URL = "https://apis.data.go.kr/B552881/kmooc_v2_0"

def search_kmooc_courses(keyword: str, page_no: int = 1, num_of_rows: int = 5) -> list[dict]:
    url = f"{KMOOC_BASE_URL}/courseList_v2_0"
    params = {
        "ServiceKey": KMOOC_API_KEY,
        "pageNo": page_no,
        "numOfRows": num_of_rows,
        "keyword": keyword,
        "_type": "json",
    }
    try:
        resp = httpx.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("items", [])
        if isinstance(items, dict):
            items = [items]
        return [
            {
                "name": c.get("name", ""),
                "org_name": c.get("org_name", ""),
                "professor": c.get("professor", ""),
                "url": c.get("url", ""),
                "study_start": c.get("study_start", ""),
                "study_end": c.get("study_end", ""),
            }
            for c in items if c.get("public_yn") == "Y"
        ]
    except Exception:
        return []
