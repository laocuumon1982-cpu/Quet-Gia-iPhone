"""Quét Giá iPhone by Duy Anh – quét giá đối thủ theo dung lượng + màu, lưu SQLite, gửi Google Sheet.

Giao diện web mở trong cửa sổ riêng của Microsoft Edge (chế độ app, có sẵn trên Windows 10/11).
Chạy:  QuetGiaIPhone.exe            -> mở cửa sổ
       QuetGiaIPhone.exe --auto     -> quét + gửi Sheet rồi tự thoát (dùng cho lịch Windows)
       python app.py --serve        -> mở bằng trình duyệt (để thử)
"""
import json
import logging
import os
import secrets
import sys
import threading
import time
import webbrowser

from core import APP_NAME, APP_VERSION
from core.api import Api, Engine, resource
from core.paths import LOG_FILE

logging.basicConfig(filename=LOG_FILE, level=logging.INFO, encoding="utf-8", format="%(asctime)s %(message)s")


def page_html(token):
    with open(resource("web", "index.html"), encoding="utf-8") as f:
        html = f.read()
    with open(resource("web", "style.css"), encoding="utf-8") as f:
        css = f.read()
    with open(resource("web", "app.js"), encoding="utf-8") as f:
        js = f.read()
    html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>{css}</style>")
    html = html.replace('<script src="app.js"></script>',
                        f"<script>window.API_TOKEN={json.dumps(token)};</script><script>{js}</script>")
    return html


def start_http(api, port=0):
    """Server nội bộ 127.0.0.1 phục vụ giao diện + API (bắt buộc header X-Token ngẫu nhiên)."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    token = secrets.token_urlsafe(24)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype):
            b = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/alive":
                return self._send(200, b"QGI", "text/plain")
            if path == "/favicon.ico":
                ico = resource("icon.ico")
                return self._send(200, open(ico, "rb").read() if os.path.exists(ico) else b"", "image/x-icon")
            if path not in ("/", "/index.html"):
                return self._send(404, "not found", "text/plain")
            self._send(200, page_html(token), "text/html; charset=utf-8")

        def do_POST(self):
            if self.headers.get("X-Token") != token:
                return self._send(403, "forbidden", "text/plain")
            name = self.path.rsplit("/", 1)[-1]
            args = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"[]")
            fn = getattr(api, name, None)
            if name.startswith("_") or not callable(fn):
                return self._send(404, "{}", "application/json")
            try:
                res = fn(*args)
            except Exception as e:          # noqa: BLE001
                return self._send(200, json.dumps({"__err": str(e)}, ensure_ascii=False),
                                  "application/json; charset=utf-8")
            self._send(200, json.dumps(res, ensure_ascii=False, default=str), "application/json; charset=utf-8")

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


PORT = 38765          # cố định để mở lại đúng cửa sổ đang chạy (1 tool chỉ chạy 1 bản)


def find_edge():
    cands = []
    for env in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            cands.append(os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"))
    for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            cands.append(os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"))
    if sys.platform == "darwin":                     # macOS: Edge hoặc Chrome trong /Applications
        for base in ("/Applications", os.path.expanduser("~/Applications")):
            cands += [os.path.join(base, "Microsoft Edge.app", "Contents", "MacOS", "Microsoft Edge"),
                      os.path.join(base, "Google Chrome.app", "Contents", "MacOS", "Google Chrome")]
    return next((c for c in cands if os.path.exists(c)), None)


def _no_translate(prof):
    """Tắt hẳn gợi ý "Dịch trang" của Edge cho cửa sổ tool (ghi vào hồ sơ riêng của tool)."""
    try:
        d = os.path.join(prof, "Default")
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, "Preferences")
        data = {}
        if os.path.exists(f):
            with open(f, encoding="utf-8") as fh:
                data = json.load(fh)
        data.setdefault("translate", {})["enabled"] = False
        data.setdefault("translate_blocked_languages", [])
        for lang in ("vi", "en"):
            if lang not in data["translate_blocked_languages"]:
                data["translate_blocked_languages"].append(lang)
        data.setdefault("intl", {})["accept_languages"] = "vi,en"
        with open(f, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
    except Exception:            # noqa: BLE001
        pass
    try:      # đóng cửa sổ là Edge của tool tắt hẳn (không chạy nền) -> tool biết để thoát
        f = os.path.join(prof, "Local State")
        data = {}
        if os.path.exists(f):
            with open(f, encoding="utf-8") as fh:
                data = json.load(fh)
        data.setdefault("background_mode", {})["enabled"] = False
        data.setdefault("browser", {})["enable_spellchecking"] = False
        with open(f, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
    except Exception:            # noqa: BLE001
        pass


def open_window(url):
    """Mở giao diện trong cửa sổ riêng (Edge chế độ app – không thanh địa chỉ). Trả về tiến trình hoặc None."""
    import subprocess
    exe = find_edge()
    if not exe:
        webbrowser.open(url)
        return None
    from core.paths import data_path
    prof = data_path("ui_profile")
    _no_translate(prof)
    args = [exe, f"--app={url}", f"--user-data-dir={prof}", "--start-maximized",
            "--no-first-run", "--no-default-browser-check", "--lang=vi",
            "--disable-features=Translate,TranslateUI,msEdgeTranslate,msTranslateOnLoad,EdgeTranslate,"
            "IntensiveWakeUpThrottling,CalculateNativeWinOcclusion",
            # thu nhỏ / để lâu không bị Edge "ngủ" -> vẫn gửi ping đều, tool không tự tắt
            "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
            "--disable-backgrounding-occluded-windows"]
    try:
        return subprocess.Popen(args, creationflags=0x08000000 if os.name == "nt" else 0)
    except Exception:            # noqa: BLE001
        webbrowser.open(url)
        return None


def already_running():
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/alive", timeout=1.5) as r:
            return r.read() == b"QGI"
    except Exception:            # noqa: BLE001
        return False


def auto_mode():
    eng = Engine()
    logging.info("=== Quét tự động (lịch Windows) ===")
    tray = None
    if os.name == "nt":
        try:
            from core import tray as T
            tray = T.Tray(resource("icon.ico")).start()
            eng.notifier = tray.notify
        except Exception as ex:      # noqa: BLE001
            logging.info(f"tray: {ex}")
    elif sys.platform == "darwin":
        from core.tray import mac_notify
        eng.notifier = mac_notify
    eng.scan()
    time.sleep(1)
    while eng.running:
        time.sleep(1)
    if tray:
        time.sleep(15)              # để thông báo kịp hiện rồi mới gỡ biểu tượng
        tray.stop()
        time.sleep(0.5)


def setup_tray(eng, url, state):
    """Windows: biểu tượng khay + thu nhỏ cửa sổ là ẩn xuống khay. state: dict dùng chung với main()."""
    from core import tray as T

    def show():
        ws = [h for h in state.get("hidden", []) if T.is_window(h)] or T.find_tool_windows()
        if ws:
            for h in ws:
                T.show_window(h)
            state["hidden"] = []
        else:                                    # cửa sổ đã đóng -> mở lại
            p = open_window(url)
            if p:
                state["proc"] = p

    def scan_now():
        if not eng.running:
            eng.log("▶ Quét ngay (từ khay hệ thống)")
            eng.scan()

    def quit_tool():
        for h in set(state.get("hidden", []) + T.find_tool_windows()):
            T.close_window(h)
        state["quit"] = True

    tray = T.Tray(resource("icon.ico"), on_click=show,
                  menu=[("Mở Quét Giá iPhone", show), ("Quét ngay", scan_now), ("-", None), ("Thoát", quit_tool)],
                  tip="Quét Giá iPhone – bấm để mở").start()
    eng.notifier = tray.notify
    told = {"v": False}

    def watch():                                 # cửa sổ bị thu nhỏ -> ẩn xuống khay
        while not state.get("quit"):
            time.sleep(0.4)
            if not eng.cfg.get("khay_he_thong", True):
                continue
            try:
                for h in T.find_tool_windows():
                    if T.is_minimized(h):
                        T.hide_window(h)
                        state.setdefault("hidden", [])
                        if h not in state["hidden"]:
                            state["hidden"].append(h)
                        if not told["v"]:
                            told["v"] = True
                            tray.notify("Quét Giá iPhone vẫn đang chạy",
                                        "Tool đã ẩn xuống khay hệ thống. Bấm biểu tượng ở góc phải để mở lại.")
            except Exception as ex:      # noqa: BLE001
                logging.info(f"tray watch: {ex}")
    threading.Thread(target=watch, daemon=True).start()
    return tray


def main():
    if "--auto" in sys.argv:
        return auto_mode()
    if already_running():                       # đã mở rồi -> chỉ mở thêm cửa sổ
        open_window(f"http://127.0.0.1:{PORT}/")
        return
    eng = Engine()
    api = Api(eng)
    try:
        srv, url = start_http(api, PORT)
    except OSError:
        srv, url = start_http(api, 0)
    eng.start_auto_loop()
    if "--serve" in sys.argv:
        print("Mở:", url, flush=True)
        if "--nobrowser" not in sys.argv:
            webbrowser.open(url)
        while True:
            time.sleep(3600)
    proc = open_window(url)
    api.ui_pid = proc.pid if proc else None      # để trình cập nhật đóng cửa sổ cũ
    state, tray = {"proc": proc}, None
    if os.name == "nt":
        try:
            tray = setup_tray(eng, url, state)
            eng.tray = tray
        except Exception as ex:      # noqa: BLE001
            logging.info(f"tray: {ex}")
    elif sys.platform == "darwin":
        from core.tray import mac_notify
        eng.notifier = mac_notify
    # Tool chạy tới khi đóng cửa sổ: giao diện gửi "ping" mỗi 3 giây; mất ping 20 giây (và không đang quét) thì thoát.
    # Cửa sổ còn mở (tiến trình Edge riêng còn chạy) thì KHÔNG thoát, dù lâu không có ping
    # (cửa sổ thu nhỏ, máy ngủ qua đêm…). Chỉ khi không theo dõi được tiến trình Edge mới dựa vào ping.
    time.sleep(8)
    t_prev = time.monotonic()
    while True:
        time.sleep(2)
        now = time.monotonic()
        if now - t_prev > 30:                      # máy vừa ngủ / treo lâu -> tính lại từ đầu
            eng.last_ping = time.time()
        t_prev = now
        if state.get("quit"):
            break
        proc = state.get("proc", proc)
        if eng.running:
            continue
        idle = time.time() - eng.last_ping
        if proc is not None and proc.poll() is None and idle < 4 * 3600:
            continue                               # cửa sổ tool vẫn mở
        if idle > (20 if proc is not None else 600):
            break
    eng.stop_req = True
    if tray:
        tray.stop()
        time.sleep(0.5)
    srv.shutdown()


if __name__ == "__main__":
    main()
