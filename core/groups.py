"""Gom bảng giá thành nhóm theo model (giống bảng SO GIÁ): mỗi nhóm có hàng màu, các hàng dung lượng."""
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
    return models


def compare_to_cells(m, unit="nghin"):
    """Bảng so sánh 1 model -> hàng ô cho copy (có gộp ô tên shop)."""
    shops = m["shops"]
    show_best = len(shops) > 1
    total = 1 + sum(max(1, len(s["colors"])) for s in shops) + (1 if show_best else 0)
    rows = [[{"text": m["model"].upper(), "bold": True, "bg": "#595959", "fg": "#ffffff", "span": total}]]
    r1 = [{"text": "Dung lượng", "bold": True, "bg": "#a6a6a6", "fg": "#ffffff"}]
    r2 = [{"text": "", "bg": "#a6a6a6"}]
    for s in shops:
        r1.append({"text": s["doi_thu"], "bold": True, "bg": "#7f7f7f", "fg": "#ffffff", "span": max(1, len(s["colors"]))})
        r2 += [{"text": c.upper(), "bold": True, "bg": "#d9d9d9"} for c in (s["colors"] or [""])]
    if show_best:
        r1.append({"text": "RẺ NHẤT", "bold": True, "bg": "#16a34a", "fg": "#ffffff"})
        r2.append({"text": "", "bg": "#16a34a"})
    rows += [r1, r2]
    for cap in m["caps"]:
        best = m["best"].get(cap)
        row = [{"text": cap}]
        for s in shops:
            cells = s["cells"].get(cap, {})
            for c in (s["colors"] or [""]):
                r = cells.get(c)
                v, ok = cell_price(r)
                is_best = bool(len(shops) > 1 and best and r and ok and r["gia"] == best[0])
                row.append({"text": fmt_price(v, unit) if r else "", "red": not ok, "bold": True,
                            "bg": "#dcf3e3" if is_best else None})
        if show_best:
            row.append({"text": f"{fmt_price(best[0], unit)} – {best[1]}" if best else "", "bold": True, "fg": "#15803d"})
        rows.append(row)
    return rows
