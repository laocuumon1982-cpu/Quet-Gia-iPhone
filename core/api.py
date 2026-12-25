"""Phần xử lý cho giao diện web: mọi hàm public của Api được gọi từ JavaScript."""
import csv
import logging
import os
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime

from . import APP_NAME, APP_VERSION
from . import config as config_mod
from . import locked as locked_mod
from . import updater
from .clipboard import set_clipboard, table_to_html, table_to_text
from .db import DB, now
from .groups import set_color_order, build_compare, build_groups, compare_to_cells, group_to_cells
from .parsers import PARSERS, competitor_name, parser_for
from .paths import app_dir, data_path
from .scanner import run_scan
from .sheet_sync import sync

TASK_NAME = "QuetGiaIPhone_HangNgay"
IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"
MAC_AGENT = os.path.expanduser("~/Library/LaunchAgents/vn.duyanh.quetgiaiphone.plist")
NOWIN = 0x08000000 if IS_WIN else 0


CODE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource(*parts):
    """File đi kèm chương trình (web/, appsscript/, icon) – nằm cạnh mã nguồn, không phải thư mục dữ liệu."""
    base = getattr(sys, "_MEIPASS", CODE_DIR)
    return os.path.join(base, *parts)


class Engine:
    def __init__(self):
        self.cfg = config_mod.load()
        set_color_order(self.cfg.get("thu_tu_mau"), self.cfg.get("thu_tu_mau_model") or {})
        self.lock = threading.Lock()
        self.running = False
        self.stop_req = False
        self.logs = []                    # [(n, "HH:MM:SS  text")]
        self.n = 0
        locked_mod.load_all(self.log)     # cấu hình shop đã chốt (thư mục "Cấu hình" cạnh exe)
        self.db = DB(locked=locked_mod.for_db())
        self.prog = {"i": 0, "n": 0, "url": ""}
        self.last_msg = ""
        self.next_auto = 0.0              # thời điểm (epoch) lần tự quét tiếp theo
        self.last_ping = time.time()
        self.notifier = None              # hàm (tiêu đề, nội dung) hiện thông báo góc phải

    # ---- tự quét mỗi N phút (khi tool đang mở)
    def schedule_next(self, from_now=True):
        if self.cfg.get("auto_bat") and int(self.cfg.get("auto_phut") or 0) > 0:
            self.next_auto = time.time() + int(self.cfg["auto_phut"]) * 60
        else:
            self.next_auto = 0.0

    def start_auto_loop(self):
        self.schedule_next()

        def loop():
            while True:
                time.sleep(5)
                try:
                    if self.next_auto and not self.running and time.time() >= self.next_auto:
                        self.log(f"⏱ Tự quét (mỗi {self.cfg.get('auto_phut')} phút)")
                        self.scan()
                except Exception as ex:   # noqa: BLE001
                    logging.info(f"auto loop: {ex}")
        threading.Thread(target=loop, daemon=True).start()

    def notify_cheaper(self):
        """Quét xong: có giá đối thủ rẻ hơn Hoàng Phát 360 -> thông báo pop-up góc phải."""
        if not self.cfg.get("bao_re_hon", True) or not self.notifier:
            return
        try:
            from .groups import cheaper_than_mine, cheaper_message
            items = cheaper_than_mine(self.db.latest_table(self.cfg.get("thu_tu_model")))
            if items:
                self.log(f"🔔 Có {len(items)} giá rẻ hơn Hoàng Phát 360")
                self.notifier(f"⚠ {len(items)} giá rẻ hơn Hoàng Phát 360",
                              cheaper_message(items, self.cfg.get("don_vi_copy", "nghin")))
        except Exception as ex:           # noqa: BLE001
            logging.info(f"notify: {ex}")

    def log(self, msg):
        with self.lock:
            self.n += 1
            self.logs.append((self.n, f"{datetime.now():%H:%M:%S}  {msg}"))
            self.logs = self.logs[-800:]
        logging.info(msg)

    def scan(self, sync_after=None):
        if self.running:
            return False
        self.running, self.stop_req = True, False
        self.prog = {"i": 0, "n": 0, "url": ""}
        cfg = dict(self.cfg)

        def work():
            try:
                self.log("=== Bắt đầu quét ===")
                sid, n, e = run_scan(self.db, cfg, log=self.log, stop_flag=lambda: self.stop_req,
                                     progress=lambda i, t, u: self.prog.update(i=i, n=t, url=u))
                self.last_msg = f"Đã quét {n} giá, {e} lỗi"
                if not self.stop_req:
                    self.notify_cheaper()
                do_sync = cfg.get("auto_sync_after_scan") if sync_after is None else sync_after
                if do_sync and cfg.get("sheet_webapp_url"):
                    ok, msg = sync(self.db, cfg, sid)
                    self.log(("Gửi Google Sheet: " if ok else "Gửi Google Sheet LỖI: ") + msg)
            except Exception as ex:           # noqa: BLE001
                self.log(f"LỖI: {ex}")
                self.last_msg = f"Lỗi: {ex}"
            finally:
                self.running = False
                self.schedule_next()

        threading.Thread(target=work, daemon=True).start()
        return True


def _row_out(r):
    return {k: r.get(k) for k in ("doi_thu", "model", "dung_luong", "mau", "gia", "gia_truoc",
                                  "gia_gan_nhat", "trang_thai", "thoi_gian", "url")}


class Api:
    def __init__(self, eng: Engine):
        self.e = eng

    # ---------------- trạng thái
    def info(self):
        return {"name": APP_NAME, "version": APP_VERSION, "is_win": IS_WIN,
                "parsers": [p.name for p in PARSERS], "dark": bool(self.e.cfg.get("dark"))}

    def state(self, since=0):
        e = self.e
        with e.lock:
            logs = [t for n, t in e.logs if n > since]
            last_n = e.n
        last = e.db.last_scan()
        rows = e.db.latest_table(e.cfg.get("thu_tu_model"))
        st = {"total": len(rows), "ok": 0, "out": 0, "up": 0, "down": 0}
        for r in rows:
            if r["trang_thai"] == "Còn hàng":
                st["ok"] += 1
            else:
                st["out"] += 1
            if r["gia"] and r["gia_truoc"] and r["gia"] != r["gia_truoc"]:
                st["up" if r["gia"] > r["gia_truoc"] else "down"] += 1
        e.last_ping = time.time()
        left = int(e.next_auto - time.time()) if e.next_auto else -1
        return {"running": e.running, "prog": e.prog, "logs": logs, "log_n": last_n, "last": last,
                "msg": e.last_msg, "stats": st,
                "auto": {"on": bool(e.cfg.get("auto_bat")), "phut": int(e.cfg.get("auto_phut") or 0),
                         "left": max(left, 0) if left >= 0 else -1}}

    def set_auto(self, on, phut):
        phut = max(1, min(1440, int(phut or 30)))
        self.e.cfg["auto_bat"] = bool(on)
        self.e.cfg["auto_phut"] = phut
        config_mod.save(self.e.cfg)
        self.e.schedule_next()
        self.e.log(f"Tự quét: {'BẬT – mỗi ' + str(phut) + ' phút' if on else 'TẮT'}")
        return True

    # ---------------- dữ liệu
    def groups(self, doi_thu=""):
        rows = self.e.db.latest_table(self.e.cfg.get("thu_tu_model"))
        order = self.e.db.shops()
        names = sorted({r["doi_thu"] for r in rows}, key=lambda x: order.index(x) if x in order else 99)
        gs = build_groups(rows, doi_thu or None)
        out = []
        for g in gs:
            out.append({"model": g["model"], "doi_thu": g["doi_thu"], "colors": g["colors"],
                        "caps": [{"cap": c["cap"], "cells": {m: _row_out(r) for m, r in c["cells"].items()}}
                                 for c in g["caps"]]})
        compare = []
        if not doi_thu and len(names) > 1:
            for m in build_compare(rows, order):
                compare.append({"model": m["model"], "caps": m["caps"],
                                "best": {k: list(v) if v else None for k, v in m["best"].items()},
                                "bcolors": m["bcolors"],
                                "best_c": {k: {c: list(v) if v else None for c, v in row.items()}
                                           for k, row in m["best_c"].items()},
                                "shops": [{"doi_thu": sh["doi_thu"], "colors": sh["colors"],
                                           "cells": {cap: {c: _row_out(r) for c, r in cs.items()}
                                                     for cap, cs in sh["cells"].items()}} for sh in m["shops"]]})
        return {"competitors": names, "groups": out, "compare": compare}

    def table(self):
        return [_row_out(r) for r in self.e.db.latest_table(self.e.cfg.get("thu_tu_model"))]

    def changes(self, days=7):
        return self.e.db.changes(int(days or 7))

    def history(self, doi_thu, model, cap, mau):
        return self.e.db.history(doi_thu, model, cap, mau)

    def errors(self):
        last = self.e.db.last_scan()
        return self.e.db.errors_of(last["id"]) if last else []

    # ---------------- quét
    def scan(self):
        return self.e.scan()

    def stop(self):
        self.e.stop_req = True
        self.e.log("Đang dừng sau trang hiện tại…")
        return True

    def sync_sheet(self):
        last = self.e.db.last_scan()
        ok, msg = sync(self.e.db, self.e.cfg, last["id"] if last else None)
        self.e.log(("Gửi Google Sheet: " if ok else "Gửi Google Sheet LỖI: ") + msg)
        return {"ok": ok, "msg": msg}

    # ---------------- copy
    def copy_groups(self, models=None, doi_thu="", unit=None, compare=False):
        unit = unit or self.e.cfg.get("don_vi_copy", "nghin")
        rows = self.e.db.latest_table(self.e.cfg.get("thu_tu_model"))
        if compare:
            ms = build_compare(rows, self.e.db.shops())
            if models:
                ms = [m for m in ms if m["model"] in models]
            alt = self.e.cfg.get("xen_ke_shop", True) is not False
            all_rows = []
            for k, m in enumerate(ms):
                if k:      # 1 hàng trống không viền giữa các nhóm
                    all_rows.append([{"text": "", "h": 16, "css": "border:none;background:none"}])
                all_rows.extend(compare_to_cells(m, unit, alt))
            html = table_to_html(all_rows)          # 1 bảng duy nhất -> Excel giữ độ rộng cột cho mọi nhóm
            text = table_to_text(all_rows)
            ok = set_clipboard(text, html) if IS_WIN else False
            return {"ok": ok, "text": text, "html": html, "n": len(ms)}
        gs = build_groups(rows, doi_thu or None)
        if models:
            gs = [g for g in gs if f"{g['doi_thu']}|{g['model']}" in models]
        show_dt = len({g["doi_thu"] for g in gs}) > 1
        all_rows = []
        for k, g in enumerate(gs):
            if k:
                all_rows.append([{"text": ""}])
            all_rows.extend(group_to_cells(g, unit, show_dt))
        text = table_to_text(all_rows)
        html = "".join(table_to_html(group_to_cells(g, unit, show_dt)) + "<br>" for g in gs)
        ok = set_clipboard(text, html) if IS_WIN else False
        return {"ok": ok, "text": text, "html": html, "n": len(gs)}

    def _exit_now(self):
        t = getattr(self.e, "tray", None)
        if t:                              # gỡ biểu tượng khay trước khi thoát (tránh biểu tượng "ma")
            try:
                t.stop()
                time.sleep(0.4)
            except Exception:              # noqa: BLE001
                pass
        os._exit(0)

    def copy_text(self, text):
        return {"ok": set_clipboard(text) if IS_WIN else False}

    def export_csv(self):
        d = data_path("Xuat")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, f"GiaDoiThu_{datetime.now():%Y%m%d_%H%M}.csv")
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Đối thủ", "Model", "Dung lượng", "Màu", "Giá", "Giá trước", "Trạng thái", "Cập nhật", "Link"])
            for r in self.e.db.latest_table(self.e.cfg.get("thu_tu_model")):
                w.writerow([r["doi_thu"], r["model"], r["dung_luong"], r["mau"], r["gia"] or r["gia_gan_nhat"] or "",
                            r["gia_truoc"] or "", r["trang_thai"], r["thoi_gian"], r["url"]])
        self.open_path(d)
        return path

    # ---------------- shop + link
    def shops(self):
        links = self.e.db.links()
        out = []
        for t in self.e.db.shops():
            ls = [l for l in links if l["doi_thu"] == t]
            chot = any(d in l["url"] for l in ls for d in locked_mod.locked_domains())
            out.append({"ten": t, "so_link": len(ls), "so_bat": sum(1 for l in ls if l["bat"]), "chot": chot})
        return out

    def add_shop(self, ten):
        return self.e.db.add_shop(ten)

    def rename_shop(self, old, new):
        self.e.db.rename_shop(old, new)
        return True

    def delete_shop(self, ten):
        self.e.db.delete_shop(ten)
        return True

    def move_shop(self, ten, step):
        self.e.db.move_shop(ten, int(step))
        return True

    def links(self, shop=""):
        out = []
        for l in self.e.db.links():
            if shop and l["doi_thu"] != shop:
                continue
            p = parser_for(l["url"])
            l["ho_tro"] = bool(p)
            l["bo_doc"] = p.name if p else ""
            out.append(l)
        return out

    # ---- cập nhật từ GitHub
    def update_check(self):
        try:
            self._upd = updater.check()
            return self._upd
        except Exception as e:            # noqa: BLE001
            return {"loi": str(e), "hien_tai": APP_VERSION, "trang": updater.PAGE}

    def update_start(self):
        if self.e.running:
            raise ValueError("Đang quét – chờ quét xong rồi cập nhật")
        info = getattr(self, "_upd", None) or updater.check()
        if not info.get("co_ban_moi"):
            raise ValueError("Đang dùng bản mới nhất")
        return updater.start(info, self.e.log, on_exit=self._exit_now, kill_pids=[getattr(self, 'ui_pid', None)])

    def update_status(self):
        return dict(updater.state)

    # ---- chốt cấu hình quét giá từng shop
    def _links_by_shop(self):
        by = {}
        for l in self.e.db.links():
            by.setdefault(l["doi_thu"], []).append(l["url"])
        return by

    def lock_status(self):
        return locked_mod.status(self.e.db.shops(), self._links_by_shop())

    def lock_save(self, shop):
        if self.e.running:
            raise ValueError("Đang quét – chờ quét xong rồi lưu cấu hình")
        r = locked_mod.save(shop, self._links_by_shop().get(shop, []), self.e.log)
        self.e.log(("🔒 Đã chốt cấu hình " if r["moi"] else "🔒 Đã lưu lại cấu hình ") + shop + " → " + r["thu_muc"])
        return r

    def lock_unlock(self, shop):
        if self.e.running:
            raise ValueError("Đang quét – chờ quét xong rồi bỏ chốt")
        d = locked_mod.unlock(shop)
        if d:
            self.e.log(f"🔓 Bỏ chốt cấu hình {shop} – thư mục cũ đổi tên thành {os.path.basename(d)}")
        return bool(d)

    def lock_use_builtin(self, shop):
        if self.e.running:
            raise ValueError("Đang quét – chờ quét xong")
        ok = locked_mod.use_builtin(shop, self._links_by_shop().get(shop, []))
        if ok:
            self.e.log(f"🔒 Dùng lại cấu hình tích hợp sẵn cho {shop}")
        return ok

    def lock_open_dir(self):
        d = locked_mod.base_dir()
        os.makedirs(d, exist_ok=True)
        return self.open_path(d)

    def add_links(self, text, shop=""):
        n = 0
        if shop:
            self.e.db.add_shop(shop)
        for line in str(text).replace(",", "\n").splitlines():
            u = line.strip()
            if u.startswith("http"):
                self.e.db.add_link(shop or competitor_name(u), u)
                n += 1
        return n

    def toggle_link(self, lid):
        l = next((x for x in self.e.db.links() if x["id"] == int(lid)), None)
        if l:
            self.e.db.update_link(l["id"], bat=0 if l["bat"] else 1)
        return True

    def delete_link(self, lid):
        self.e.db.delete_link(int(lid))
        return True

    # ---------------- cài đặt
    def settings(self):
        return self.e.cfg

    def save_settings(self, data):
        for k, v in (data or {}).items():
            if k in config_mod.DEFAULTS:
                self.e.cfg[k] = v
        config_mod.save(self.e.cfg)
        set_color_order(self.e.cfg.get("thu_tu_mau"), self.e.cfg.get("thu_tu_mau_model") or {})
        self.e.schedule_next()
        return self.e.cfg

    def gs_code(self):
        with open(resource("appsscript", "NhanGia.gs"), encoding="utf-8") as f:
            return f.read()

    def copy_gs_code(self):
        return self.copy_text(self.gs_code())

    # ---------------- lịch Windows
    def _exe_cmd(self):
        launcher = os.environ.get("QGI_EXE")              # đường dẫn QuetGiaIPhone.exe (launcher portable)
        if launcher and os.path.exists(launcher):
            return f'"{launcher}" --auto'
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}" --auto'
        return f'"{sys.executable}" "{os.path.join(app_dir(), "app.py")}" --auto'

    def task_create(self, t):
        datetime.strptime(t, "%H:%M")
        self.save_settings({"auto_time": t})
        if IS_MAC:
            return self._mac_task_create(t)
        if not IS_WIN:
            return {"ok": False, "msg": "Chỉ có trên Windows / macOS"}
        r = subprocess.run(["schtasks", "/Create", "/F", "/TN", TASK_NAME, "/SC", "DAILY", "/ST", t,
                            "/TR", self._exe_cmd()], capture_output=True, text=True, creationflags=NOWIN)
        return {"ok": r.returncode == 0, "msg": (r.stdout or r.stderr).strip()}

    def task_delete(self):
        if IS_MAC:
            subprocess.run(["launchctl", "unload", MAC_AGENT], capture_output=True)
            try:
                os.remove(MAC_AGENT)
            except OSError:
                pass
        if IS_WIN:
            subprocess.run(["schtasks", "/Delete", "/F", "/TN", TASK_NAME], capture_output=True, creationflags=NOWIN)
        return self.task_status()

    def _mac_task_create(self, t):
        """macOS: LaunchAgent chạy tool --auto mỗi ngày đúng giờ (máy đang bật / đăng nhập)."""
        import plistlib
        exe = os.environ.get("QGI_EXE")
        if not exe or not os.path.exists(exe):
            return {"ok": False, "msg": "Không tìm thấy QuetGiaIPhone.app"}
        h, m = (int(x) for x in t.split(":"))
        os.makedirs(os.path.dirname(MAC_AGENT), exist_ok=True)
        subprocess.run(["launchctl", "unload", MAC_AGENT], capture_output=True)
        with open(MAC_AGENT, "wb") as f:
            plistlib.dump({"Label": "vn.duyanh.quetgiaiphone", "ProgramArguments": [exe, "--auto"],
                           "StartCalendarInterval": {"Hour": h, "Minute": m}, "RunAtLoad": False}, f)
        r = subprocess.run(["launchctl", "load", MAC_AGENT], capture_output=True, text=True)
        return {"ok": r.returncode == 0, "msg": (r.stdout or r.stderr).strip()}

    def task_status(self):
        if IS_MAC:
            if os.path.exists(MAC_AGENT):
                return {"on": True, "text": f"Đang BẬT – quét mỗi ngày lúc {self.e.cfg.get('auto_time')}"}
            return {"on": False, "text": "Đang TẮT"}
        if not IS_WIN:
            return {"on": False, "text": "Lịch quét chỉ có trên Windows"}
        r = subprocess.run(["schtasks", "/Query", "/TN", TASK_NAME, "/FO", "LIST"], capture_output=True,
                           text=True, creationflags=NOWIN)
        if r.returncode != 0:
            return {"on": False, "text": "Đang TẮT"}
        nxt = [l.split(":", 1)[1].strip() for l in r.stdout.splitlines() if "Next Run" in l or "Lần chạy" in l]
        return {"on": True, "text": "Đang BẬT" + (f" – lần chạy tới: {nxt[0]}" if nxt else "")}

    # ---------------- khác
    def open_url(self, u):
        """Mở trang web bằng trình duyệt mặc định của máy."""
        u = str(u or "")
        if not u.startswith("http"):
            return False
        try:
            if IS_WIN:
                os.startfile(u)           # noqa: S606
            elif IS_MAC:
                subprocess.Popen(["open", u])
            else:
                webbrowser.open(u)
            return True
        except Exception:                 # noqa: BLE001
            return bool(webbrowser.open(u))

    def open_path(self, p=None):
        p = p or app_dir()
        if IS_WIN:
            os.startfile(p)               # noqa: S606
        elif IS_MAC:
            subprocess.Popen(["open", p])
        return True
