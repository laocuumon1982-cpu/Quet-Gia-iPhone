"""Gom bảng giá thành nhóm theo model (giống bảng SO GIÁ): mỗi nhóm có hàng màu, các hàng dung lượng."""
import html as _h
import unicodedata

from .db import cap_value

# Thứ tự màu dùng chung cho mọi shop (sửa trong Cài đặt -> "Thứ tự màu"). Mỗi màu kèm các tên gọi khác của shop.
COLOR_ORDER = ["Đỏ", "Cam", "Xanh", "Bạc", "Đen"]
ALIASES = {
    "đỏ": ["đỏ", "burgundy", "red"],
    "cam": ["cam", "orange"],
    "xanh": ["xanh", "băng thanh", "blue", "teal"],
    "bạc": ["bạc", "silver"],
    "đen": ["đen", "black"],
    "trắng": ["trắng", "white"],
    "tím": ["tím", "purple", "lavender"],
    "vàng": ["vàng", "gold"],
    "hồng": ["hồng", "pink"],
}


def _low(s):
    return unicodedata.normalize("NFC", str(s)).lower().strip()


# Thứ tự màu riêng từng model: "Màu A|tên khác, Màu B|tên khác" (dấu | = các tên gọi khác nhau giữa shop)
MODEL_COLORS = {}


def _model_key(m):
    return " ".join(_low(m).replace("iphone", "").split())


MODEL_DISPLAY = {}      # model -> [tên hiển thị của từng màu]


def _parse_model_colors(spec):
    out, disp = [], []
    items = spec if isinstance(spec, list) else str(spec).split(",")
    for it in items:
        raw = it if isinstance(it, list) else str(it).split("|")
        raw = [str(x).strip() for x in raw if str(x).strip()]
        if raw:
            out.append([_low(x) for x in raw])
            disp.append(raw[0])
    return out, disp


def set_color_order(order, per_model=None):
    global COLOR_ORDER, MODEL_COLORS
    if isinstance(order, str):
        order = order.split(",")
    order = [o.strip() for o in (order or []) if str(o).strip()]
    if order:
        COLOR_ORDER = order
    if per_model is not None:
        MODEL_COLORS = {}
        MODEL_DISPLAY.clear()
        for k, v in (per_model or {}).items():
            lst, disp = _parse_model_colors(v)
            for key in str(k).split("/"):              # "18 Pro Max / 18 Pro" dùng chung 1 thứ tự
                if key.strip():
                    MODEL_COLORS[_model_key(key)] = lst
                    MODEL_DISPLAY[_model_key(key)] = disp


def canon_color(name, model):
    """Tên màu chuẩn của model (gộp các tên khác nhau giữa shop/trang về 1 cột). Không khớp thì giữ nguyên."""
    lst = MODEL_COLORS.get(_model_key(model)) if model else None
    if lst:
        i = color_rank(name, model)
        if i < len(lst):
            return MODEL_DISPLAY[_model_key(model)][i]
    return " ".join(str(name).split())


def color_rank(name, model=None):
    """Vị trí màu: ưu tiên thứ tự riêng của model, không có thì theo COLOR_ORDER chung."""
    n = _low(name)
    lst = MODEL_COLORS.get(_model_key(model)) if model else None
    if lst:
        for pass_ in (0, 1):                       # lượt 1: tên bắt đầu bằng; lượt 2: có chứa
            for i, names in enumerate(lst):
                for a in names:
                    if (pass_ == 0 and n.startswith(a)) or (pass_ == 1 and a in n):
                        return i
        return len(lst)
    first = n.split()[0] if n.split() else n
    for pass_ in (0, 1):                      # lượt 1: từ đầu tên màu; lượt 2: có chứa
        for i, c in enumerate(COLOR_ORDER):
            for a in ALIASES.get(_low(c), [_low(c)]):
                if (pass_ == 0 and (n.startswith(a) or first == a)) or (pass_ == 1 and a in n):
                    return i
    return len(COLOR_ORDER)


def build_groups(rows, doi_thu=None):
    """rows: kết quả db.latest_table() (đã sắp theo thứ tự model).
    Trả về list nhóm: {doi_thu, model, colors:[...], caps:[{cap, cells:{mau: row}}]}"""
    groups, index = [], {}
    for r in rows:
        if doi_thu and r["doi_thu"] != doi_thu:
            continue
        key = (r["doi_thu"], r["model"])
        g = index.get(key)
        if g is None:
            g = {"doi_thu": r["doi_thu"], "model": r["model"], "colors": [], "_pos": {}, "caps": {}}
            index[key] = g
            groups.append(g)
        mau = canon_color(r["mau"], r["model"])
        if mau not in g["_pos"]:
            g["_pos"][mau] = (r.get("vi_tri") or 0, len(g["_pos"]))
        g["caps"].setdefault(r["dung_luong"], {})[mau] = r
    for g in groups:
        g["colors"] = sorted(g["_pos"], key=lambda c: (color_rank(c, g["model"]), g["_pos"][c]))
        g["caps"] = [{"cap": c, "cells": g["caps"][c]} for c in sorted(g["caps"], key=cap_value)]
        del g["_pos"]
    return groups


def cell_price(r):
    """(giá hiển thị, có hàng?) – hết hàng/liên hệ thì lấy giá gần nhất."""
    if r is None:
        return None, True
    ok = r["trang_thai"] == "Còn hàng"
    return (r["gia"] or r.get("gia_gan_nhat")), ok


def fmt_price(v, unit="nghin"):
    if not v:
        return ""
    if unit == "nghin":
        v = round(v / 1000)
    return f"{v:,}".replace(",", ".")


def group_to_cells(g, unit="nghin", show_doi_thu=True):
    """Một nhóm -> các hàng ô (dùng cho copy HTML/Text)."""
    n = len(g["colors"])
    title = g["model"].upper() + (f" – {g['doi_thu']}" if show_doi_thu else "")
    rows = [
        [{"text": title, "bold": True, "bg": "#595959", "fg": "#ffffff", "span": n + 1}],
        [{"text": "Dung lượng", "bold": True, "bg": "#a6a6a6", "fg": "#ffffff"}] +
        [{"text": c.upper(), "bold": True, "bg": "#a6a6a6", "fg": "#ffffff"} for c in g["colors"]],
    ]
    for cap in g["caps"]:
        row = [{"text": cap["cap"], "bold": False}]
        for c in g["colors"]:
            v, ok = cell_price(cap["cells"].get(c))
            row.append({"text": fmt_price(v, unit), "red": not ok, "bold": True})
        rows.append(row)
    return rows


def build_compare(rows, shop_order=None):
    """So sánh nhiều shop: mỗi model 1 bảng, các shop đặt cạnh nhau (giống bảng SO GIÁ).
    Trả về [{model, shops:[{doi_thu, colors, cells:{cap:{mau: row}}}], caps:[...], best:{cap: (giá, shop)}}]"""
    per_shop = build_groups(rows)
    order = list(shop_order or [])
    models, idx = [], {}
    for g in per_shop:
        m = idx.get(g["model"])
        if m is None:
            m = {"model": g["model"], "shops": [], "_caps": set()}
            idx[g["model"]] = m
            models.append(m)
        m["shops"].append({"doi_thu": g["doi_thu"], "colors": g["colors"],
                           "cells": {c["cap"]: c["cells"] for c in g["caps"]}})
        m["_caps"].update(c["cap"] for c in g["caps"])
    rank = {s: i for i, s in enumerate(order)}
    for m in models:
        m["shops"].sort(key=lambda s: rank.get(s["doi_thu"], len(rank)))
        m["caps"] = sorted(m.pop("_caps"), key=cap_value)
        m["best"] = {}
        for cap in m["caps"]:
            mins = {}                                   # giá thấp nhất (còn hàng) của từng shop
            for s in m["shops"]:
                for r in s["cells"].get(cap, {}).values():
                    if r and r["gia"] and r["trang_thai"] == "Còn hàng":
                        if s["doi_thu"] not in mins or r["gia"] < mins[s["doi_thu"]]:
                            mins[s["doi_thu"]] = r["gia"]
            best = None
            if mins:
                low = min(mins.values())
                who = [sh for sh, v in mins.items() if v == low]
                # các shop đều cùng giá -> không ghi "rẻ nhất"
                if len(mins) > 1 and len(who) < len(mins):
                    best = (low, ", ".join(who))
            m["best"][cap] = best
        # RẺ NHẤT theo từng màu: giá thấp nhất (còn hàng) của mỗi màu giữa các shop
        seen = {}
        for s in m["shops"]:
            for c in s["colors"]:
                seen.setdefault(c, len(seen))
        m["bcolors"] = sorted(seen, key=lambda c: (color_rank(c, m["model"]), seen[c]))
        m["best_c"] = {}
        for cap in m["caps"]:
            row = {}
            for c in m["bcolors"]:
                prices = {}
                for s in m["shops"]:
                    r = s["cells"].get(cap, {}).get(c)
                    if r and r["gia"] and r["trang_thai"] == "Còn hàng":
                        prices[s["doi_thu"]] = r["gia"]
                best = None
                if len(prices) > 1:
                    low = min(prices.values())
                    who = [sh for sh, v in prices.items() if v == low]
                    if len(who) < len(prices):          # các shop cùng giá -> để trống
                        best = (low, ", ".join(who))
                row[c] = best
            m["best_c"][cap] = row
    return models


MY_SHOP = "Hoàng Phát 360"
_esc = _h.escape
_W_CAP, _W_PRICE = 95, 105      # độ rộng cột (px) khi dán sang Excel (cột RẺ NHẤT là cột cuối nên chữ tự tràn sang phải)


def compare_to_cells(m, unit="nghin", alt=True):
    """Bảng so sánh 1 model -> hàng ô cho copy, tô màu giống bảng trong tool
    (cột Hoàng Phát xanh, 2 tông nền xen kẽ theo shop, ô rẻ nhất viền xanh, giá tăng nền hồng / giảm nền xanh lá)."""
    shops = m["shops"]
    show_best = len(shops) > 1
    bcols = m.get("bcolors") or []
    nb = max(1, len(bcols))
    total = 1 + sum(max(1, len(s["colors"])) for s in shops) + (nb if show_best else 0)
    title = m["model"].upper() + "    " + " · ".join(s["doi_thu"] for s in shops)
    rows = [[{"text": title, "bold": True, "bg": "#3f4654", "fg": "#ffffff", "span": total, "align": "left",
              "size": 12, "h": 32, "css": "border-bottom:3px solid #dc2626"}]]
    hdr = {"bold": True, "bg": "#eef0f4", "fg": "#4b5563", "size": 10}
    r1 = [dict(hdr, text="Dung lượng", rowspan=2, align="left", w=_W_CAP, h=30)]
    r2 = []
    for k, s in enumerate(shops):
        mine = s["doi_thu"] == MY_SHOP
        zb = k % 2 == 1
        shop_bg = "#1d4ed8" if mine else ("#8a5a10" if (alt and zb) else "#565e6b")
        col_bg = "#dbe6fb" if mine else ("#fbeed3" if alt and zb else ("#e4ecfb" if alt else "#eef0f4"))
        r1.append({"text": ("★ " if mine else "") + s["doi_thu"], "bold": True, "bg": shop_bg, "fg": "#ffffff",
                   "span": max(1, len(s["colors"])), "css": "border-left:2px solid #ffffff"})
        for j, c in enumerate(s["colors"] or [""]):
            r2.append(dict(hdr, text=c.upper(), bg=col_bg, w=_W_PRICE, h=28,
                           css="border-left:2px solid #6b7280" if j == 0 else ""))
    if show_best:
        r1.append({"text": "RẺ NHẤT", "bold": True, "bg": "#16a34a", "fg": "#ffffff", "span": nb,
                   "css": "border-left:2px solid #ffffff"})
        for j, c in enumerate(bcols or [""]):
            r2.append(dict(hdr, text=c.upper(), bg="#cdeed8", fg="#166534", h=28,
                           css="border-left:2px solid #16a34a" if j == 0 else ""))
    rows += [r1, r2]
    for cap in m["caps"]:
        best = m["best"].get(cap)
        row = [{"text": cap, "bold": True, "fg": "#4b5563", "bg": "#ffffff", "align": "left", "h": 28}]
        for k, s in enumerate(shops):
            mine = s["doi_thu"] == MY_SHOP
            zb = k % 2 == 1
            base = "#eef3fd" if mine else ("#fff7e8" if alt and zb else ("#f3f7ff" if alt else "#ffffff"))
            cells = s["cells"].get(cap, {})
            for j, c in enumerate(s["colors"] or [""]):
                r = cells.get(c)
                v, ok = cell_price(r)
                bg, css = base, ("border-left:2px solid #6b7280" if j == 0 else "")
                if r and ok and r["gia"] and r.get("gia_truoc") and r["gia"] != r["gia_truoc"]:
                    bg = "#fde4e4" if r["gia"] > r["gia_truoc"] else "#ddf5e5"
                if show_best and best and r and ok and r["gia"] == best[0]:
                    bg, css = "#d6f1de", "border:2px solid #16a34a"
                txt = fmt_price(v, unit) if r else "–"
                row.append({"text": txt, "red": bool(r) and not ok, "bold": bool(r), "bg": bg, "css": css,
                            "fg": None if r else "#9ca3af"})
        if show_best:
            bc = m.get("best_c", {}).get(cap, {})
            for j, c in enumerate(bcols or [""]):
                b = bc.get(c)
                # 2 dòng trong 1 ô: giá + tên shop (chữ nhỏ) -> vừa độ rộng cột giá
                html = (f'{_esc(fmt_price(b[0], unit))}<br style="mso-data-placement:same-cell">'
                        f'<span style="font-size:8pt;font-weight:normal;color:#4b5563">{_esc(b[1])}</span>') if b else ""
                row.append({"text": f"{fmt_price(b[0], unit)} – {b[1]}" if b else "", "html": html, "bold": True,
                            "fg": "#15803d", "bg": "#e3f3e8", "wrap": True,
                            "css": "border-left:2px solid #16a34a" if j == 0 else ""})
            row[0]["h"] = 40
        rows.append(row)
    return rows


def cheaper_than_mine(rows, my_shop=MY_SHOP):
    """Các giá đối thủ (còn hàng) RẺ HƠN Hoàng Phát 360 cùng model + dung lượng + màu.
    Trả về list (model, dung_luong, mau, shop, gia_shop, gia_minh), chênh nhiều nhất trước."""
    out = []
    for m in build_compare(rows, [my_shop]):
        mine = next((s for s in m["shops"] if s["doi_thu"] == my_shop), None)
        if not mine:
            continue
        for cap, cells in mine["cells"].items():
            for c, r in cells.items():
                if not (r and r["gia"] and r["trang_thai"] == "Còn hàng"):
                    continue
                for s in m["shops"]:
                    if s is mine:
                        continue
                    o = s["cells"].get(cap, {}).get(c)
                    if o and o["gia"] and o["trang_thai"] == "Còn hàng" and o["gia"] < r["gia"]:
                        out.append((m["model"], cap, c, s["doi_thu"], o["gia"], r["gia"]))
    out.sort(key=lambda x: x[5] - x[4], reverse=True)
    return out


def cheaper_message(items, unit="nghin", limit=4):
    """Nội dung thông báo ngắn (Windows giới hạn ~250 ký tự)."""
    lines = []
    for model, cap, c, shop, g, mine in items[:limit]:
        lines.append(f"{model.replace('iPhone ', '')} {cap} {c}: {shop} {fmt_price(g, unit)} (mình {fmt_price(mine, unit)})")
    if len(items) > limit:
        lines.append(f"… và {len(items) - limit} giá khác")
    msg = "\n".join(lines)
    return msg if len(msg) <= 250 else msg[:247] + "…"
