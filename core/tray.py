"""Biểu tượng khay hệ thống (góc phải thanh taskbar) + thông báo pop-up – Windows, chỉ dùng ctypes.
   - Thu nhỏ cửa sổ tool -> ẩn xuống khay; bấm biểu tượng để mở lại.
   - notify(): hiện thông báo góc phải màn hình (Windows 10/11 hiện dạng toast).
   macOS: notify() dùng thông báo của hệ thống (osascript)."""
import logging
import os
import subprocess
import sys
import threading

IS_WIN = os.name == "nt"
APP_TITLE = "Quét Giá iPhone"


def mac_notify(title, msg):
    def q(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'
    try:
        subprocess.Popen(["osascript", "-e", f"display notification {q(msg)} with title {q(title)} sound name \"Glass\""])
        return True
    except Exception:            # noqa: BLE001
        return False


if IS_WIN:
    import ctypes
    from ctypes import wintypes as W

    u32 = ctypes.WinDLL("user32", use_last_error=True)
    sh32 = ctypes.WinDLL("shell32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [("style", W.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int), ("hInstance", W.HINSTANCE), ("hIcon", W.HICON),
                    ("hCursor", W.HANDLE), ("hbrBackground", W.HANDLE), ("lpszMenuName", W.LPCWSTR),
                    ("lpszClassName", W.LPCWSTR)]

    class GUID(ctypes.Structure):
        _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT), ("uFlags", W.UINT),
                    ("uCallbackMessage", W.UINT), ("hIcon", W.HICON), ("szTip", W.WCHAR * 128),
                    ("dwState", W.DWORD), ("dwStateMask", W.DWORD), ("szInfo", W.WCHAR * 256),
                    ("uVersion", W.UINT), ("szInfoTitle", W.WCHAR * 64), ("dwInfoFlags", W.DWORD),
                    ("guidItem", GUID), ("hBalloonIcon", W.HICON)]

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    class MSG(ctypes.Structure):
        _fields_ = [("hwnd", W.HWND), ("message", W.UINT), ("wParam", W.WPARAM), ("lParam", W.LPARAM),
                    ("time", W.DWORD), ("pt", POINT)]

    u32.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    u32.DefWindowProcW.restype = LRESULT
    u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
    u32.CreateWindowExW.restype = W.HWND
    u32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    u32.RegisterClassW.restype = W.ATOM
    u32.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT]
    u32.LoadImageW.restype = W.HANDLE
    u32.LoadIconW.argtypes = [W.HINSTANCE, W.LPVOID]
    u32.LoadIconW.restype = W.HICON
    u32.CreatePopupMenu.restype = W.HMENU
    u32.AppendMenuW.argtypes = [W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR]
    u32.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.LPVOID]
    u32.TrackPopupMenu.restype = ctypes.c_int
    u32.DestroyMenu.argtypes = [W.HMENU]
    u32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    u32.SetForegroundWindow.argtypes = [W.HWND]
    u32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    u32.GetMessageW.argtypes = [ctypes.POINTER(MSG), W.HWND, W.UINT, W.UINT]
    u32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
    u32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
    u32.DispatchMessageW.restype = LRESULT
    u32.RegisterWindowMessageW.argtypes = [W.LPCWSTR]
    u32.RegisterWindowMessageW.restype = W.UINT
    u32.ShowWindow.argtypes = [W.HWND, ctypes.c_int]
    u32.IsWindow.argtypes = [W.HWND]
    u32.IsWindowVisible.argtypes = [W.HWND]
    u32.IsIconic.argtypes = [W.HWND]
    u32.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, ctypes.c_int]
    u32.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, ctypes.c_int]
    u32.DestroyWindow.argtypes = [W.HWND]
    u32.AllowSetForegroundWindow.argtypes = [W.DWORD]
    sh32.Shell_NotifyIconW.argtypes = [W.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    sh32.Shell_NotifyIconW.restype = W.BOOL
    sh32.ExtractIconW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT]
    sh32.ExtractIconW.restype = W.HICON
    k32.GetModuleHandleW.argtypes = [W.LPCWSTR]
    k32.GetModuleHandleW.restype = W.HMODULE

    NIM_ADD, NIM_MODIFY, NIM_DELETE, NIM_SETVERSION = 0, 1, 2, 4
    NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO, NIF_SHOWTIP = 1, 2, 4, 0x10, 0x80
    NIIF_INFO, NIIF_WARNING = 1, 2
    WM_APP = 0x8000
    WM_TRAY = WM_APP + 1
    WM_DO = WM_APP + 2
    WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP, WM_CONTEXTMENU = 0x0202, 0x0203, 0x0205, 0x007B
    NIN_SELECT, NIN_KEYSELECT, NIN_BALLOONUSERCLICK = 0x0400, 0x0401, 0x0405
    WM_COMMAND, WM_DESTROY, WM_CLOSE = 0x0111, 0x0002, 0x0010
    SW_HIDE, SW_SHOW, SW_RESTORE = 0, 5, 9

    def _text(fn, hwnd, n=256):
        buf = ctypes.create_unicode_buffer(n)
        fn(hwnd, buf, n)
        return buf.value

    def find_tool_windows():
        """Cửa sổ Edge/Chrome (chế độ app) đang hiện giao diện tool."""
        out = []

        @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        def cb(hwnd, _):
            try:
                if _text(u32.GetClassNameW, hwnd).startswith("Chrome_WidgetWin") and \
                        _text(u32.GetWindowTextW, hwnd).startswith(APP_TITLE):
                    out.append(hwnd)
            except Exception:    # noqa: BLE001
                pass
            return True
        u32.EnumWindows(cb, 0)
        return out

    class Tray:
        """menu: list (nhãn, hàm). on_click: bấm trái / bấm vào thông báo."""

        def __init__(self, icon_path=None, on_click=None, menu=None, tip=APP_TITLE):
            self.icon_path, self.on_click, self.menu, self.tip = icon_path, on_click, menu or [], tip
            self.hwnd = None
            self.ready = threading.Event()
            self._jobs = []
            self._added = False
            self._v4 = False
            self._taskbar_created = None

        # ---- luồng riêng chạy vòng thông điệp của cửa sổ ẩn
        def start(self):
            threading.Thread(target=self._run, daemon=True).start()
            self.ready.wait(5)
            return self

        def _icon(self):
            h = None
            for p in (self.icon_path, os.environ.get("QGI_EXE")):
                if p and os.path.exists(p):
                    if p.lower().endswith(".ico"):
                        sz = u32.GetSystemMetrics(49) or 16                    # SM_CXSMICON: cỡ icon khay
                        h = u32.LoadImageW(None, p, 1, sz, sz, 0x10)          # IMAGE_ICON, LR_LOADFROMFILE
                    else:
                        h = sh32.ExtractIconW(k32.GetModuleHandleW(None), p, 0)
                    if h and h not in (1,):
                        return h
            return u32.LoadIconW(None, ctypes.c_void_p(32512))               # IDI_APPLICATION

        def _nid(self):
            n = NOTIFYICONDATAW()
            n.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            n.hWnd, n.uID = self.hwnd, 1
            return n

        def _add(self):
            n = self._nid()
            n.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP
            n.uCallbackMessage = WM_TRAY
            n.hIcon = self.hicon
            n.szTip = self.tip[:127]
            self._added = bool(sh32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(n)))
            n.uVersion = 4
            self._v4 = bool(sh32.Shell_NotifyIconW(NIM_SETVERSION, ctypes.byref(n)))

        def _run(self):
            try:
                hinst = k32.GetModuleHandleW(None)
                self._proc = WNDPROC(self._wndproc)          # giữ tham chiếu, tránh bị thu gom
                wc = WNDCLASSW()
                wc.lpfnWndProc = self._proc
                wc.hInstance = hinst
                wc.lpszClassName = "QGI_Tray_%d" % os.getpid()
                u32.RegisterClassW(ctypes.byref(wc))
                self.hwnd = u32.CreateWindowExW(0, wc.lpszClassName, APP_TITLE, 0, 0, 0, 0, 0,
                                                None, None, hinst, None)
                self.hicon = self._icon()
                self._taskbar_created = u32.RegisterWindowMessageW("TaskbarCreated")
                self._add()
            except Exception as ex:      # noqa: BLE001
                logging.info(f"tray: {ex}")
                self.ready.set()
                return
            self.ready.set()
            msg = MSG()
            while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                u32.TranslateMessage(ctypes.byref(msg))
                u32.DispatchMessageW(ctypes.byref(msg))

        def _call(self, fn):
            threading.Thread(target=lambda: _safe(fn), daemon=True).start()

        def _wndproc(self, hwnd, msg, wp, lp):
            try:
                if msg == WM_TRAY:
                    ev = lp & 0xFFFF
                    # bản 4 (Win Vista+): bấm trái = NIN_SELECT, bấm phải = WM_CONTEXTMENU; bản cũ: chuột thường
                    clicks = (NIN_SELECT, NIN_KEYSELECT, NIN_BALLOONUSERCLICK) if self._v4 else \
                        (WM_LBUTTONUP, NIN_BALLOONUSERCLICK)
                    menus = (WM_CONTEXTMENU,) if self._v4 else (WM_RBUTTONUP,)
                    if ev in clicks:
                        if self.on_click:
                            self._call(self.on_click)
                    elif ev in menus:
                        self._popup()
                    return 0
                if msg == WM_COMMAND:
                    i = (wp & 0xFFFF) - 100
                    if 0 <= i < len(self.menu):
                        self._call(self.menu[i][1])
                    return 0
                if msg == WM_DO:
                    while self._jobs:
                        self._jobs.pop(0)()
                    return 0
                if msg == self._taskbar_created:        # Explorer khởi động lại -> thêm lại biểu tượng
                    self._add()
                    return 0
                if msg == WM_DESTROY:
                    u32.PostQuitMessage(0)
                    return 0
            except Exception as ex:      # noqa: BLE001
                logging.info(f"tray proc: {ex}")
            return u32.DefWindowProcW(hwnd, msg, wp, lp)

        def _popup(self):
            m = u32.CreatePopupMenu()
            for i, (label, _fn) in enumerate(self.menu):
                if label == "-":
                    u32.AppendMenuW(m, 0x800, 0, None)
                else:
                    u32.AppendMenuW(m, 0, 100 + i, label)
            pt = POINT()
            u32.GetCursorPos(ctypes.byref(pt))
            u32.SetForegroundWindow(self.hwnd)
            u32.TrackPopupMenu(m, 0x0008, pt.x, pt.y, 0, self.hwnd, None)   # TPM_RIGHTALIGN
            u32.PostMessageW(self.hwnd, 0, 0, 0)
            u32.DestroyMenu(m)

        def _post(self, fn):
            if not self.hwnd:
                return
            self._jobs.append(fn)
            u32.PostMessageW(self.hwnd, WM_DO, 0, 0)

        # ---- dùng từ luồng khác
        def notify(self, title, msg, warn=False):
            def do():
                n = self._nid()
                n.uFlags = NIF_INFO
                n.szInfoTitle = str(title)[:63]
                n.szInfo = str(msg)[:255]
                n.dwInfoFlags = NIIF_WARNING if warn else NIIF_INFO
                sh32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(n))
            self._post(do)
            return True

        def stop(self):
            def do():
                if self._added:
                    sh32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid()))
                    self._added = False
                u32.DestroyWindow(self.hwnd)
            self._post(do)

    def hide_window(hwnd):
        u32.ShowWindow(hwnd, SW_HIDE)

    def show_window(hwnd):
        u32.AllowSetForegroundWindow(-1 & 0xFFFFFFFF)
        u32.ShowWindow(hwnd, SW_SHOW)
        u32.ShowWindow(hwnd, SW_RESTORE)
        u32.SetForegroundWindow(hwnd)

    def is_minimized(hwnd):
        return bool(u32.IsWindowVisible(hwnd)) and bool(u32.IsIconic(hwnd))

    def is_window(hwnd):
        return bool(u32.IsWindow(hwnd))

    def close_window(hwnd):
        u32.PostMessageW(hwnd, WM_CLOSE, 0, 0)


def _safe(fn):
    try:
        fn()
    except Exception as ex:      # noqa: BLE001
        logging.info(f"tray action: {ex}")
