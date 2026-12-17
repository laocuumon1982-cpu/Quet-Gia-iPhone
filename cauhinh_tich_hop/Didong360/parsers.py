"""Bộ đọc giá cho từng web đối thủ.

Mỗi bộ đọc có:
  - is_category(url): link là trang danh mục hay trang sản phẩm
  - product_links(html): (trang danh mục) các link sản phẩm
  - parse_product(html): {model, dung_luong, mau:[{ten,gia,trang_thai}], link_dung_luong:[...]}
"""
import html as _html
import re
from urllib.parse import urljoin, urlparse

PRICE_RE = re.compile(r"^\d{1,3}(?:[.,]\d{3}){2,}\s*[đ₫]$")
NOT_COLOR = re.compile(r"flash|sale|giá sốc|online|độc quyền|trả góp|giảm|ưu đãi|%|hot|mới về|chính hãng|bảo hành", re.I)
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
    """'Điện thoại iPhone 17 Pro Max 256GB | Chính hãng VN/A' -> ('iPhone 17 Pro Max', '256GB')
    Chuẩn hoá tên để các shop khác nhau ra cùng 1 model (so sánh được)."""
    t = re.sub(r"\s+", " ", title).strip()
    i = t.lower().find("iphone")
    if i > 0:
        t = t[i:]
    m = CAP_RE.search(t)
    cap = (m.group(1) + m.group(2)).upper() if m else ""
    model = t[:m.start()] if m else t
    model = re.split(r"[|(\[–]| - |chính hãng|vn/a|cũ|like new", model, flags=re.I)[0]
    model = re.sub(r"\s+", " ", model).strip(" -")
    if model.lower().startswith("iphone"):
        words = model[6:].split()
        model = " ".join(["iPhone"] + [w.capitalize() if w.isalpha() and (w.isupper() or w.islower()) else w
                                       for w in words])
    return model, cap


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
        # alt ảnh màu có lúc kèm dung lượng ("iPhone 18 Pro 512GB-Đen"), có lúc không ("iPhone 18 Pro-Đen")
        bases = {base, title.lower(), re.sub(r"\s+", " ", res["model"]).strip().lower()}
        anchors = []                                  # (vị trí kết thúc thẻ img, màu)
        seen_c = set()
        for m in re.finditer(r'<img\b[^>]*?\balt="([^"]*)"[^>]*>', html, re.I):
            a = re.sub(r"\s+", " ", _html.unescape(m.group(1))).strip()
            if "-" not in a:
                continue
            pre, col = a.rsplit("-", 1)
            col = col.strip()
            if pre.endswith(" ") or re.sub(r"\s+", " ", pre).strip().lower() not in bases or not col or len(col) > 30 or col.isdigit() \
                    or NOT_COLOR.search(col):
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
                if NOT_COLOR.search(s2):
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


class DiDongViet:
    """didongviet.vn: khối "Phiên bản" (link dung lượng) rồi "Màu sắc sản phẩm" gồm các nút <tên màu, giá>."""
    name = "Di Động Việt"
    domain = "didongviet.vn"
    base = "https://didongviet.vn/"
    STOP = re.compile(r"khuyến mãi|trả góp|ưu đãi|mua ngay|giỏ hàng|^hoặc$|thông số", re.I)

    def is_category(self, url):
        return "/dien-thoai/" not in urlparse(url).path

    def norm(self, u):
        return urljoin(self.base, u.strip()).split("?")[0].split("#")[0]

    def product_links(self, html):
        out = []
        for m in re.finditer(r'href="((?:https://didongviet\.vn)?/dien-thoai/iphone-[a-z0-9-]+\.html)"', html, re.I):
            u = self.norm(m.group(1))
            if u not in out:
                out.append(u)
        return out

    def parse_product(self, html):
        res = {"model": "", "dung_luong": "", "mau": [], "link_dung_luong": []}
        if not html:
            return res
        h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        title = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", h1.group(1)))).strip() if h1 else ""
        res["model"], res["dung_luong"] = split_cap(title)

        i_ms = html.find("Màu sắc sản phẩm")
        i_pb = html.rfind("Phiên bản", 0, i_ms) if i_ms > 0 else html.find("Phiên bản")
        if 0 <= i_pb < (i_ms if i_ms > 0 else len(html)):
            for m in re.finditer(r'href="([^"]+\.html)"', html[i_pb:i_ms if i_ms > 0 else i_pb + 4000], re.I):
                u = self.norm(m.group(1))
                if "/dien-thoai/iphone-" in u and u not in res["link_dung_luong"] and len(res["link_dung_luong"]) < 8:
                    res["link_dung_luong"].append(u)

        # ---- Cách 1: đọc từng NÚT màu trong khối "Màu sắc sản phẩm": tên màu + giá ghi trong chính nút đó
        btn = self._color_buttons(html)
        if btn:
            res["mau"] = btn
            return res

        # ---- Cách 2 (dự phòng): chuỗi chữ sau "Màu sắc"
        t = text_tokens(html)
        starts = [i for i, x in enumerate(t) if x.lower().startswith("màu sắc")]
        best = []
        for st in starts:
            cur, colors = None, []
            for x in t[st + 1:st + 50]:
                if self.STOP.search(x):
                    break
                if PRICE_RE.match(x):
                    if cur is not None and cur["gia"] is None and cur["trang_thai"] == "Còn hàng":
                        cur["gia"] = money(x)
                    continue
                if OUT_RE.search(x) and len(x) < 30:
                    if cur is not None:
                        cur["trang_thai"] = x[0].upper() + x[1:]
                    continue
                if NOT_COLOR.search(x):
                    continue                    # nhãn "Flash Sale", "Giảm…" – không phải màu
                if len(x) <= 30 and not re.match(r"[\d\-+%]", x):
                    cur = {"ten": x, "gia": None, "trang_thai": "Còn hàng"}
                    colors.append(cur)
            colors = [c for c in colors if (c["gia"] is not None or c["trang_thai"] != "Còn hàng")
                      and not re.match(r"(?i)iphone", c["ten"]) and not CAP_RE.search(c["ten"])
                      and not NOT_COLOR.search(c["ten"])]
            if len(colors) > len(best):
                best = colors
        res["mau"] = best
        return res

    JUNK = re.compile(r"xem|chi tiết|đăng ký|đăng nhập|kiểm tra|làm mới|\bmã\b|gửi|đóng|so sánh|chia sẻ|mua|giỏ|"
                      r"trả góp|thông số|bảo hành|tư vấn|gọi|nhận tin|thông báo|xác nhận|hủy|huỷ|tiếp|quay lại", re.I)
    COLOR_WORD = re.compile(r"đỏ|xanh|bạc|đen|trắng|tím|cam|vàng|hồng|xám|titan|trời đêm|ánh sao|băng thanh|burgundy|"
                            r"glacier|oải hương|xô thơm|lavender|sage|night|star|silver|black|white|blue|orange|gold|"
                            r"natural|desert|green|pink|purple|gr[ae]y|teal|ultramarine", re.I)

    @staticmethod
    def _attr(tag_html, name):
        m = re.search(r'\b' + name + r'="([^"]*)"', tag_html, re.I)
        return re.sub(r"\s+", " ", _html.unescape(m.group(1))).strip() if m else ""

    def _color_buttons(self, html):
        """Các nút <button> trong khối "Màu sắc sản phẩm". Tên màu: chữ trong nút, hoặc thuộc tính title/aria-label
        (web hay rút gọn tên dài: "Trắng Ánh ..."). Giá: số tiền ghi trong chính nút đó."""
        i = html.find("Màu sắc sản phẩm")
        if i < 0:
            return []
        seg = html[i:i + 30000]
        stop = re.search(r"Flash sale|Khuyến mãi|Trả góp 0%|MUA NGAY|Thông số kỹ thuật", seg[20:], re.I)
        if stop:
            seg = seg[:stop.start() + 20]
        out, seen = [], set()
        for m in re.finditer(r"<button\b([^>]*)>([\s\S]*?)</button>", seg, re.I):
            attrs, inner = m.group(1), m.group(2)
            toks = text_tokens(inner)
            price = next((money(x) for x in toks if PRICE_RE.match(x)), None)
            names = [x for x in toks if not PRICE_RE.match(x) and not OUT_RE.search(x) and not NOT_COLOR.search(x)
                     and not re.match(r"[\d\-+%]", x) and len(x) <= 30]
            name = ""
            for tm in re.finditer(r'\b(?:title|aria-label|data-title|data-name|alt)="([^"]*)"', inner, re.I):
                v = re.sub(r"\s+", " ", _html.unescape(tm.group(1))).strip()
                if v and not re.search(r"\d{1,3}[.,]\d{3}", v) and len(v) <= 30 and not re.match(r"(?i)iphone", v):
                    name = v
                    break
            if not name and names:
                name = names[0]
            if name.endswith("...") or name.endswith("…"):
                name = ""
            if not name:
                al = self._attr(attrs, "aria-label") or self._attr(attrs, "title")
                name = re.sub(r"\d{1,3}(?:[.,]\d{3}){2,}\s*[đ₫]?", "", al).strip()
            if not name or name in seen or re.match(r"(?i)iphone", name) or CAP_RE.search(name):
                continue
            if self.JUNK.search(name):          # nút khác trong khung: "Xem chi tiết", "Làm mới mã kiểm tra", "Đăng ký"…
                continue
            if price is None and not self.COLOR_WORD.search(name):
                continue                         # nút không giá thì phải đúng là tên màu mới ghi "Liên hệ"
            seen.add(name)
            st = next((x for x in toks if OUT_RE.search(x) and len(x) < 30), None)
            c = {"ten": name, "gia": price, "trang_thai": "Còn hàng"}
            if st:
                c["trang_thai"] = st[0].upper() + st[1:]
            elif price is None:
                c["trang_thai"] = "Liên hệ"
            out.append(c)
        return out


class MinhTuan:
    """minhtuanmobile.com: nút dung lượng (kèm giá) rồi "Màu sắc" gồm các ô <tên màu, giá> (giá dạng 31,490,000đ)."""
    name = "Minh Tuấn Mobile"
    domain = "minhtuanmobile.com"
    base = "https://minhtuanmobile.com/"
    STOP = re.compile(r"khuyến mãi|ưu đãi|mua ngay|đặt hàng|đăng ký|thêm giỏ|trả góp|thông số|học sinh", re.I)

    def is_category(self, url):
        return urlparse(url).path.startswith("/dien-thoai/")

    def norm(self, u):
        u = urljoin(self.base, u.strip()).split("?")[0].split("#")[0]
        return u if u.endswith("/") or u.endswith(".html") else u + "/"

    def product_links(self, html):
        out = []
        for m in re.finditer(r'href="(https://minhtuanmobile\.com/iphone-[a-z0-9-]+/)"', html, re.I):
            u = self.norm(m.group(1))
            if u not in out:
                out.append(u)
        return out

    def parse_product(self, html):
        res = {"model": "", "dung_luong": "", "mau": [], "link_dung_luong": []}
        if not html:
            return res
        h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        title = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", h1.group(1)))).strip() if h1 else ""
        res["model"], res["dung_luong"] = split_cap(title)

        # link các dung lượng: các nút ngay trước chữ "Màu sắc" (sau "Giá bán")
        i_gb = html.find("Giá bán")
        i_ms = html.find("Màu sắc", i_gb) if i_gb >= 0 else -1
        if 0 <= i_gb < i_ms:
            for m in re.finditer(r'href="([^"]+)"', html[i_gb:i_ms], re.I):
                u = self.norm(m.group(1))
                if re.match(r"https://minhtuanmobile\.com/iphone-[a-z0-9-]+/$", u) and u not in res["link_dung_luong"]:
                    res["link_dung_luong"].append(u)

        # ---- Cách 1: từng ô màu (label/radio) trong khối "Màu sắc" ngay sau "Giá bán": tên + giá ghi trong chính ô đó
        boxes = self._color_boxes(html, i_ms)
        if boxes:
            res["mau"] = boxes
            return res

        # ---- Cách 2 (dự phòng): chuỗi chữ sau "Màu sắc"
        t = text_tokens(html)
        best = []
        for st in [i for i, x in enumerate(t) if x == "Màu sắc"]:
            cur, colors, tick = None, [], False
            for x in t[st + 1:st + 40]:
                if self.STOP.search(x) or x in ("Màu sắc", "Giá bán"):
                    break
                if x in ("✓", "✔"):
                    tick = True
                    continue
                if PRICE_RE.match(x):
                    if cur is not None and cur["gia"] is None:
                        cur["gia"] = money(x)
                    continue
                if OUT_RE.search(x) and len(x) < 30:
                    if cur is not None:
                        cur["trang_thai"] = x[0].upper() + x[1:]
                    continue
                if NOT_COLOR.search(x):
                    continue
                if len(x) <= 30 and not re.match(r"[\d\-+%]", x):
                    cur = {"ten": x, "gia": None, "trang_thai": "Còn hàng", "_chon": tick}
                    tick = False
                    colors.append(cur)
            colors = [c for c in colors if c["gia"] is not None and not CAP_RE.search(c["ten"])
                      and not re.match(r"(?i)iphone", c["ten"])]
            if len(colors) > len(best):
                best = colors
        # Không tự đoán hết hàng: nút "Đăng ký nhận thông tin khi có hàng" có sẵn (ẩn) trong mọi trang.
        # Chỉ ghi hết hàng / liên hệ khi chính ô màu ghi chữ đó.
        for c in best:
            c.pop("_chon", None)
        res["mau"] = best
        return res

    def _color_boxes(self, html, i_ms):
        if i_ms is None or i_ms < 0:
            i_ms = html.find("Màu sắc")
        if i_ms < 0:
            return []
        seg = html[i_ms:i_ms + 20000]
        stop = re.search(r"Khuyến mãi|Ưu đãi thanh toán|Mua ngay|Thêm giỏ", seg, re.I)
        if stop:
            seg = seg[:stop.start()]
        parts = re.split(r"(?=<label\b)", seg, flags=re.I)
        if len(parts) < 2:
            parts = re.split(r"(?=<input\b[^>]*type=[\"']?radio)", seg, flags=re.I)
        out, seen = [], set()
        for ch in parts[1:]:
            toks = [x for x in text_tokens(ch) if x not in ("✓", "✔")]
            price = next((money(x) for x in toks if PRICE_RE.match(x)), None)
            name = ""
            for am in re.finditer(r'\b(?:title|alt|data-name|data-title)="([^"]*)"', ch, re.I):
                v = re.sub(r"\s+", " ", _html.unescape(am.group(1))).strip()
                if v and len(v) <= 30 and not re.search(r"\d{1,3}[.,]\d{3}", v) and not re.match(r"(?i)iphone", v):
                    name = v
                    break
            if not name:
                name = next((x for x in toks if not PRICE_RE.match(x) and not OUT_RE.search(x)
                             and not NOT_COLOR.search(x) and len(x) <= 30 and not re.match(r"[\d\-+%]", x)), "")
            if not name or name in seen or CAP_RE.search(name) or re.match(r"(?i)iphone", name):
                continue
            st = next((x for x in toks if OUT_RE.search(x) and len(x) < 30), None)
            if price is None and not st:
                continue                 # ô không giá, không ghi hết hàng -> không phải ô màu
            seen.add(name)
            out.append({"ten": name, "gia": price,
                        "trang_thai": (st[0].upper() + st[1:]) if st else "Còn hàng"})
        return out


class PagePrice:
    """Shop chỉ ghi 1 giá cho mỗi trang (mỗi dung lượng), các màu cùng giá: 24hStore, FPT Shop, Hoàng Hà Mobile.
    Ghi 1 dòng màu "Giá chung". Không thấy giá -> "Liên hệ"."""
    COLOR = "Giá chung"

    browser_colors = True        # giá đổi theo màu bằng JavaScript -> bấm từng màu bằng Edge ẩn
    GENERIC_COLORS = ["trắng", "đen", "bạc", "xanh", "đỏ", "cam", "tím", "vàng", "hồng", "trời đêm", "băng thanh",
                      "titan", "star white", "night sky", "silver", "black", "white", "blue", "orange", "gold"]

    def __init__(self, name, domain, prefer=(), keep_query=False, only_prefer=False, browser_label=None,
                 min_delay=0, max_workers=None):
        self.name, self.domain, self.prefer, self.keep_query = name, domain, prefer, keep_query
        self.browser_label = browser_label      # nhãn dùng khi bấm màu bằng Edge (vd FPT: khung có chữ "Hoặc")
        self.min_delay = min_delay              # nghỉ tối thiểu giữa 2 trang (giây) – web hay chặn khi vào nhanh
        self.max_workers = max_workers          # số Edge ẩn tối đa cho shop này
        self.only_prefer = only_prefer          # True: chỉ lấy giá có nhãn, không lấy giá khác

    def is_category(self, url):
        return False

    def norm(self, u):
        u = u.strip().split("#")[0]
        return u if self.keep_query else u.split("?")[0]

    def product_links(self, html):
        return []

    def parse_product(self, html):
        res = {"model": "", "dung_luong": "", "mau": [], "link_dung_luong": []}
        if not html:
            return res
        h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        title = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", h1.group(1)))).strip() if h1 else ""
        res["model"], res["dung_luong"] = split_cap(title)
        t = text_tokens(html)
        start = next((i for i, x in enumerate(t) if title and x == title), 0)
        price = None
        # 1) giá có nhãn riêng của shop (vd 24hStore: "Giá DEAL Sốc")
        norm = lambda x: " ".join(x.replace("\xa0", " ").split()).lower()
        for lab in self.prefer:
            for i in range(0, len(t)):
                if norm(t[i]) == norm(lab) or (len(t[i]) < 30 and norm(lab) in norm(t[i])):
                    price = next((money(x) for x in t[i + 1:i + 4] if PRICE_RE.match(x)), None)
                    if price:
                        break
            if price:
                break
        # 2) nút dung lượng đang xem kèm giá (vd Hoàng Hà: "1TB  58.490.000đ")
        cap = res["dung_luong"].replace(" ", "").upper()
        if self.only_prefer:
            res["mau"].append({"ten": self.COLOR, "gia": price, "trang_thai": "Còn hàng" if price else "Liên hệ"})
            return res
        if not price and cap:
            for i in range(start, min(len(t), start + 400)):
                if t[i].replace(" ", "").upper() == cap:
                    price = next((money(x) for x in t[i + 1:i + 4] if PRICE_RE.match(x)), None)
                    if price:
                        break
        # 3) giá đầu tiên sau tên máy
        if not price:
            price = next((money(x) for x in t[start:start + 200] if PRICE_RE.match(x)), None)
        res["mau"].append({"ten": self.COLOR, "gia": price, "trang_thai": "Còn hàng" if price else "Liên hệ"})
        return res


class Haravan:
    """Web bán hàng Haravan (Hoàng Phát 360): đọc file /products/<handle>.js – có đủ giá + còn hàng của từng biến thể.
    Mỗi sản phẩm (mỗi dung lượng) lấy đủ tất cả màu, dù chỉ dán 1 link."""
    json_variants = True

    def __init__(self, name, domain):
        self.name, self.domain = name, domain

    def is_category(self, url):
        return False

    def norm(self, u):
        return u.strip().split("#")[0]

    def product_links(self, html):
        return []

    @staticmethod
    def json_url(url):
        pu = urlparse(url)
        path = pu.path.rstrip("/")
        if path.endswith(".js"):
            path = path[:-3]
        return f"{pu.scheme}://{pu.netloc}{path}.js"

    @staticmethod
    def variant_id(url):
        m = re.search(r"[?&]variant=(\d+)", url)
        return int(m.group(1)) if m else None

    NEW_WORDS = ("new", "mới", "chưa active", "chua active", "nguyên seal", "fullbox")

    def parse_json(self, data, url, linked_ids=None):
        """Lấy ĐỦ các màu của sản phẩm. Sản phẩm có bản "New" (Duo, 18 series) thì CHỈ lấy bản New.
        Mỗi màu chọn 1 biến thể: biến thể có trong link bạn dán > bản New / Chưa active > bản đầu tiên. (Màu là option có giá trị khác nhau giữa các biến thể, thường là option1 'Màu sắc'.)"""
        import json
        if isinstance(data, str):
            data = json.loads(data)
        res = {"model": "", "dung_luong": "", "mau": [], "link_dung_luong": []}
        res["model"], res["dung_luong"] = split_cap(str(data.get("title", "")))
        linked = set(linked_ids or [])
        vid = self.variant_id(url)
        if vid is not None:
            linked.add(vid)
        vs = data.get("variants") or []
        # option nào là màu: tên option chứa "màu"/"color", không thì option1
        names = [str(o.get("name", o) if isinstance(o, dict) else o).lower() for o in (data.get("options") or [])]
        ci = next((i for i, n in enumerate(names) if "màu" in n or "color" in n or "colour" in n), 0)
        key = f"option{ci + 1}"
        by_color = {}
        for v in vs:
            color = str(v.get(key) or v.get("option1") or v.get("title") or "").split("/")[0].strip()
            if color:
                by_color.setdefault(color, []).append(v)

        def opts(v):
            return " ".join(str(v.get(f"option{k}") or "") for k in (1, 2, 3)).lower()

        def is_new(v):                     # bản New (Duo, 18 series) – không lấy "Active Online"
            return re.search(r"\bnew\b", opts(v)) is not None

        def is_unactive(v):                # bản Chưa active (17 series)
            return re.search(r"chưa\s*active|chua\s*active|nguyên seal", opts(v)) is not None

        def score(v):
            return (int(v.get("id", 0)) in linked, bool(v.get("available")))

        # Bản cần lấy: có New thì chỉ New; không có New mà có Chưa active thì chỉ Chưa active
        if any(is_new(v) for v in vs):
            want = is_new
        elif any(is_unactive(v) for v in vs):
            want = is_unactive
        else:
            want = None
        for color, lst in by_color.items():
            if want:
                lst = [v for v in lst if want(v)]
            # màu không có bản cần lấy, hoặc đang hết (trên web: nút màu mờ, gạch ngang) -> Liên hệ
            if not lst or not any(v.get("available", True) for v in lst):
                res["mau"].append({"ten": color, "gia": None, "trang_thai": "Liên hệ"})
                continue
            v = max(lst, key=score)
            try:
                price = int(round(float(v.get("price") or 0) / 100)) or None
            except (TypeError, ValueError):
                price = None
            if not v.get("available", True):
                v = next(x for x in lst if x.get("available", True))
                price = int(round(float(v.get("price") or 0) / 100)) or None
            res["mau"].append({"ten": color, "gia": price, "trang_thai": "Còn hàng" if price else "Liên hệ"})
        return res

    def parse_product(self, html):
        return {"model": "", "dung_luong": "", "mau": [], "link_dung_luong": []}


class BachLong:
    """Bạch Long Store: giá từng màu trong khối "Chọn màu để xem giá…"; trang không có khối màu
    (vd 17 Pro Max Công Ty) thì lấy giá trong nút dung lượng đang chọn (nút có dấu tích = link của chính trang)."""
    name = "Bạch Long"
    domain = "bachlongstore.vn"
    wants_url = True
    browser_colors = False

    def is_category(self, url):
        return False

    def norm(self, u):
        return u.strip().split("#")[0].split("?")[0]

    def product_links(self, html):
        return []

    def parse_product(self, html, url=""):
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)
        title = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", h1.group(1)))).strip() if h1 else ""
        model, cap = split_cap(title)
        res = {"model": model, "dung_luong": cap, "mau": [], "link_dung_luong": []}   # không đi theo link khác
        i = html.find("Chọn màu để xem giá")
        if i >= 0:
            seg = html[i:i + 20000]
            st = re.search(r"Gói bảo hành|QUÀ TẶNG|Quà tặng|Mua ngay", seg)
            if st:
                seg = seg[:st.start()]
            seen = set()
            for ch in re.split(r"(?=<li\b)", seg, flags=re.I)[1:]:
                toks = text_tokens(ch)
                price = next((money(x) for x in toks if PRICE_RE.match(x)), None)
                m = re.search(r'<img\b[^>]*\balt="([^"]*)"', ch, re.I)
                name = re.sub(r"\s+", " ", _html.unescape(m.group(1))).strip() if m else ""
                if not name or len(name) > 30:
                    name = next((x for x in toks if not PRICE_RE.match(x) and not OUT_RE.search(x)
                                 and len(x) <= 30 and not re.match(r"[\d\-+%]", x)), "")
                if not name or name in seen or CAP_RE.search(name) or re.match(r"(?i)iphone", name):
                    continue
                stt = next((x for x in toks if OUT_RE.search(x) and len(x) < 30), None)
                seen.add(name)
                res["mau"].append({"ten": name, "gia": price,
                                   "trang_thai": (stt[0].upper() + stt[1:]) if stt else ("Còn hàng" if price else "Liên hệ")})
            if res["mau"]:
                return res
        # không có khối màu -> nút dung lượng của chính trang này
        path = re.sub(r"^https?://[^/]+", "", url or "").split("?")[0].split("#")[0]
        price = None
        if path:
            for m in re.finditer(r'<a\b[^>]*href="([^"]+)"[^>]*>([\s\S]*?)</a>', html, re.I):
                href = re.sub(r"^https?://[^/]+", "", m.group(1)).split("?")[0]
                if href != path:
                    continue
                toks = text_tokens(m.group(2))
                if any(CAP_RE.search(x) for x in toks):
                    price = next((money(x) for x in toks if PRICE_RE.match(x)), None)
                    if price:
                        break
        if price is None and h1:                       # dự phòng: giá to đầu tiên sau tên máy
            toks = text_tokens(html[h1.end():h1.end() + 20000])
            price = next((money(x) for x in toks if PRICE_RE.match(x)), None)
        # ghi giá chung vào TỪNG màu của dòng máy (theo thứ tự màu trong Cài đặt) – không tạo cột "Giá chung"
        colors = []
        try:
            from core import groups as _g
            colors = list(_g.MODEL_DISPLAY.get(_g._model_key(model), []))
        except Exception:                   # noqa: BLE001
            colors = []
        tt = "Còn hàng" if price else "Liên hệ"
        for c in colors or ["Giá chung"]:
            res["mau"].append({"ten": c, "gia": price, "trang_thai": tt})
        return res


class DiDong360:
    """Di Động 360: giá từng màu trong khối "Lựa chọn màu" (mỗi ô: ảnh alt=tên màu, tên, giá).
    Trang không có khối màu: lấy giá đầu tiên sau tên máy, ghi vào từng màu của dòng máy."""
    name = "Didong360"
    domain = "didong360.vn"
    wants_url = True
    browser_colors = False

    def is_category(self, url):
        return False

    def norm(self, u):
        return u.strip().split("#")[0].split("?")[0]

    def product_links(self, html):
        return []

    def parse_product(self, html, url=""):
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)
        title = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", h1.group(1)))).strip() if h1 else ""
        model, cap = split_cap(title)
        res = {"model": model, "dung_luong": cap, "mau": [], "link_dung_luong": []}
        i = html.find("Lựa chọn màu")
        if i >= 0:
            seg = html[i:i + 20000]
            st = re.search(r"Số lượng|MUA NGAY|Thêm giỏ hàng|THÔNG TIN VỀ SẢN PHẨM", seg)
            if st:
                seg = seg[:st.start()]
            imgs = list(re.finditer(r'<img\b[^>]*\balt="([^"]*)"[^>]*>', seg, re.I))
            seen = set()
            for k, m in enumerate(imgs):
                name = re.sub(r"\s+", " ", _html.unescape(m.group(1))).strip()
                if not name or len(name) > 30 or name in seen or re.match(r"(?i)iphone", name) or CAP_RE.search(name):
                    continue
                stop = imgs[k + 1].start() if k + 1 < len(imgs) else len(seg)
                toks = text_tokens(seg[m.end():stop])
                price = next((money(x) for x in toks if PRICE_RE.match(x)), None)
                stt = next((x for x in toks if OUT_RE.search(x) and len(x) < 30), None)
                seen.add(name)
                res["mau"].append({"ten": name, "gia": price,
                                   "trang_thai": (stt[0].upper() + stt[1:]) if stt else ("Còn hàng" if price else "Liên hệ")})
            if res["mau"]:
                return res
        price = None
        if h1:
            toks = text_tokens(html[h1.end():h1.end() + 20000])
            price = next((money(x) for x in toks if PRICE_RE.match(x)), None)
        try:
            from core import groups as _g
            colors = list(_g.MODEL_DISPLAY.get(_g._model_key(model), []))
        except Exception:                   # noqa: BLE001
            colors = []
        tt = "Còn hàng" if price else "Liên hệ"
        for c in colors or ["Giá chung"]:
            res["mau"].append({"ten": c, "gia": price, "trang_thai": tt})
        return res


class Generic:
    """Đọc chung cho shop chưa có bộ đọc riêng: lấy giá từ dữ liệu sản phẩm chuẩn (JSON-LD / thẻ meta)
    mà hầu hết web bán hàng đều có. Thường chỉ ra 1 giá/trang (màu "Chung") nếu web không ghi giá từng màu."""
    name = "Đọc chung"
    domain = ""

    def is_category(self, url):
        return False

    def norm(self, u):
        return u.strip().split("#")[0]

    def product_links(self, html):
        return []

    @staticmethod
    def _ld_products(html):
        import json
        out = []
        for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>([\s\S]*?)</script>', html, re.I):
            try:
                data = json.loads(m.group(1).strip())
            except Exception:
                continue
            stack = [data]
            while stack:
                d = stack.pop()
                if isinstance(d, list):
                    stack.extend(d)
                elif isinstance(d, dict):
                    tp = d.get("@type")
                    tps = tp if isinstance(tp, list) else [tp]
                    if "Product" in tps or "ProductGroup" in tps:
                        out.append(d)
                    for k in ("@graph", "hasVariant", "itemListElement"):
                        if k in d:
                            stack.append(d[k])
        return out

    @staticmethod
    def _status(av):
        av = str(av or "").lower()
        if "outofstock" in av or "soldout" in av or "discontinued" in av:
            return "Hết hàng"
        if "preorder" in av or "presale" in av:
            return "Đặt trước"
        return "Còn hàng"

    def parse_product(self, html):
        res = {"model": "", "dung_luong": "", "mau": [], "link_dung_luong": []}
        if not html:
            return res
        h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        title = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", h1.group(1)))).strip() if h1 else ""
        prods = self._ld_products(html)
        if not title and prods:
            title = str(prods[0].get("name", ""))
        res["model"], res["dung_luong"] = split_cap(title)
        seen = set()
        for p in prods:
            offers = p.get("offers") or []
            offers = offers if isinstance(offers, list) else [offers]
            for o in offers:
                if not isinstance(o, dict):
                    continue
                price = o.get("price") or o.get("lowPrice")
                try:
                    price = int(float(str(price).replace(",", ""))) if price not in (None, "") else None
                except ValueError:
                    price = None
                if price and price < 100000:          # giá ghi theo nghìn/triệu -> bỏ
                    price = None
                color = str(p.get("color") or o.get("color") or "").strip()
                if not color and len(prods) + len(offers) > 2:
                    nm = str(o.get("name") or p.get("name") or "")
                    color = nm.replace(title, "").strip(" -|") if title and title in nm else ""
                color = color or "Chung"
                if color in seen:
                    continue
                seen.add(color)
                res["mau"].append({"ten": color, "gia": price,
                                   "trang_thai": self._status(o.get("availability")) if price else "Không hiện giá"})
        if not res["mau"]:
            m = re.search(r'(?:itemprop="price"|property="(?:product:price:amount|og:price:amount)")[^>]*content="([\d.,]+)"', html, re.I) \
                or re.search(r'content="([\d.,]+)"[^>]*(?:itemprop="price"|property="(?:product:price:amount|og:price:amount)")', html, re.I)
            if m:
                v = int(float(m.group(1).replace(",", ""))) if m.group(1).count(".") <= 1 else money(m.group(1))
                if v >= 100000:
                    res["mau"].append({"ten": "Chung", "gia": v, "trang_thai": "Còn hàng"})
        return res


PARSERS = [Haravan("Hoàng Phát 360", "hoangphat360.vn"), CellphoneS(), DiDongViet(), MinhTuan(),
           PagePrice("24hStore", "24hstore.vn", prefer=("Giá Mua Ngay",), only_prefer=True),
           PagePrice("FPT Shop", "fptshop.com.vn", keep_query=True, browser_label="~Hoặc"),
           PagePrice("Hoàng Hà Mobile", "hoanghamobile.com", browser_label="~Giá bán", min_delay=2.5, max_workers=1),
           BachLong(), DiDong360()]
GENERIC = Generic()


def parser_for(url: str, allow_generic=True):
    host = urlparse(url).netloc.lower()
    for p in PARSERS:
        if host.endswith(p.domain):
            return p
    return GENERIC if (allow_generic and host) else None


def competitor_name(url: str) -> str:
    p = parser_for(url, allow_generic=False)
    if p:
        return p.name
    host = urlparse(url).netloc.lower().replace("www.", "")
    return host
