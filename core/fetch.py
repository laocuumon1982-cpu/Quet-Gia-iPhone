"""Tải trang web. Ưu tiên curl_cffi (giả lập Chrome, ít bị chặn), không có thì dùng requests.
Mỗi luồng giữ 1 phiên (Session) riêng -> dùng lại kết nối (keep-alive), không phải bắt tay TLS lại mỗi trang."""
import threading
import time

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

_local = threading.local()


class FetchError(Exception):
    pass


def _session():
    s = getattr(_local, "s", None)
    if s is None:
        try:
            s = _http.Session(**_IMPERSONATE)
        except TypeError:
            s = _http.Session()
        try:
            s.headers.update(HEADERS)
        except Exception:      # noqa: BLE001
            pass
        _local.s = s
    return s


def get_html(url: str, timeout: float = 25, retries: int = 1) -> str:
    last = None
    for k in range(retries + 1):
        try:
            r = _session().get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        except Exception as e:  # noqa: BLE001
            last = FetchError(f"Không kết nối được: {e}")
            _local.s = None                       # phiên hỏng -> tạo lại
            time.sleep(0.6 * (k + 1))
            continue
        if r.status_code in (429, 502, 503, 504) and k < retries:
            time.sleep(1.5 * (k + 1))
            continue
        if r.status_code != 200:
            raise FetchError(f"HTTP {r.status_code}")
        r.encoding = "utf-8"
        return r.text
    raise last or FetchError("Không tải được trang")


def post_json(url: str, data, timeout: float = 60):
    import json
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    r = _http.post(url, data=body, headers={"Content-Type": "application/json"},
                   timeout=timeout, allow_redirects=True)
    return r.status_code, r.text
