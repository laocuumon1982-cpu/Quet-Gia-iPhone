"""Mở trang bằng Microsoft Edge chạy ẩn (Playwright, dùng Edge có sẵn trên Windows 10/11) để:
  - bấm lần lượt từng nút màu rồi đọc giá của màu đó (24hStore, FPT Shop, Hoàng Hà – giá đổi theo màu bằng JavaScript)
  - lấy HTML sau khi trang chạy JavaScript (dự phòng)."""
import threading

# Đánh dấu các nút màu: phần tử nhỏ nhất có chữ là tên màu, bấm được, nằm gần tên máy (H1)
_MARK_JS = r"""(words) => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  document.querySelectorAll('[data-qgi]').forEach(e => e.removeAttribute('data-qgi'));
  const h1 = document.querySelector('h1');
  const top0 = h1 ? h1.getBoundingClientRect().top + window.scrollY : 0;
  const out = [], seen = new Set();
  const els = document.querySelectorAll('button,a,label,li,p,div,span,strong,b');
  for (const el of els) {
    const t = norm(el.innerText);
    if (!t || t.length > 32 || /\d/.test(t)) continue;
    const lt = t.toLowerCase();
    if (!words.some(w => lt === w || lt.startsWith(w + ' '))) continue;
    if (/cam kết|giá|mua|trả góp|thu cũ|ưu đãi|xem|chi tiết|camera|đánh giá|so sánh|giao hàng/.test(lt)) continue;
    if ([...el.children].some(ch => norm(ch.innerText) === t)) continue;          // lấy phần tử trong cùng
    const r = el.getBoundingClientRect();
    if (r.width < 8 || r.height < 8) continue;
    const y = r.top + window.scrollY;
    if (h1 && (y < top0 - 300 || y > top0 + 1600)) continue;                      // gần khu vực mua hàng
    let c = el, ok = false;
    for (let k = 0; k < 5 && c; k++, c = c.parentElement) {
      const cs = getComputedStyle(c);
      if (cs.cursor === 'pointer' || /^(BUTTON|A|LABEL)$/.test(c.tagName) || c.getAttribute('role') === 'button'
          || c.querySelector(':scope > input[type=radio]')) { ok = true; break; }
    }
    if (!ok || seen.has(lt)) continue;
    seen.add(lt);
    el.setAttribute('data-qgi', String(out.length));
    out.push(t);
  }
  return out;
}"""

# Bấm 1 nút màu (bằng JavaScript nên không bị popup/cookie che)
_CLICK_JS = r"""(i) => {
  const el = document.querySelector('[data-qgi="' + i + '"]');
  if (!el) return false;
  let c = el;
  for (let k = 0; k < 5 && c; k++, c = c.parentElement) {
    if (/^(BUTTON|A|LABEL)$/.test(c.tagName) || getComputedStyle(c).cursor === 'pointer') break;
  }
  (c || el).click();
  const inp = (c || el).querySelector && (c || el).querySelector('input[type=radio]');
  if (inp) inp.click();
  return true;
}"""

# Đọc giá: theo nhãn (vd "Giá Mua Ngay") hoặc giá đầu tiên sau tên máy
_PRICE_JS = r"""(label) => {
  const PR = /(\d{1,3}(?:[.,]\d{3}){2,})\s*(?:đ|₫)(?!\s*\/)/;
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  let soft = false;                       // nhãn bắt đầu bằng "~": không thấy theo nhãn thì lấy giá chữ to nhất
  if (label && label[0] === '~') { soft = true; label = label.slice(1); }
  if (label) {
    // Ô có nhãn (vd 24hStore "Giá Mua Ngay"): chỉ lấy giá CHỮ TO trong đúng ô đó, đang hiện trên màn hình,
    // bỏ giá chữ nhỏ bị gạch ngang và bỏ các khung ẩn (popup, thanh mua nhanh...)
    const L = label.toLowerCase();
    const vis = e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
      return r.width > 2 && r.height > 2 && cs.visibility !== 'hidden' && cs.display !== 'none' && parseFloat(cs.opacity || 1) > 0.05; };
    const struck = (e, stop) => { for (let c = e; c && c !== stop.parentElement; c = c.parentElement) {
      if (/line-through/.test(getComputedStyle(c).textDecorationLine) || c.tagName === 'DEL' || c.tagName === 'S' || c.tagName === 'STRIKE') return true; }
      return false; };
    const PX = /^(\d{1,3}(?:[.,]\d{3}){2,})\s*(?:đ|₫|VNĐ|vnđ)?$/;
    const labels = [...document.querySelectorAll('body *')].filter(e => {
      const t = norm(e.innerText).toLowerCase();
      if (!(t === L || (t.length < 40 && t.startsWith(L) && !PR.test(t)))) return false;
      if ([...e.children].some(ch => norm(ch.innerText).toLowerCase().startsWith(L))) return false;
      return vis(e);
    });
    for (const e of labels) {
      const lr = e.getBoundingClientRect();
      let c = e.parentElement;
      for (let k = 0; k < 4 && c; k++, c = c.parentElement) {
        let best = null, bestSize = 0;
        for (const x of c.querySelectorAll('*')) {
          const t = norm(x.innerText);
          if (!t || t.length > 24) continue;
          const m = PX.exec(t);
          if (!m) continue;
          if ([...x.children].some(ch => norm(ch.innerText) === t)) continue;
          if (!vis(x) || struck(x, c)) continue;
          const r = x.getBoundingClientRect();
          if (r.bottom < lr.top - 2) continue;                 // giá nằm trên nhãn -> không phải của ô này
          const size = parseFloat(getComputedStyle(x).fontSize) || 0;
          if (size > bestSize + 0.5) { best = m[1]; bestSize = size; }
        }
        if (best) return best;
      }
    }
    if (!soft) return null;
  }
  // Không có nhãn: giá bán chính = số tiền chữ TO NHẤT gần tên máy (bỏ giá gạch ngang, giá trả góp /tháng)
  const h1 = document.querySelector('h1');
  const top0 = h1 ? h1.getBoundingClientRect().top + window.scrollY : 0;
  let best = null, bestSize = 0;
  for (const e of document.querySelectorAll('body *')) {
    const t = norm(e.innerText);
    if (!t || t.length > 24) continue;
    const m = /^(\d{1,3}(?:[.,]\d{3}){2,})\s*(?:đ|₫|VNĐ|vnđ)?$/.exec(t);
    if (!m) continue;
    if ([...e.children].some(ch => norm(ch.innerText) === t)) continue;
    const cs = getComputedStyle(e);
    let lt = false;
    for (let c = e, k = 0; c && k < 3; c = c.parentElement, k++) {
      if (/line-through/.test(getComputedStyle(c).textDecorationLine) || c.tagName === 'DEL' || c.tagName === 'S') lt = true;
    }
    if (lt) continue;
    const r = e.getBoundingClientRect();
    if (r.width < 5 || r.height < 5) continue;
    const y = r.top + window.scrollY;
    if (h1 && (y < top0 - 250 || y > top0 + 1500)) continue;
    const size = parseFloat(cs.fontSize) || 0;
    if (size > bestSize + 0.5) { best = m[1]; bestSize = size; }
  }
  return best;
}"""

_PRICE_READY_JS = r"""() => /\d{1,3}(?:[.,]\d{3}){2,}\s*(?:đ|₫)/.test(document.body ? document.body.innerText : '')"""


# Chặn những thứ không cần để đọc giá: ảnh, video, font, quảng cáo/thống kê, chat -> trang tải nhanh hơn nhiều
_BLOCK_HOSTS = ("google-analytics", "googletagmanager", "doubleclick", "googlesyndication", "facebook", "fbcdn",
                "tiktok", "zalo", "hotjar", "clarity.ms", "criteo", "adservice", "youtube", "ytimg", "subiz",
                "onesignal", "chatbot", "messenger", "tawk", "insider", "moengage", "smartlook", "mouseflow",
                "cdn.jsdelivr.net/npm/@sentry", "sentry", "newrelic", "accesstrade", "adsrv", "yandex")


def _route(r):
    req = r.request
    if req.resource_type in ("image", "media", "font") or any(h in req.url for h in _BLOCK_HOSTS):
        return r.abort()
    return r.continue_()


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
        self._ctx = self._browser.new_context(locale="vi-VN", viewport={"width": 1366, "height": 900},
                                              geolocation=None, permissions=[])
        self._ctx.route("**/*", _route)

    def _ensure(self):
        if self.failed:
            raise RuntimeError(self.failed)
        if not self._browser:
            try:
                self._start()
            except Exception as e:          # noqa: BLE001
                self.failed = str(e)
                raise

    def _open(self, url, timeout):
        page = self._ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)
        try:
            page.wait_for_function(_PRICE_READY_JS, timeout=15000)
        except Exception:                   # noqa: BLE001
            pass
        page.wait_for_timeout(250)
        return page

    def get_html(self, url, timeout=30):
        with self._lock:
            self._ensure()
            page = self._open(url, timeout)
            try:
                return page.content()
            finally:
                page.close()

    def color_prices(self, url, words, label=None, timeout=30):
        """Trả về (html, [(tên màu, giá int|None)]) – bấm từng màu rồi đọc giá."""
        with self._lock:
            self._ensure()
            page = self._open(url, timeout)
            try:
                html = page.content()
                colors = page.evaluate(_MARK_JS, [w.lower() for w in words])
                out = []
                for i, name in enumerate(colors):
                    try:
                        if i:
                            page.evaluate(_MARK_JS, [w.lower() for w in words])   # đánh dấu lại (trang có thể vẽ lại)
                        before_url = page.url
                        prev = page.evaluate(_PRICE_JS, label) if i else None
                        page.evaluate(_CLICK_JS, i)
                        p = self._stable_price(page, label, before_url, prev)
                    except Exception:       # noqa: BLE001
                        p = None
                    out.append((name, int("".join(ch for ch in p if ch.isdigit())) if p else None))
                return html, out
            finally:
                page.close()

    @staticmethod
    def _stable_price(page, label, before_url, prev=None, max_ms=2500, same_ms=1200):
        """Đọc giá ngay khi ổn định: 2 lần đọc liên tiếp (cách 200ms) giống nhau -> lấy, tối đa ~2.5 giây.
        Nếu giá vẫn bằng giá màu trước thì chờ thêm (tới ~1.2 giây) phòng trang cập nhật giá chậm."""
        page.wait_for_timeout(250)
        if page.url != before_url:                 # bấm màu làm đổi trang (vd FPT đổi ?sku=)
            try:
                page.wait_for_load_state("domcontentloaded", timeout=8000)
                page.wait_for_function(_PRICE_READY_JS, timeout=8000)
            except Exception:                      # noqa: BLE001
                pass
        last, waited = page.evaluate(_PRICE_JS, label), 250
        while waited < max_ms:
            page.wait_for_timeout(200)
            waited += 200
            cur = page.evaluate(_PRICE_JS, label)
            if cur and cur == last and (cur != prev or waited >= same_ms):
                return cur
            last = cur
        return last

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
