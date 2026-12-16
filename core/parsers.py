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
OUT_RE = re.compile(r"(giá liên hệ|liên hệ|hết hàng|tạm hết|ngừng kinh doanh|đặt trước|sắp về|sắp có hàng|ngừng bán)", re.I)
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
        if not html:
            return res
        h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        title = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", h1.group(1)))).strip() if h1 else ""
        title_full = title                              # ảnh màu dùng tên đầy đủ: "<H1>-<Màu>"
        title = title.split("|")[0].strip()          # "iPhone 17 Pro 256GB | Chính hãng"
        res["model"], res["dung_luong"] = split_cap(title)

        # ---- Cách 1 (chắc nhất): neo theo ảnh màu trong khối chọn màu: alt="<H1>-<Màu>"
        #      (ảnh thư viện có dạng "<H1> - 1" nên không bị lẫn; bảng mô tả không có ảnh này)
        base = re.sub(r"\s+", " ", title_full).strip().lower()
        anchors = []                                  # (vị trí kết thúc thẻ img, màu)
        seen_c = set()
        for m in re.finditer(r'<img\b[^>]*?\balt="([^"]*)"[^>]*>', html, re.I):
            a = re.sub(r"\s+", " ", _html.unescape(m.group(1))).strip()
            if "-" not in a:
                continue
            pre, col = a.rsplit("-", 1)
            col = col.strip()
            if pre.endswith(" ") or pre.strip().lower() != base or not col or len(col) > 30 or col.isdigit():
                continue
            if col in seen_c:
                continue
            seen_c.add(col)
            anchors.append((m.start(), m.end(), col))

        first_pos = anchors[0][0] if anchors else -1
        # Link các dung lượng: khối "Phiên bản" ngay trước khối màu
        if first_pos > 0:
            i_pb = html.rfind("Phiên bản", 0, first_pos)
            seg_pb = html[i_pb:first_pos] if i_pb >= 0 else ""
        else:
            i_pb = html.find("Phiên bản")
            i_ms = html.find("Màu sắc", i_pb if i_pb >= 0 else 0)
            seg_pb = html[i_pb:i_ms] if 0 <= i_pb < i_ms else ""
        for m in re.finditer(r'href="([^"]+\.html)"', seg_pb, re.I):
            u = self.norm(m.group(1))
            if re.search(r"/iphone-[a-z0-9-]+\.html$", u) and not self.SKIP.search(u) \
                    and u not in res["link_dung_luong"] and len(res["link_dung_luong"]) < 8:
                res["link_dung_luong"].append(u)

        if anchors:
            for k, (st, en, col) in enumerate(anchors):
                stop = anchors[k + 1][0] if k + 1 < len(anchors) else en + 3000
                toks = text_tokens(html[en:stop])[:8]
                c = {"ten": col, "gia": None, "trang_thai": "Còn hàng"}
                for tkn in toks:
                    if c["gia"] is None and PRICE_RE.match(tkn):
                        c["gia"] = money(tkn)
                    elif OUT_RE.search(tkn) and len(tkn) < 30:
                        c["trang_thai"] = tkn[0].upper() + tkn[1:]
                        break
                    elif re.search(r"khuyến mãi|ưu đãi", tkn, re.I):
                        break
                if c["gia"] is None and c["trang_thai"] == "Còn hàng":
                    c["trang_thai"] = "Không hiện giá"
                res["mau"].append(c)
            return res

        # ---- Cách 2 (dự phòng): chữ "Màu sắc" ngay sau khối "Phiên bản", cặp (tên màu, giá)
        t = text_tokens(html)
        best = []
        for i, s in enumerate(t):
            if s != "Màu sắc":
                continue
            cur, colors = None, []
            for s2 in t[i + 1:i + 60]:
                if s2 in ("Màu sắc", "Phiên bản"):
                    break
                if re.search(r"khuyến mãi|ưu đãi|thông tin vận chuyển|mua ngay|thông số|trả góp", s2, re.I):
                    break
                if PRICE_RE.match(s2):
                    if cur is not None and cur["gia"] is None:
                        cur["gia"] = money(s2)
                    continue
                if OUT_RE.search(s2) and len(s2) < 30:
                    if cur is not None:
                        cur["trang_thai"] = s2[0].upper() + s2[1:]
                    continue
                if len(s2) <= 30 and not s2[0].isdigit():
                    cur = {"ten": s2, "gia": None, "trang_thai": "Còn hàng"}
                    colors.append(cur)
            # bỏ "màu" thật ra là tên máy/dung lượng (bảng mô tả) và chữ thừa không có giá
            colors = [c for c in colors if not re.match(r"(?i)iphone|\d", c["ten"]) and not CAP_RE.search(c["ten"])
                      and (c["gia"] is not None or c["trang_thai"] != "Còn hàng")]
            if colors and len(colors) >= len(best):     # bằng nhau thì lấy khối sau (khối chọn màu nằm sau mô tả)
                best = colors
        res["mau"] = best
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
