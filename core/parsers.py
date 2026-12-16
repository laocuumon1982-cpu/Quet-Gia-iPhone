"""Bộ đọc giá cho từng web đối thủ.

Mỗi bộ đọc có:
  - is_category(url): link là trang danh mục hay trang sản phẩm
  - product_links(html): (trang danh mục) các link sản phẩm
  - parse_product(html): {model, dung_luong, mau:[{ten,gia,trang_thai}], link_dung_luong:[...]}
"""
import html as _html
import re
from urllib.parse import urljoin, urlparse

PRICE_RE = re.compile(r"^\d{1,3}(?:\.\d{3}){2,}\s*[đ₫]$")
OUT_RE = re.compile(r"(hết hàng|tạm hết|ngừng kinh doanh|đặt trước|liên hệ|sắp về|sắp có hàng)", re.I)
CAP_RE = re.compile(r"(\d+)\s?(GB|TB)\b", re.I)


def text_tokens(html: str):
    """HTML -> danh sách đoạn chữ theo thứ tự hiển thị (bỏ script/style)."""
    html = re.sub(r"<script\b[\s\S]*?</script>", " ", html, flags=re.I)
    html = re.sub(r"<style\b[\s\S]*?</style>", " ", html, flags=re.I)
    html = re.sub(r"<!--[\s\S]*?-->", " ", html)
    out = []
    for t in re.split(r"<[^>]+>", html):
        t = re.sub(r"\s+", " ", _html.unescape(t)).strip()
        if t:
            out.append(t)
    return out


def money(s: str) -> int:
    return int(re.sub(r"[^\d]", "", s) or 0)


def split_cap(title: str):
    m = CAP_RE.search(title)
    if not m:
        return title.strip(), ""
    cap = (m.group(1) + m.group(2)).upper()
    model = (title[:m.start()] + title[m.end():]).strip()
    return re.sub(r"\s+", " ", model), cap


class CellphoneS:
    name = "CellphoneS"
    domain = "cellphones.com.vn"
    base = "https://cellphones.com.vn/"
    SKIP = re.compile(r"(op-lung|cuong-luc|dan-|sac-|cap-|tai-nghe|-cu-|-cu\.html|like-new|cu-dep)")

    def is_category(self, url):
        return "/mobile/" in urlparse(url).path

    def norm(self, u):
        u = u.strip().replace("ttps://", "https://").replace("hhttps://", "https://")
        u = urljoin(self.base, u)
        return u.split("?")[0].split("#")[0]

    def product_links(self, html):
        out = []
        for m in re.finditer(r'href="((?:https://cellphones\.com\.vn)?/?iphone-[a-z0-9-]+\.html)"', html, re.I):
            u = self.norm(m.group(1))
            if not self.SKIP.search(u) and u not in out:
                out.append(u)
        return out

    def parse_product(self, html):
        res = {"model": "", "dung_luong": "", "mau": [], "link_dung_luong": []}
        h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        title = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", h1.group(1)))).strip() if h1 else ""
        res["model"], res["dung_luong"] = split_cap(title)

        # Link các dung lượng: đoạn HTML giữa "Phiên bản" và "Màu sắc"
        i_pb = html.find("Phiên bản")
        i_ms = html.find("Màu sắc", i_pb if i_pb >= 0 else 0)
        if 0 <= i_pb < i_ms:
            for m in re.finditer(r'href="([^"]+\.html)"', html[i_pb:i_ms], re.I):
                u = self.norm(m.group(1))
                if u not in res["link_dung_luong"]:
                    res["link_dung_luong"].append(u)

        # Giá từng màu: các cặp (tên màu, giá) ngay sau chữ "Màu sắc"
        t = text_tokens(html)
        try:
            start = t.index("Màu sắc")
        except ValueError:
            return res
        cur = None
        colors = []
        for s in t[start + 1:start + 100]:
            if re.search(r"khuyến mãi|ưu đãi|thông tin vận chuyển|mua ngay|thông số", s, re.I):
                break
            if PRICE_RE.match(s):
                if cur is not None and cur["gia"] is None:
                    cur["gia"] = money(s)
                continue
            if OUT_RE.search(s) and len(s) < 30:
                if cur is not None:
                    cur["trang_thai"] = s
                continue
            if len(s) <= 30 and not s[0].isdigit():
                cur = {"ten": s, "gia": None, "trang_thai": "Còn hàng"}
                colors.append(cur)
        for c in colors:
            if c["gia"] is None and c["trang_thai"] == "Còn hàng":
                continue  # chữ thừa, không phải màu
            res["mau"].append(c)
        return res


PARSERS = [CellphoneS()]


def parser_for(url: str):
    host = urlparse(url).netloc.lower()
    for p in PARSERS:
        if host.endswith(p.domain):
            return p
    return None


def competitor_name(url: str) -> str:
    p = parser_for(url)
    if p:
        return p.name
    host = urlparse(url).netloc.lower().replace("www.", "")
    return host
