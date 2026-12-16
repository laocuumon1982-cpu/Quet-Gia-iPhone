"""Cập nhật tool từ GitHub (Releases của repo laocuumon1982-cpu/Quet-Gia-iPhone).

- Kiểm tra: đọc danh sách bản phát hành, tìm file QuetGiaIPhone_vX.Y.Z.zip có số bản lớn nhất.
- Cập nhật: tải zip -> giải nén vào thư mục tạm -> tool tự thoát -> script PowerShell chép đè file chương trình
  (KHÔNG đụng data.db, config.json, backup, ui_profile, thư mục "Cấu hình") -> mở lại tool.
"""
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
ASSET_RE = re.compile(r"QuetGiaIPhone_v(\d+(?:\.\d+)+)\.zip$", re.I)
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


def start(info, log=print, on_exit=None):
    """Tải + cài trong luồng nền. on_exit(): hàm thoát tool (gọi khi script cập nhật đã chạy)."""
    if state["buoc"] and not state["xong"] and not state["loi"]:
        return False
    state.update(buoc="Đang tải…", pct=0, loi="", xong=False)
    threading.Thread(target=_run, args=(info, log, on_exit), daemon=True).start()
    return True


def _run(info, log, on_exit):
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
        ps1 = _write_script(tmp, src)
        state["buoc"] = "Đang cài – tool sẽ tự mở lại…"
        log(f"♻ Cài bản {info['moi']} – tool tự đóng rồi mở lại")
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", ps1]
        try:      # DETACHED | NEW_PROCESS_GROUP | BREAKAWAY_FROM_JOB: script sống tiếp khi tool tự thoát
            subprocess.Popen(cmd, creationflags=0x00000008 | 0x00000200 | 0x01000000, close_fds=True)
        except OSError:
            subprocess.Popen(cmd, creationflags=0x00000008 | 0x00000200, close_fds=True)
        state["xong"] = True
        time.sleep(1.5)                 # để giao diện kịp nhận trạng thái
        if on_exit:
            on_exit()
    except Exception as e:              # noqa: BLE001
        state["loi"] = str(e)
        log(f"! Cập nhật lỗi: {e}")


def _q(s):
    return "'" + s.replace("'", "''") + "'"


def _write_script(tmp, src):
    dst = app_dir()
    prof = data_path("ui_profile")
    exe = os.path.join(dst, "QuetGiaIPhone.exe")
    lines = [
        f"$pidOld = {os.getpid()}",
        f"$src = {_q(src)}",
        f"$dst = {_q(dst)}",
        f"$prof = {_q(prof)}",
        f"$exe = {_q(exe)}",
        f"$tmp = {_q(tmp)}",
        "Start-Transcript -Path (Join-Path $dst 'capnhat.log') -Force | Out-Null",
        "Write-Output ('Cap nhat ' + (Get-Date))",
        "for ($i = 0; $i -lt 60; $i++) { if (-not (Get-Process -Id $pidOld -ErrorAction SilentlyContinue)) { break }; Start-Sleep -Milliseconds 500 }",
        "Stop-Process -Id $pidOld -Force -ErrorAction SilentlyContinue",
        # đóng cửa sổ giao diện cũ (Edge chạy với hồ sơ riêng ui_profile của tool)
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($prof) } | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }",
        # tắt mọi tiến trình còn chạy từ thư mục tool (vd node.exe của Playwright) để chép đè được
        "Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith($dst, [StringComparison]::OrdinalIgnoreCase) } | "
        "Stop-Process -Force -ErrorAction SilentlyContinue",
        "Start-Sleep -Milliseconds 800",
        "robocopy $src $dst /E /R:5 /W:1 /NFL /NDL /NJH /NJS /NP /XF data.db config.json quetgia.log | Out-Null",
        "Write-Output ('robocopy xong, ma ' + $LASTEXITCODE)",
        # mở lại tool: thử qua Explorer trước (tách hẳn khỏi tiến trình cũ), không thấy chạy thì mở trực tiếp
        "function Running { @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and "
        "$_.Path.StartsWith((Join-Path $dst 'runtime'), [StringComparison]::OrdinalIgnoreCase) }).Count -gt 0 }",
        "$ok = $false",
        "foreach ($how in 'explorer', 'direct', 'cmd') {",
        "  Write-Output ('Mo lai tool: ' + $how)",
        "  try {",
        "    if ($how -eq 'explorer') { Start-Process -FilePath 'explorer.exe' -ArgumentList ('\"' + $exe + '\"') }",
        "    elseif ($how -eq 'direct') { Start-Process -FilePath $exe -WorkingDirectory $dst }",
        "    else { Start-Process -FilePath 'cmd.exe' -ArgumentList ('/c start \"\" \"' + $exe + '\"') -WorkingDirectory $dst -WindowStyle Hidden }",
        "  } catch { Write-Output $_ }",
        "  for ($i = 0; $i -lt 20; $i++) { Start-Sleep -Milliseconds 500; if (Running) { $ok = $true; break } }",
        "  if ($ok) { break }",
        "}",
        "Write-Output ('Tool da chay lai: ' + $ok)",
        "Stop-Transcript | Out-Null",
        "Start-Sleep -Seconds 2",
        "Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue",
    ]
    p = os.path.join(tmp, "capnhat.ps1")
    with open(p, "w", encoding="utf-8-sig") as f:      # có BOM để PowerShell 5 đọc đúng tiếng Việt
        f.write("\r\n".join(lines) + "\r\n")
    return p
