"""Gom bảng giá thành nhóm theo model (giống bảng SO GIÁ): mỗi nhóm có hàng màu, các hàng dung lượng."""
from .db import cap_value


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
        if r["mau"] not in g["_pos"]:
            g["_pos"][r["mau"]] = (r.get("vi_tri") or 0, len(g["_pos"]))
        g["caps"].setdefault(r["dung_luong"], {})[r["mau"]] = r
    for g in groups:
        g["colors"] = sorted(g["_pos"], key=lambda c: g["_pos"][c])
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
