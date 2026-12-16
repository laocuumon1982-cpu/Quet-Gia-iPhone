"""Tải trang web. Ưu tiên curl_cffi (giả lập Chrome, ít bị chặn), không có thì dùng requests."""
try:
    from curl_cffi import requests as _http
    _IMPERSONATE = {"impersonate": "chrome"}
except Exception:  # pragma: no cover
    import requests as _http
    _IMPERSONATE = {}

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


class FetchError(Exception):
    pass


def get_html(url: str, timeout: float = 25) -> str:
    try:
        r = _http.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True, **_IMPERSONATE)
    except Exception as e:
        raise FetchError(f"Không kết nối được: {e}")
    if r.status_code != 200:
        raise FetchError(f"HTTP {r.status_code}")
    r.encoding = "utf-8"
    return r.text


def post_json(url: str, data, timeout: float = 60):
    import json
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    r = _http.post(url, data=body, headers={"Content-Type": "application/json"},
                   timeout=timeout, allow_redirects=True)
    return r.status_code, r.text
