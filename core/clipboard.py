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
    """rows: list các hàng, mỗi ô là dict {text, bold, red, bg, fg, span, rowspan, align, size, w, h, css}.
    Excel / Google Sheet giữ màu nền, màu chữ, đậm, viền, gộp ô; Excel giữ cả độ rộng cột + chiều cao hàng."""
    # độ rộng cột: lấy theo ô đầu tiên có "w" ở mỗi cột
    widths = {}
    pending = {}                       # cột bị rowspan chiếm ở các hàng sau
    for ri, row in enumerate(rows):
        col = 0
        for c in row:
            while pending.get((ri, col)):
                col += 1
            span = c.get("span", 1)
            if c.get("w") and span == 1 and col not in widths:
                widths[col] = c["w"]
            for k in range(1, c.get("rowspan", 1)):
                for x in range(span):
                    pending[(ri + k, col + x)] = True
            col += span
    out = ['<table style="border-collapse:collapse;font-family:Arial;font-size:10pt">']
    if widths:
        ncol = max(widths) + 1
        out.append("".join(f'<col width="{widths.get(k, 105)}" style="width:{widths.get(k, 105)}px">' for k in range(ncol)))
    for row in rows:
        h = max((c.get("h", 0) for c in row), default=0)
        out.append(f'<tr style="height:{h}px">' if h else "<tr>")
        for c in row:
            # mso-number-format '@' = ô dạng chữ: Excel giữ nguyên "61.990" (không hiểu thành số thập phân 61,99)
            st = ["border:1px solid #c7ccd4", "padding:2px 6px", "text-align:" + c.get("align", "center"),
                  "vertical-align:middle", "mso-number-format:'\\@'", "white-space:nowrap"]
            if c.get("bold"):
                st.append("font-weight:bold")
            if c.get("red"):
                st.append("color:#e0262a")
            elif c.get("fg"):
                st.append(f"color:{c['fg']}")
            if c.get("bg"):
                st.append(f"background:{c['bg']}")
            if c.get("size"):
                st.append(f"font-size:{c['size']}pt")
            if c.get("w"):
                st.append(f"width:{c['w']}px")
            if c.get("wrap"):
                st.append("white-space:normal")
            if c.get("css"):
                st.append(c["css"])
            attr = f' colspan="{c["span"]}"' if c.get("span", 1) > 1 else ""
            attr += f' rowspan="{c["rowspan"]}"' if c.get("rowspan", 1) > 1 else ""
            if c.get("bg"):
                attr += f' bgcolor="{c["bg"]}"'
            out.append(f'<td{attr} style="{";".join(st)}">{c["html"] if c.get("html") else _html.escape(str(c.get("text", "")))}</td>')
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def table_to_text(rows):
    """Văn bản tab – tính cả ô gộp ngang (span) và gộp dọc (rowspan) để cột không bị lệch."""
    lines, pending = [], {}
    for ri, row in enumerate(rows):
        cells, col = [], 0
        for c in row:
            while pending.pop((ri, col), False):
                cells.append("")
                col += 1
            span = c.get("span", 1)
            cells.append(str(c.get("text", "")))
            cells.extend([""] * (span - 1))
            for k in range(1, c.get("rowspan", 1)):
                for x in range(span):
                    pending[(ri + k, col + x)] = True
            col += span
        while pending.pop((ri, col), False):
            cells.append("")
            col += 1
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
