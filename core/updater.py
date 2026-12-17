"""Cập nhật tool từ GitHub (Releases của repo laocuumon1982-cpu/Quet-Gia-iPhone).

- Kiểm tra: đọc danh sách bản phát hành, tìm file QuetGiaIPhone_vX.Y.Z.zip có số bản lớn nhất.
- Cập nhật: tải zip -> giải nén vào thư mục tạm -> tool tự thoát -> script PowerShell chép đè file chương trình
  (KHÔNG đụng data.db, config.json, backup, ui_profile, thư mục "Cấu hình") -> mở lại tool.
"""
import json
import os
import re
import subprocess
import tempfile
import threading
import time
import zipfile

from . import APP_VERSION
from .paths import app_dir, data_path

REPO = "laocuumon1982-cpu/Quet-Gia-iPhone"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=10"
PAGE = f"https://github.com/{REPO}/releases"
import sys
IS_MAC = sys.platform == "darwin"
# Windows: QuetGiaIPhone_vX.Y.Z.zip   –   macOS: QuetGiaIPhone_mac_vX.Y.Z.zip
ASSET_RE = re.compile(r"QuetGiaIPhone_mac_v(\d+(?:\.\d+)+)\.zip$" if IS_MAC else r"QuetGiaIPhone_v(\d+(?:\.\d+)+)\.zip$", re.I)
KEEP = ("data.db", "config.json", "quetgia.log")          # không bao giờ chép đè

state = {"buoc": "", "pct": 0, "loi": "", "xong": False}


def _ver(s):
    return tuple(int(x) for x in re.findall(r"\d+", s or "0"))


def _http():
    try:
        from curl_cffi import requests as r          # noqa: PLC0415
        return r, {"impersonate": "chrome"}
    except Exception:                                  # noqa: BLE001
        import requests as r                           # noqa: PLC0415
        return r, {}


def check(timeout=20):
    r, kw = _http()
    resp = r.get(API, headers={"Accept": "application/vnd.github+json", "User-Agent": "QuetGiaIPhone"},
                 timeout=timeout, **kw)
    if resp.status_code != 200:
        raise RuntimeError(f"GitHub trả về HTTP {resp.status_code}")
    best = None
    for rel in resp.json():
        if rel.get("draft"):
            continue
        for a in rel.get("assets", []):
            m = ASSET_RE.search(a.get("name", ""))
            if m and (best is None or _ver(m.group(1)) > _ver(best["moi"])):
                best = {"moi": m.group(1), "url": a["browser_download_url"], "size": a.get("size", 0),
                        "ngay": (a.get("updated_at") or rel.get("published_at") or "")[:10], "ten": a["name"]}
    out = {"hien_tai": APP_VERSION, "trang": PAGE, "co_ban_moi": False}
    if best:
        out.update(best)
        out["co_ban_moi"] = _ver(best["moi"]) > _ver(APP_VERSION)
    return out


def start(info, log=print, on_exit=None, kill_pids=None):
    """Tải + cài trong luồng nền. on_exit(): hàm thoát tool (gọi khi script cập nhật đã chạy)."""
    if state["buoc"] and not state["xong"] and not state["loi"]:
        return False
    state.update(buoc="Đang tải…", pct=0, loi="", xong=False)
    threading.Thread(target=_run, args=(info, log, on_exit, kill_pids), daemon=True).start()
    return True


def _run(info, log, on_exit, kill_pids=None):
    try:
        tmp = tempfile.mkdtemp(prefix="qgi_update_")
        zpath = os.path.join(tmp, info.get("ten") or "update.zip")
        r, kw = _http()
        log(f"⬇ Tải bản {info['moi']} từ GitHub…")
        resp = r.get(info["url"], stream=True, timeout=60, allow_redirects=True,
                     headers={"User-Agent": "QuetGiaIPhone"}, **kw)
        if resp.status_code != 200:
            raise RuntimeError(f"Tải lỗi HTTP {resp.status_code}")
        total = int(resp.headers.get("content-length") or info.get("size") or 0)
        got = 0
        with open(zpath, "wb") as f:
            for chunk in resp.iter_content(chunk_size=256 * 1024):
                if chunk:
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        state["pct"] = min(99, int(got * 100 / total))
        state.update(buoc="Đang giải nén…", pct=100)
        if IS_MAC:
            _mac_install(tmp, zpath, info, log)
            state["xong"] = True
            time.sleep(1.5)
            if on_exit:
                on_exit()
            return
        src_root = os.path.join(tmp, "new")
        with zipfile.ZipFile(zpath) as z:
            z.extractall(src_root)
        src = src_root
        for _ in range(2):           # zip có thư mục gốc QuetGiaIPhone/
            if os.path.isfile(os.path.join(src, "QuetGiaIPhone.exe")):
                break
            subs = [d for d in os.listdir(src) if os.path.isdir(os.path.join(src, d))]
            if len(subs) != 1:
                break
            src = os.path.join(src, subs[0])
        if not os.path.isfile(os.path.join(src, "QuetGiaIPhone.exe")):
            raise RuntimeError("File tải về không đúng (không thấy QuetGiaIPhone.exe)")
        for k in KEEP:
            p = os.path.join(src, k)
            if os.path.exists(p):
                os.remove(p)
        if os.name != "nt":
            raise RuntimeError("Chỉ cập nhật tự động trên Windows")
        # Trình cài chạy bằng Python của bản MỚI (không dùng PowerShell – hay bị phần mềm diệt virus chặn)
        py = os.path.join(src, "runtime", "pythonw.exe")
        helper = os.path.join(src, "runtime", "app", "core", "update_helper.py")
        if not (os.path.isfile(py) and os.path.isfile(helper)):
            raise RuntimeError("Bản tải về thiếu trình cài (runtime/pythonw.exe hoặc update_helper.py)")
        args = os.path.join(tmp, "capnhat.json")
        with open(args, "w", encoding="utf-8") as f:
            json.dump({"src": src, "dst": app_dir(), "pid": os.getpid(), "tmp": tmp, "ver": info.get("moi"),
                       "kill": [p for p in (kill_pids or []) if p]}, f, ensure_ascii=False)
        state["buoc"] = "Đang cài – tool sẽ tự mở lại…"
        log(f"♻ Cài bản {info['moi']} – tool tự đóng rồi mở lại (nhật ký: capnhat.log)")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "QGI_"))}
        cmd = [py, helper, args]
        mlog = os.path.join(app_dir(), "capnhat.log")
        with open(mlog, "w", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} Tool v{APP_VERSION} gọi trình cài bản {info.get('moi')}: {cmd}\n")
        try:      # DETACHED | NEW_PROCESS_GROUP | BREAKAWAY_FROM_JOB
            proc = subprocess.Popen(cmd, cwd=tmp, env=env, creationflags=0x00000008 | 0x00000200 | 0x01000000,
                                    close_fds=True)
        except OSError:
            proc = subprocess.Popen(cmd, cwd=tmp, env=env, creationflags=0x00000008 | 0x00000200, close_fds=True)
        time.sleep(2)
        if proc.poll() is not None:          # trình cài thoát ngay = bị chặn / lỗi -> KHÔNG tắt tool
            raise RuntimeError(f"Trình cài không chạy được (mã {proc.returncode}). Có thể phần mềm diệt virus "
                               "đã chặn – hãy tải zip trên GitHub và giải nén đè thủ công.")
        state["xong"] = True
        time.sleep(1.5)                 # để giao diện kịp nhận trạng thái
        if on_exit:
            on_exit()
    except Exception as e:              # noqa: BLE001
        state["loi"] = str(e)
        log(f"! Cập nhật lỗi: {e}")


def _mac_install(tmp, zpath, info, log):
    """macOS: giải nén bằng ditto (giữ quyền chạy, symlink), script bash chờ tool tắt -> thay QuetGiaIPhone.app -> mở lại."""
    exe = os.environ.get("QGI_EXE", "")                      # …/QuetGiaIPhone.app/Contents/MacOS/QuetGiaIPhone
    app = os.path.abspath(os.path.join(os.path.dirname(exe), "..", ".."))
    if not app.endswith(".app") or not os.path.isdir(app):
        raise RuntimeError("Không xác định được vị trí QuetGiaIPhone.app")
    if "/AppTranslocation/" in app:
        raise RuntimeError("Tool đang chạy từ vị trí tạm của macOS – hãy kéo QuetGiaIPhone.app vào thư mục "
                           "Applications rồi mở lại, sau đó mới cập nhật")
    new_root = os.path.join(tmp, "new")
    os.makedirs(new_root, exist_ok=True)
    r = subprocess.run(["ditto", "-x", "-k", zpath, new_root], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("Giải nén lỗi: " + (r.stderr or "").strip())
    new_app = None
    for root, dirs, _ in os.walk(new_root):
        for d in dirs:
            if d.endswith(".app"):
                new_app = os.path.join(root, d)
                break
        if new_app:
            break
    if not new_app:
        raise RuntimeError("File tải về không có QuetGiaIPhone.app")
    logf = os.path.join(data_path("capnhat.log"))
    sh = os.path.join(tmp, "capnhat.sh")
    q = lambda x: "'" + x.replace("'", "'\\''") + "'"
    with open(sh, "w", encoding="utf-8") as f:
        f.write("#!/bin/bash\n"
                f"exec >>{q(logf)} 2>&1\n"
                f"echo \"$(date) cập nhật lên {info.get('moi')}\"\n"
                f"for i in $(seq 1 60); do kill -0 {os.getpid()} 2>/dev/null || break; sleep 0.5; done\n"
                f"kill -9 {os.getpid()} 2>/dev/null\n"
                f"pkill -f {q(data_path('ui_profile'))} 2>/dev/null\n"
                "sleep 1\n"
                f"rm -rf {q(app + '.old')}\n"
                f"mv {q(app)} {q(app + '.old')} && mv {q(new_app)} {q(app)} || mv {q(app + '.old')} {q(app)}\n"
                f"xattr -dr com.apple.quarantine {q(app)} 2>/dev/null\n"
                f"rm -rf {q(app + '.old')}\n"
                f"echo 'mở lại'; open {q(app)}\n"
                f"sleep 3; rm -rf {q(tmp)}\n")
    os.chmod(sh, 0o755)
    log(f"♻ Cài bản {info['moi']} – tool tự đóng rồi mở lại")
    subprocess.Popen(["/bin/bash", sh], start_new_session=True, close_fds=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
