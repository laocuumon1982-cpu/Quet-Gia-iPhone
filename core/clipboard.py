"""Copy bảng vào clipboard: kèm định dạng HTML (giữ chữ đỏ, in đậm khi dán vào Google Sheet/Excel)
và dạng chữ thường (tab) để dán vào mọi nơi."""
import ctypes
import os
import subprocess
import sys
import html as _html

IS_MAC = sys.platform == "darwin"


def _cf_html(fragment: str) -> bytes:
    head = ("Version:0.9\r\nStartHTML:{0:010d}\r\nEndHTML:{1:010d}\r\n"
            "StartFragment:{2:010d}\r\nEndFragment:{3:010d}\r\n")
    pre = "<html><head><meta charset=\"utf-8\"></head><body><!--StartFragment-->"
    post = "<!--EndFragment--></body></html>"
    dummy = head.format(0, 0, 0, 0)
    start_html = len(dummy.encode("utf-8"))
    start_frag = start_html + len(pre.encode("utf-8"))
    end_frag = start_frag + len(fragment.encode("utf-8"))
    end_html = end_frag + len(post.encode("utf-8"))
    return (head.format(start_html, end_html, start_frag, end_frag) + pre + fragment + post).encode("utf-8")


def set_clipboard(text: str, html_fragment: str = None, tk_root=None) -> bool:
    """Trên Windows: đặt cả CF_UNICODETEXT và HTML Format. Nơi khác: dùng Tk (chỉ chữ)."""
    if os.name == "nt":
        try:
            return _win_set(text, html_fragment)
        except Exception:
            pass
    if IS_MAC:
        try:
            return _mac_set(text, html_fragment)
        except Exception:
            pass
    if tk_root is not None:
        tk_root.clipboard_clear()
        tk_root.clipboard_append(text)
        return True
    return False


def _win_set(text, html_fragment):
    from ctypes import wintypes
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u32.SetClipboardData.restype = wintypes.HANDLE
    u32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    GMEM_MOVEABLE, CF_UNICODETEXT = 0x0002, 13

    def put(fmt, data: bytes):
        h = k32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        p = k32.GlobalLock(h)
        ctypes.memmove(p, data, len(data))
        k32.GlobalUnlock(h)
        u32.SetClipboardData(fmt, h)

    for _ in range(10):
        if u32.OpenClipboard(None):
            break
        import time
        time.sleep(0.05)
    else:
        raise OSError("Clipboard bận")
    try:
        u32.EmptyClipboard()
        put(CF_UNICODETEXT, (text + "\0").encode("utf-16-le"))
        if html_fragment:
            put(u32.RegisterClipboardFormatW("HTML Format"), _cf_html(html_fragment) + b"\0")
    finally:
        u32.CloseClipboard()
    return True


def table_to_html(rows):
    """rows: list các hàng, mỗi ô là dict {text, bold, red, bg, fg, span}."""
    out = ['<table style="border-collapse:collapse;font-family:Arial;font-size:10pt">']
    for row in rows:
        out.append("<tr>")
        for c in row:
            # mso-number-format '@' = ô dạng chữ: Excel giữ nguyên "61.990" (không hiểu thành số thập phân 61,99)
            st = ["border:1px solid #bfbfbf", "padding:2px 6px", "text-align:center", "mso-number-format:'\\@'"]
            if c.get("bold"):
                st.append("font-weight:bold")
            if c.get("red"):
                st.append("color:#ff0000")
            elif c.get("fg"):
                st.append(f"color:{c['fg']}")
            if c.get("bg"):
                st.append(f"background:{c['bg']}")
            span = f' colspan="{c["span"]}"' if c.get("span", 1) > 1 else ""
            out.append(f'<td{span} style="{";".join(st)}">{_html.escape(str(c.get("text", "")))}</td>')
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def table_to_text(rows):
    lines = []
    for row in rows:
        cells = []
        for c in row:
            cells.append(str(c.get("text", "")))
            cells.extend([""] * (c.get("span", 1) - 1))
        lines.append("\t".join(cells))
    return "\r\n".join(lines)


def _mac_set(text, html_fragment):
    """macOS: đặt cả chữ thường và HTML vào clipboard (AppleScript, dữ liệu dạng hex nên không lo ký tự đặc biệt)."""
    parts = []
    if html_fragment:
        doc = '<html><head><meta charset="utf-8"></head><body>' + html_fragment + "</body></html>"
        parts.append("«class HTML»:«data HTML" + doc.encode("utf-8").hex().upper() + "»")
    parts.append("«class utf8»:«data utf8" + text.encode("utf-8").hex().upper() + "»")
    script = "set the clipboard to {" + ", ".join(parts) + "}"
    r = subprocess.run(["osascript", "-e", script], capture_output=True, timeout=10)
    if r.returncode != 0:
        r = subprocess.run(["pbcopy"], input=text.encode("utf-8"), timeout=10)
    return r.returncode == 0
