"""Quét Giá iPhone – tool portable quét giá đối thủ, lưu SQLite, đồng bộ Google Sheet.

Chạy:  QuetGiaIPhone.exe            -> mở giao diện
       QuetGiaIPhone.exe --auto     -> quét + gửi Sheet rồi tự thoát (dùng cho lịch Windows)
"""
import csv
import logging
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from core import APP_NAME, APP_VERSION
from core import config as config_mod
from core.db import DB
from core.parsers import PARSERS, competitor_name, parser_for
from core.paths import LOG_FILE, app_dir
from core.scanner import run_scan
from core.sheet_sync import sync
from core.clipboard import set_clipboard, table_to_html, table_to_text
from core.groups import build_groups, cell_price, fmt_price, group_to_cells

TASK_NAME = "QuetGiaIPhone_HangNgay"

logging.basicConfig(filename=LOG_FILE, level=logging.INFO, encoding="utf-8",
                    format="%(asctime)s %(message)s")


def resource(name):
    base = getattr(sys, "_MEIPASS", app_dir())
    return os.path.join(base, name)


def fmt_money(v):
    return f"{v:,}".replace(",", ".") if isinstance(v, int) else ""


# ------------------------------------------------------------------ auto mode
def auto_mode():
    cfg = config_mod.load()
    db = DB()
    logging.info("=== Quét tự động ===")
    scan_id, n, e = run_scan(db, cfg, log=logging.info)
    if cfg.get("auto_sync_after_scan", True) and cfg.get("sheet_webapp_url"):
        ok, msg = sync(db, cfg, scan_id)
        logging.info(("Gửi Sheet: " if ok else "Gửi Sheet lỗi: ") + msg)


# ------------------------------------------------------------------ GUI
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("1150x680")
        self.minsize(900, 520)
        try:
            self.iconbitmap(resource("icon.ico"))
        except Exception:
            pass
        self.cfg = config_mod.load()
        self.db = DB()
        self.msgq = queue.Queue()
        self.busy = False
        self.stop_req = False

        style = ttk.Style(self)
        try:
            style.theme_use("vista" if os.name == "nt" else "clam")
        except Exception:
            pass
        style.configure("Treeview", rowheight=24, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.configure("Big.TButton", font=("Segoe UI", 10, "bold"), padding=6)

        self._build()
        self.refresh_all()
        self.after(150, self._pump)

    # ---------------- layout
    def _build(self):
        top = ttk.Frame(self, padding=(10, 8))
        top.pack(fill="x")
        self.btn_scan = ttk.Button(top, text="▶  Quét ngay", style="Big.TButton", command=self.start_scan)
        self.btn_scan.pack(side="left")
        self.btn_stop = ttk.Button(top, text="■ Dừng", command=self.stop_scan, state="disabled")
        self.btn_stop.pack(side="left", padx=6)
        ttk.Button(top, text="⇪  Gửi lên Google Sheet", command=self.do_sync).pack(side="left", padx=6)
        ttk.Button(top, text="Xuất Excel (CSV)", command=self.export_csv).pack(side="left", padx=6)
        self.lbl_status = ttk.Label(top, text="", foreground="#555")
        self.lbl_status.pack(side="right")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._tab_groups()
        self._tab_prices()
        self._tab_changes()
        self._tab_links()
        self._tab_settings()
        self._tab_log()

    def _tree(self, parent, cols, widths):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        tv = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        for c, w in zip(cols, widths):
            tv.heading(c, text=c)
            tv.column(c, width=w, anchor="e" if c in ("Giá", "Giá trước", "Chênh", "Giá cũ", "Giá mới") else "w")
        vs = ttk.Scrollbar(frame, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=vs.set)
        tv.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        tv.tag_configure("het", foreground="#c00000")
        tv.tag_configure("tang", background="#fde8e8")
        tv.tag_configure("giam", background="#e6f4ea")
        return tv

    # ---------------- Bảng nhóm (giống bảng SO GIÁ)
    def _tab_groups(self):
        f = ttk.Frame(self.nb, padding=8)
        self.tab_groups = f
        self.nb.add(f, text="  Bảng nhóm  ")
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Đối thủ:").pack(side="left")
        self.cb_g_doithu = ttk.Combobox(bar, state="readonly", width=16)
        self.cb_g_doithu.pack(side="left", padx=(4, 14))
        self.cb_g_doithu.bind("<<ComboboxSelected>>", lambda e: self.refresh_groups())
        ttk.Label(bar, text="Copy giá dạng:").pack(side="left")
        self.var_unit = tk.StringVar(value=self.cfg.get("don_vi_copy", "nghin"))
        for txt, val in (("41.490 (nghìn)", "nghin"), ("41.490.000 (đồng)", "dong")):
            ttk.Radiobutton(bar, text=txt, value=val, variable=self.var_unit,
                            command=self._unit_changed).pack(side="left", padx=4)
        ttk.Button(bar, text="📋  Copy tất cả nhóm", command=self.copy_all_groups).pack(side="left", padx=12)
        self.lbl_copy = ttk.Label(bar, text="Bấm vào 1 ô giá để copy riêng ô đó", foreground="#666")
        self.lbl_copy.pack(side="left")

        wrap = ttk.Frame(f)
        wrap.pack(fill="both", expand=True)
        self.g_canvas = tk.Canvas(wrap, highlightthickness=0, background="#ffffff")
        vs = ttk.Scrollbar(wrap, orient="vertical", command=self.g_canvas.yview)
        self.g_canvas.configure(yscrollcommand=vs.set)
        self.g_canvas.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        self.g_inner = tk.Frame(self.g_canvas, background="#ffffff")
        self.g_win = self.g_canvas.create_window((0, 0), window=self.g_inner, anchor="nw")
        self.g_inner.bind("<Configure>", lambda e: self.g_canvas.configure(scrollregion=self.g_canvas.bbox("all")))
        self.g_canvas.bind("<Configure>", self._groups_resized)
        self.g_canvas.bind_all("<MouseWheel>", self._wheel)
        self._g_cols = 0
        self._groups = []

    def _wheel(self, e):
        if self.nb.select() == str(self.tab_groups):
            self.g_canvas.yview_scroll(int(-e.delta / 120), "units")

    def _unit_changed(self):
        self.cfg["don_vi_copy"] = self.var_unit.get()
        config_mod.save(self.cfg)

    def _groups_resized(self, e):
        self.g_canvas.itemconfigure(self.g_win, width=e.width)
        if abs(e.width - self._g_cols) > 40:      # _g_cols lưu bề rộng lần vẽ trước
            self._g_cols = e.width
            if getattr(self, "_g_job", None):
                self.after_cancel(self._g_job)
            self._g_job = self.after(120, self._draw_groups)

    def refresh_groups(self):
        rows = self.db.latest_table(self.cfg.get("thu_tu_model"))
        names = sorted({r["doi_thu"] for r in rows})
        cur = self.cb_g_doithu.get()
        self.cb_g_doithu["values"] = ["Tất cả"] + names
        if cur not in ["Tất cả"] + names:
            cur = names[0] if len(names) == 1 else "Tất cả"
        self.cb_g_doithu.set(cur)
        self._groups = build_groups(rows, None if cur == "Tất cả" else cur)
        self._draw_groups()

    def _draw_groups(self):
        for w in self.g_inner.winfo_children():
            w.destroy()
        if not self._groups:
            tk.Label(self.g_inner, text="Chưa có dữ liệu – bấm ▶ Quét ngay", bg="#ffffff",
                     fg="#888", font=("Segoe UI", 12)).grid(padx=20, pady=30)
            return
        # Xếp thẻ theo thứ tự, hết chỗ ngang thì xuống hàng (giữ đúng thứ tự Duo → 18 Pro Max → …)
        avail = max(400, self.g_canvas.winfo_width() - 10)
        row_frame, used = None, avail + 1
        for g in self._groups:
            card_probe = self._group_card(self.g_inner, g)
            card_probe.update_idletasks()
            w = card_probe.winfo_reqwidth() + 16
            if row_frame is None or used + w > avail:
                row_frame = tk.Frame(self.g_inner, background="#ffffff")
                row_frame.pack(anchor="w", fill="x")
                used = 0
            card_probe.destroy()
            card = self._group_card(row_frame, g)
            card.pack(side="left", anchor="n", padx=8, pady=8)
            used += w

    def _group_card(self, parent, g):
        BORDER, HEAD, SUB = "#bfbfbf", "#595959", "#a6a6a6"
        unit = self.var_unit.get()
        card = tk.Frame(parent, background=BORDER, bd=0)
        n = len(g["colors"])
        top = tk.Frame(card, background=HEAD)
        top.grid(row=0, column=0, columnspan=n + 1, sticky="we", padx=1, pady=(1, 0))
        tk.Label(top, text=g["model"].upper(), bg=HEAD, fg="white",
                 font=("Segoe UI", 11, "bold"), padx=8, pady=4).pack(side="left")
        tk.Label(top, text=g["doi_thu"], bg=HEAD, fg="#e0e0e0", font=("Segoe UI", 9)).pack(side="left")
        tk.Button(top, text="📋 Copy", relief="flat", bg="#7f7f7f", fg="white", activebackground="#999",
                  cursor="hand2", font=("Segoe UI", 9), command=lambda: self.copy_groups([g])).pack(
            side="right", padx=4, pady=3)

        cw = max(9, min(16, max([len(c) for c in g["colors"]] + [6]) + 2))

        def cell(r, c, text, bg="#ffffff", fg="#000000", bold=False, w=None, cmd=None, tip=None):
            w = w or cw
            lb = tk.Label(card, text=text, bg=bg, fg=fg, width=w, padx=4, pady=3,
                          font=("Segoe UI", 10, "bold" if bold else "normal"))
            lb.grid(row=r, column=c, sticky="nsew", padx=(1, 0) if c else (1, 0), pady=(1, 0))
            if c == n:
                lb.grid_configure(padx=1)
            if cmd:
                lb.configure(cursor="hand2")
                lb.bind("<Button-1>", lambda e: cmd())
            if tip:
                lb.bind("<Enter>", lambda e: self.lbl_copy.config(text=tip))
            return lb

        cell(1, 0, "Dung lượng", SUB, "white", True, 10)
        for j, c in enumerate(g["colors"]):
            cell(1, j + 1, c.upper(), SUB, "white", True)
        for i, cap in enumerate(g["caps"]):
            r = i + 2
            cell(r, 0, cap["cap"], "#f2f2f2", "#000", False, 10)
            for j, c in enumerate(g["colors"]):
                row = cap["cells"].get(c)
                v, ok = cell_price(row)
                txt = fmt_price(v, unit) if row else "–"
                tip = None
                if row:
                    tip = (f"{g['model']} {cap['cap']} {c}: {fmt_price(v, 'dong') or 'không có giá'}đ"
                           f" – {row['trang_thai']} – cập nhật {row['thoi_gian']}")
                bg = "#ffffff"
                if row and ok and row["gia"] and row["gia_truoc"] and row["gia"] != row["gia_truoc"]:
                    bg = "#fde8e8" if row["gia"] > row["gia_truoc"] else "#e6f4ea"
                cell(r, j + 1, txt, bg, "#000000" if ok else "#ff0000", True,
                     cmd=(lambda t=txt: self._copy_one(t)) if row else None, tip=tip)
        # viền dưới
        tk.Frame(card, height=1, bg=BORDER).grid(row=len(g["caps"]) + 2, column=0, columnspan=n + 1)
        return card

    def _copy_one(self, text):
        set_clipboard(text, None, self)
        self.lbl_copy.config(text=f"Đã copy: {text}")

    def copy_groups(self, groups):
        unit = self.var_unit.get()
        show_dt = len({g["doi_thu"] for g in self._groups}) > 1
        all_rows = []
        for k, g in enumerate(groups):
            if k:
                all_rows.append([{"text": ""}])
            all_rows.extend(group_to_cells(g, unit, show_dt))
        html_tables = "".join(table_to_html(group_to_cells(g, unit, show_dt)) + "<br>" for g in groups)
        set_clipboard(table_to_text(all_rows), html_tables, self)
        self.lbl_copy.config(text=f"Đã copy {len(groups)} nhóm – dán vào Google Sheet/Excel (giữ chữ đỏ)")

    def copy_all_groups(self):
        if self._groups:
            self.copy_groups(self._groups)

    def _tab_prices(self):
        f = ttk.Frame(self.nb, padding=8)
        self.nb.add(f, text="  Danh sách giá  ")
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Đối thủ:").pack(side="left")
        self.cb_doithu = ttk.Combobox(bar, state="readonly", width=18)
        self.cb_doithu.pack(side="left", padx=(4, 12))
        self.cb_doithu.bind("<<ComboboxSelected>>", lambda e: self.refresh_prices())
        ttk.Label(bar, text="Tìm:").pack(side="left")
        self.var_find = tk.StringVar()
        ent = ttk.Entry(bar, textvariable=self.var_find, width=30)
        ent.pack(side="left", padx=4)
        self.var_find.trace_add("write", lambda *a: self.refresh_prices())
        ttk.Label(bar, text="  Đỏ = hết hàng/giá liên hệ, (giá) = giá gần nhất   Hồng = tăng   Xanh = giảm",
                  foreground="#666").pack(side="left", padx=10)
        cols = ("Đối thủ", "Model", "Dung lượng", "Màu", "Giá", "Giá trước", "Chênh", "Trạng thái", "Cập nhật")
        self.tv_prices = self._tree(f, cols, (110, 200, 90, 140, 110, 110, 100, 120, 150))
        self.tv_prices.bind("<Double-1>", self.show_history)

    def _tab_changes(self):
        f = ttk.Frame(self.nb, padding=8)
        self.nb.add(f, text="  Thay đổi giá  ")
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Trong").pack(side="left")
        self.cb_days = ttk.Combobox(bar, state="readonly", width=6, values=["1", "3", "7", "30", "90"])
        self.cb_days.set("7")
        self.cb_days.pack(side="left", padx=4)
        self.cb_days.bind("<<ComboboxSelected>>", lambda e: self.refresh_changes())
        ttk.Label(bar, text="ngày gần đây").pack(side="left")
        cols = ("Thời gian", "Đối thủ", "Model", "Dung lượng", "Màu", "Giá cũ", "Giá mới", "Trạng thái")
        self.tv_changes = self._tree(f, cols, (150, 110, 200, 90, 140, 110, 110, 160))

    def _tab_links(self):
        f = ttk.Frame(self.nb, padding=8)
        self.nb.add(f, text="  Link đối thủ  ")
        ttk.Label(f, text="Dán link trang danh mục (tự tìm mọi sản phẩm) hoặc link trang sản phẩm "
                          "(tự lấy đủ dung lượng + màu). Web đang hỗ trợ: "
                          + ", ".join(p.name for p in PARSERS), foreground="#555").pack(anchor="w")
        add = ttk.Frame(f)
        add.pack(fill="x", pady=6)
        self.var_url = tk.StringVar()
        ttk.Entry(add, textvariable=self.var_url).pack(side="left", fill="x", expand=True)
        ttk.Button(add, text="+ Thêm link", command=self.add_link).pack(side="left", padx=6)
        cols = ("Bật", "Đối thủ", "Link", "Hỗ trợ")
        self.tv_links = self._tree(f, cols, (50, 120, 650, 90))
        btns = ttk.Frame(f)
        btns.pack(fill="x", pady=6)
        ttk.Button(btns, text="Bật / Tắt", command=self.toggle_link).pack(side="left")
        ttk.Button(btns, text="Xoá link", command=self.del_link).pack(side="left", padx=6)
        ttk.Button(btns, text="Mở trên trình duyệt", command=self.open_link).pack(side="left")

    def _tab_settings(self):
        f = ttk.Frame(self.nb, padding=14)
        self.nb.add(f, text="  Cài đặt  ")
        g = ttk.LabelFrame(f, text=" Google Sheet ", padding=10)
        g.pack(fill="x")
        ttk.Label(g, text="URL Web App (Apps Script):").grid(row=0, column=0, sticky="w")
        self.var_wa = tk.StringVar(value=self.cfg.get("sheet_webapp_url", ""))
        ttk.Entry(g, textvariable=self.var_wa, width=95).grid(row=0, column=1, sticky="we", padx=6)
        ttk.Label(g, text="Tên tab nhận dữ liệu:").grid(row=1, column=0, sticky="w", pady=4)
        self.var_tab = tk.StringVar(value=self.cfg.get("sheet_tab", "GIA_DOI_THU"))
        ttk.Entry(g, textvariable=self.var_tab, width=25).grid(row=1, column=1, sticky="w", padx=6)
        self.var_autosync = tk.BooleanVar(value=self.cfg.get("auto_sync_after_scan", True))
        ttk.Checkbutton(g, text="Quét xong tự gửi lên Google Sheet", variable=self.var_autosync).grid(
            row=2, column=1, sticky="w", padx=6)
        b = ttk.Frame(g)
        b.grid(row=3, column=1, sticky="w", padx=6, pady=(6, 0))
        ttk.Button(b, text="Copy code Apps Script", command=self.copy_gs).pack(side="left")
        ttk.Button(b, text="Hướng dẫn tạo Web App", command=self.guide_gs).pack(side="left", padx=6)

        s = ttk.LabelFrame(f, text=" Quét tự động mỗi ngày (Lịch Windows – chạy kể cả khi tool đang tắt) ",
                           padding=10)
        s.pack(fill="x", pady=12)
        ttk.Label(s, text="Giờ quét (HH:MM):").grid(row=0, column=0, sticky="w")
        self.var_time = tk.StringVar(value=self.cfg.get("auto_time", "06:30"))
        ttk.Entry(s, textvariable=self.var_time, width=8).grid(row=0, column=1, sticky="w", padx=6)
        ttk.Button(s, text="Bật lịch quét", command=self.create_task).grid(row=0, column=2, padx=6)
        ttk.Button(s, text="Tắt lịch quét", command=self.delete_task).grid(row=0, column=3)
        self.lbl_task = ttk.Label(s, text="", foreground="#555")
        self.lbl_task.grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))

        o = ttk.LabelFrame(f, text=" Khác ", padding=10)
        o.pack(fill="x")
        ttk.Label(o, text="Nghỉ giữa 2 trang (giây):").grid(row=0, column=0, sticky="w")
        self.var_delay = tk.StringVar(value=str(self.cfg.get("delay_seconds", 0.8)))
        ttk.Entry(o, textvariable=self.var_delay, width=8).grid(row=0, column=1, sticky="w", padx=6)
        ttk.Button(o, text="Mở thư mục dữ liệu", command=lambda: os.startfile(app_dir())
                   if os.name == "nt" else None).grid(row=0, column=2, padx=12)

        ttk.Button(f, text="💾  Lưu cài đặt", style="Big.TButton", command=self.save_settings).pack(
            anchor="w", pady=12)
        self.after(500, self.check_task)

    def _tab_log(self):
        f = ttk.Frame(self.nb, padding=8)
        self.tab_log = f
        self.nb.add(f, text="  Nhật ký  ")
        self.txt_log = tk.Text(f, wrap="word", font=("Consolas", 10), height=10)
        vs = ttk.Scrollbar(f, orient="vertical", command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=vs.set)
        self.txt_log.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")

    # ---------------- data views
    def refresh_all(self):
        self.refresh_groups()
        self.refresh_prices()
        self.refresh_changes()
        self.refresh_links()
        last = self.db.last_scan()
        if last:
            self.lbl_status.config(text=f"Lần quét gần nhất: {last['ket_thuc']} – {last['so_dong']} giá, "
                                        f"{last['so_loi']} lỗi" + (" – đã gửi Sheet" if last['da_gui_sheet'] else ""))
        else:
            self.lbl_status.config(text="Chưa quét lần nào – bấm ▶ Quét ngay")

    def refresh_prices(self):
        rows = self.db.latest_table(self.cfg.get("thu_tu_model"))
        names = sorted({r["doi_thu"] for r in rows})
        cur = self.cb_doithu.get() or "Tất cả"
        self.cb_doithu["values"] = ["Tất cả"] + names
        self.cb_doithu.set(cur if cur in ["Tất cả"] + names else "Tất cả")
        key = self.var_find.get().lower().strip()
        self.tv_prices.delete(*self.tv_prices.get_children())
        for r in rows:
            if self.cb_doithu.get() != "Tất cả" and r["doi_thu"] != self.cb_doithu.get():
                continue
            text = f"{r['model']} {r['dung_luong']} {r['mau']}".lower()
            if key and not all(k in text for k in key.split()):
                continue
            chenh = (r["gia"] - r["gia_truoc"]) if (r["gia"] and r["gia_truoc"]) else None
            tags = []
            if r["trang_thai"] != "Còn hàng":
                tags.append("het")
            if chenh:
                tags.append("tang" if chenh > 0 else "giam")
            self.tv_prices.insert("", "end", values=(
                r["doi_thu"], r["model"], r["dung_luong"], r["mau"],
                fmt_money(r["gia"]) if r["gia"] else (f"({fmt_money(r['gia_gan_nhat'])})" if r["gia_gan_nhat"] else ""),
                fmt_money(r["gia_truoc"]), ("+" if chenh and chenh > 0 else "") + fmt_money(chenh) if chenh else "",
                r["trang_thai"], r["thoi_gian"]), tags=tags)

    def refresh_changes(self):
        self.tv_changes.delete(*self.tv_changes.get_children())
        for r in self.db.changes(int(self.cb_days.get() or 7)):
            tags = []
            if r["gia"] and r["gia_cu"]:
                tags.append("tang" if r["gia"] > r["gia_cu"] else "giam" if r["gia"] < r["gia_cu"] else "")
            tt = r["trang_thai"] if r["trang_thai"] == r["tt_cu"] else f"{r['tt_cu']} → {r['trang_thai']}"
            self.tv_changes.insert("", "end", values=(
                r["thoi_gian"], r["doi_thu"], r["model"], r["dung_luong"], r["mau"],
                fmt_money(r["gia_cu"]), fmt_money(r["gia"]), tt), tags=[t for t in tags if t])

    def refresh_links(self):
        self.tv_links.delete(*self.tv_links.get_children())
        for l in self.db.links():
            self.tv_links.insert("", "end", iid=str(l["id"]), values=(
                "✔" if l["bat"] else "", l["doi_thu"], l["url"], "Có" if parser_for(l["url"]) else "Chưa"))

    def show_history(self, _e=None):
        sel = self.tv_prices.selection()
        if not sel:
            return
        v = self.tv_prices.item(sel[0], "values")
        hist = self.db.history(v[0], v[1], v[2], v[3])
        w = tk.Toplevel(self)
        w.title(f"Lịch sử giá – {v[0]} {v[1]} {v[2]} {v[3]}")
        w.geometry("520x420")
        tv = self._tree(w, ("Thời gian", "Giá", "Trạng thái"), (180, 140, 160))
        for h in hist:
            tv.insert("", "end", values=(h["thoi_gian"], fmt_money(h["gia"]), h["trang_thai"]),
                      tags=["het"] if h["trang_thai"] != "Còn hàng" else [])

    # ---------------- links
    def add_link(self):
        url = self.var_url.get().strip()
        if not url.startswith("http"):
            messagebox.showwarning(APP_NAME, "Link phải bắt đầu bằng http:// hoặc https://")
            return
        self.db.add_link(competitor_name(url), url)
        self.var_url.set("")
        self.refresh_links()
        if not parser_for(url):
            messagebox.showinfo(APP_NAME, "Đã thêm link, nhưng web này chưa có bộ đọc giá.\n"
                                          "Gửi link cho người làm tool để bổ sung.")

    def _sel_link(self):
        sel = self.tv_links.selection()
        return int(sel[0]) if sel else None

    def toggle_link(self):
        lid = self._sel_link()
        if lid is None:
            return
        l = next(x for x in self.db.links() if x["id"] == lid)
        self.db.update_link(lid, bat=0 if l["bat"] else 1)
        self.refresh_links()

    def del_link(self):
        lid = self._sel_link()
        if lid is not None and messagebox.askyesno(APP_NAME, "Xoá link này? (giá đã lưu vẫn giữ)"):
            self.db.delete_link(lid)
            self.refresh_links()

    def open_link(self):
        lid = self._sel_link()
        if lid is not None:
            webbrowser.open(next(x for x in self.db.links() if x["id"] == lid)["url"])

    # ---------------- scan
    def log(self, msg):
        self.msgq.put(("log", msg))

    def _pump(self):
        try:
            while True:
                kind, data = self.msgq.get_nowait()
                if kind == "log":
                    self.txt_log.insert("end", f"{datetime.now():%H:%M:%S}  {data}\n")
                    self.txt_log.see("end")
                    logging.info(data)
                elif kind == "done":
                    self._scan_done(*data)
        except queue.Empty:
            pass
        self.after(150, self._pump)

    def start_scan(self):
        if self.busy:
            return
        self.busy, self.stop_req = True, False
        self.btn_scan.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.lbl_status.config(text="Đang quét…")
        self.nb.select(self.tab_log)
        self.log("=== Bắt đầu quét ===")
        cfg = dict(self.cfg)

        def work():
            try:
                res = run_scan(self.db, cfg, log=self.log, stop_flag=lambda: self.stop_req)
                sync_msg = None
                if cfg.get("auto_sync_after_scan") and cfg.get("sheet_webapp_url"):
                    ok, sync_msg = sync(self.db, cfg, res[0])
                    self.log(("Gửi Sheet: " if ok else "Gửi Sheet lỗi: ") + sync_msg)
                self.msgq.put(("done", (res, None)))
            except Exception as e:
                self.msgq.put(("done", (None, str(e))))

        threading.Thread(target=work, daemon=True).start()

    def stop_scan(self):
        self.stop_req = True
        self.log("Đang dừng sau trang hiện tại…")

    def _scan_done(self, res, err):
        self.busy = False
        self.btn_scan.config(state="normal")
        self.btn_stop.config(state="disabled")
        if err:
            self.log("LỖI: " + err)
            messagebox.showerror(APP_NAME, err)
        self.refresh_all()
        if res and res[1]:
            self.nb.select(self.tab_groups)

    def do_sync(self):
        self.save_settings(silent=True)
        last = self.db.last_scan()
        ok, msg = sync(self.db, self.cfg, last["id"] if last else None)
        self.log(("Gửi Sheet: " if ok else "Gửi Sheet lỗi: ") + msg)
        (messagebox.showinfo if ok else messagebox.showerror)(APP_NAME, msg)
        self.refresh_all()

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", initialfile=f"GiaDoiThu_{datetime.now():%Y%m%d_%H%M}.csv",
            filetypes=[("CSV (mở bằng Excel)", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Đối thủ", "Model", "Dung lượng", "Màu", "Giá", "Giá trước", "Trạng thái", "Cập nhật", "Link"])
            for r in self.db.latest_table(self.cfg.get("thu_tu_model")):
                w.writerow([r["doi_thu"], r["model"], r["dung_luong"], r["mau"], r["gia"] or r["gia_gan_nhat"] or "",
                            r["gia_truoc"] or "", r["trang_thai"], r["thoi_gian"], r["url"]])
        messagebox.showinfo(APP_NAME, "Đã xuất file:\n" + path)

    # ---------------- settings
    def save_settings(self, silent=False):
        self.cfg["sheet_webapp_url"] = self.var_wa.get().strip()
        self.cfg["sheet_tab"] = self.var_tab.get().strip() or "GIA_DOI_THU"
        self.cfg["auto_sync_after_scan"] = bool(self.var_autosync.get())
        self.cfg["auto_time"] = self.var_time.get().strip()
        try:
            self.cfg["delay_seconds"] = max(0.0, float(self.var_delay.get().replace(",", ".")))
        except ValueError:
            pass
        config_mod.save(self.cfg)
        if not silent:
            messagebox.showinfo(APP_NAME, "Đã lưu cài đặt.")

    def copy_gs(self):
        try:
            with open(resource(os.path.join("appsscript", "NhanGia.gs")), encoding="utf-8") as f:
                code = f.read()
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Không tìm thấy code: {e}")
            return
        self.clipboard_clear()
        self.clipboard_append(code)
        messagebox.showinfo(APP_NAME, "Đã copy code Apps Script. Dán vào Google Sheet → Tiện ích mở rộng → Apps Script.")

    def guide_gs(self):
        messagebox.showinfo("Tạo Web App nhận giá", (
            "1. Bấm 'Copy code Apps Script'.\n"
            "2. Mở Google Sheet bảng giá → Tiện ích mở rộng → Apps Script.\n"
            "3. Tạo file mới (dấu +), dán code, bấm Lưu.\n"
            "4. Triển khai → Tùy chọn triển khai mới → biểu tượng bánh răng → Ứng dụng web.\n"
            "   • Thực thi với tư cách: Tôi\n"
            "   • Người có quyền truy cập: Bất kỳ ai\n"
            "5. Bấm Triển khai → cấp quyền → copy 'URL ứng dụng web'.\n"
            "6. Dán URL vào ô bên trên, bấm Lưu cài đặt, rồi bấm 'Gửi lên Google Sheet' để thử."))

    def _exe_cmd(self):
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}" --auto'
        return f'"{sys.executable}" "{os.path.abspath(__file__)}" --auto'

    def create_task(self):
        t = self.var_time.get().strip()
        try:
            datetime.strptime(t, "%H:%M")
        except ValueError:
            messagebox.showwarning(APP_NAME, "Giờ phải dạng HH:MM, ví dụ 06:30")
            return
        self.save_settings(silent=True)
        if os.name != "nt":
            messagebox.showinfo(APP_NAME, "Chỉ hỗ trợ trên Windows.")
            return
        r = subprocess.run(["schtasks", "/Create", "/F", "/TN", TASK_NAME, "/SC", "DAILY", "/ST", t,
                            "/TR", self._exe_cmd()], capture_output=True, text=True,
                           creationflags=0x08000000)
        if r.returncode == 0:
            messagebox.showinfo(APP_NAME, f"Đã bật quét tự động lúc {t} mỗi ngày.\n"
                                          "Máy cần đang bật (không cần mở tool).")
        else:
            messagebox.showerror(APP_NAME, "Không tạo được lịch:\n" + (r.stderr or r.stdout))
        self.check_task()

    def delete_task(self):
        if os.name != "nt":
            return
        subprocess.run(["schtasks", "/Delete", "/F", "/TN", TASK_NAME], capture_output=True,
                       creationflags=0x08000000)
        self.check_task()

    def check_task(self):
        if os.name != "nt":
            self.lbl_task.config(text="(Lịch quét chỉ có trên Windows)")
            return
        r = subprocess.run(["schtasks", "/Query", "/TN", TASK_NAME, "/FO", "LIST"], capture_output=True,
                           text=True, creationflags=0x08000000)
        if r.returncode == 0:
            nxt = [l for l in r.stdout.splitlines() if "Next Run" in l or "Lần chạy" in l]
            self.lbl_task.config(text="✔ Lịch quét đang BẬT. " + (nxt[0].strip() if nxt else ""),
                                 foreground="#1a7f37")
        else:
            self.lbl_task.config(text="Lịch quét đang TẮT.", foreground="#b00")


def main():
    if "--auto" in sys.argv:
        auto_mode()
        return
    App().mainloop()


if __name__ == "__main__":
    main()
