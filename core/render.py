"""Mở trang bằng Microsoft Edge chạy ẩn (Playwright) khi HTML tải thẳng không có giá theo màu
(trang dựng giá bằng JavaScript). Edge có sẵn trên mọi máy Windows 10/11 nên không phải tải thêm trình duyệt."""
import threading

_PRICE_JS = r"""() => {
  const t = document.body ? document.body.innerText : "";
  const i = t.indexOf("Màu sắc");
  return i >= 0 && /\d{1,3}(\.\d{3}){2,}\s*[đ₫]|liên hệ|hết hàng/i.test(t.slice(i, i + 800));
}"""


class EdgeRenderer:
    def __init__(self, log=print):
        self.log = log
        self._pw = self._browser = self._ctx = None
        self.failed = None
        self._lock = threading.Lock()

    def _start(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        last = None
        for ch in ("msedge", "chrome", None):
            try:
                kw = {"channel": ch} if ch else {}
                self._browser = self._pw.chromium.launch(headless=True, **kw)
                self.log(f"  (mở trình duyệt ẩn: {ch or 'chromium'})")
                break
            except Exception as e:          # noqa: BLE001
                last = e
        if not self._browser:
            raise RuntimeError(f"Không mở được Edge/Chrome: {last}")
        self._ctx = self._browser.new_context(locale="vi-VN", viewport={"width": 1280, "height": 900})
        self._ctx.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "media", "font")
                        else r.continue_())

    def get_html(self, url, timeout=30):
        with self._lock:
            if self.failed:
                raise RuntimeError(self.failed)
            if not self._browser:
                try:
                    self._start()
                except Exception as e:      # noqa: BLE001
                    self.failed = str(e)
                    raise
            page = self._ctx.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)
                try:
                    page.wait_for_function(_PRICE_JS, timeout=15000)
                except Exception:           # noqa: BLE001
                    pass
                return page.content()
            finally:
                page.close()

    def close(self):
        for o in (self._ctx, self._browser):
            try:
                o and o.close()
            except Exception:               # noqa: BLE001
                pass
        try:
            self._pw and self._pw.stop()
        except Exception:                   # noqa: BLE001
            pass
