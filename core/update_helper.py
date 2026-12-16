"""Trình cài bản mới – chạy bằng Python của BẢN MỚI (trong thư mục tạm), không dùng PowerShell/cmd.

    pythonw.exe update_helper.py <file_tham_so.json>

1. Chờ tool cũ thoát (tối đa ~30 giây, quá thì taskkill).
2. Chép đè toàn bộ file bản mới vào thư mục tool (thử lại nhiều lần nếu file đang bị khoá),
   KHÔNG chép data.db, config.json, quetgia.log; không đụng thư mục Cấu hình, backup, ui_profile.
3. Mở lại tool, ghi nhật ký vào capnhat.log cạnh exe.
"""
import json
import os
import shutil
import subprocess
import sys
import time

KEEP = {"data.db", "config.json", "quetgia.log", "capnhat.log"}
NOWIN = 0x08000000


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        a = json.load(f)
    src, dst, pid, tmp = a["src"], a["dst"], int(a["pid"]), a["tmp"]
    logf = open(os.path.join(dst, "capnhat.log"), "w", encoding="utf-8")

    def log(*m):
        logf.write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in m) + "\n")
        logf.flush()

    log("Cập nhật lên bản", a.get("ver"), "| từ", src, "| vào", dst)

    def alive(p):
        try:
            out = subprocess.run(["tasklist", "/FI", f"PID eq {p}", "/NH"], capture_output=True, text=True,
                                 creationflags=NOWIN).stdout
            return str(p) in out
        except Exception:                   # noqa: BLE001
            return False

    for _ in range(60):
        if not alive(pid):
            break
        time.sleep(0.5)
    else:
        log("Tool cũ chưa thoát -> taskkill")
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, creationflags=NOWIN)
        time.sleep(1)
    for p in a.get("kill", []):              # cửa sổ giao diện cũ, nếu còn
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p)], capture_output=True, creationflags=NOWIN)
    time.sleep(1)

    n_ok, bad = 0, []
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        tdir = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(tdir, exist_ok=True)
        for fn in files:
            if rel == "." and fn.lower() in KEEP:
                continue
            s, d = os.path.join(root, fn), os.path.join(tdir, fn)
            for k in range(20):
                try:
                    shutil.copy2(s, d)
                    n_ok += 1
                    break
                except Exception as e:      # noqa: BLE001
                    if k == 19:
                        bad.append(f"{d}: {e}")
                    time.sleep(0.5)
    log(f"Đã chép {n_ok} file, lỗi {len(bad)}")
    for b in bad[:30]:
        log("  lỗi:", b)

    exe = os.path.join(dst, "QuetGiaIPhone.exe")
    try:
        os.startfile(exe)                    # noqa: S606 – giống bấm đúp
        log("Đã mở lại tool:", exe)
    except Exception as e:                   # noqa: BLE001
        log("os.startfile lỗi:", e)
        try:
            subprocess.Popen([exe], cwd=dst, creationflags=0x00000008)
            log("Đã mở lại tool (Popen)")
        except Exception as e2:              # noqa: BLE001
            log("Không mở lại được:", e2)
    logf.close()
    time.sleep(3)
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
