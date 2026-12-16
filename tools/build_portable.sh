#!/usr/bin/env bash
# Đóng gói bản portable cho Windows từ Linux (không cần máy Windows):
#   runtime Python 3.12 win-64 (conda-forge) + thư viện win_amd64 (PyPI) + mã nguồn + QuetGiaIPhone.exe (mingw)
# Cần: micromamba, pip, x86_64-w64-mingw32-gcc/windres, python3 + Pillow
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${WORK:-/tmp/qgi_build}"
MM="${MM:-micromamba}"
VER="$(python3 -c "import re;print(re.search(r'\"(.+)\"', open('$ROOT/core/__init__.py').read().split('APP_VERSION')[1]).group(1))")"
OUT="$WORK/QuetGiaIPhone"
rm -rf "$WORK" && mkdir -p "$OUT"

echo "== Python Windows"
"$MM" create -y -q -p "$WORK/py" --platform win-64 -c conda-forge python=3.12 >/dev/null
RT="$OUT/runtime"
cp -r "$WORK/py" "$RT"

echo "== Gọn runtime"
cd "$RT"
rm -rf lib conda-meta include Tools Scripts libs etc share Library/include Library/lib Library/share Library/mingw-w64 \
       Lib/test Lib/idlelib Lib/tkinter Lib/turtledemo Lib/ensurepip Lib/lib2to3 Lib/venv Lib/pydoc_data \
       DLLs/_test*.pyd DLLs/_tkinter.pyd DLLs/xxlimited*.pyd DLLs/_ctypes_test.pyd Lib/site-packages/*
find . -name "__pycache__" -type d -prune -exec rm -rf {} +
find . \( -name "*.pdb" -o -name "*.lib" -o -name "*.a" \) -delete
rm -f Library/bin/{tcl86t,tk86t}.dll Library/bin/*.exe Library/bin/*.pl
# DLL phụ thuộc đặt cạnh .pyd để Windows tìm thấy chắc chắn
mv -f Library/bin/*.dll DLLs/ 2>/dev/null || true
rm -rf Library

echo "== Thư viện win_amd64"
mkdir -p "$WORK/whl"
pip download -q --platform win_amd64 --python-version 3.12 --implementation cp --only-binary=:all: \
    -d "$WORK/whl" -r "$ROOT/requirements.txt"
for w in "$WORK"/whl/*.whl; do python3 -m zipfile -e "$w" "$RT/Lib/site-packages/"; done
rm -rf "$RT"/Lib/site-packages/*.dist-info/RECORD
cat > "$RT/Lib/site-packages/sitecustomize.py" <<'PY'
# Thêm thư mục DLL của runtime portable (an toàn khi chạy ở bất kỳ đâu)
import os, sys
for d in ("Library\\bin", "DLLs", ""):
    p = os.path.join(sys.prefix, d)
    if os.path.isdir(p):
        try:
            os.add_dll_directory(p)
        except Exception:
            pass
PY

echo "== Mã nguồn"
mkdir -p "$RT/app"
cp -r "$ROOT/app.py" "$ROOT/core" "$ROOT/web" "$ROOT/appsscript" "$ROOT/cauhinh_tich_hop" "$RT/app/"
cp "$ROOT/launcher/icon.ico" "$RT/app/icon.ico"
find "$RT/app" -name "__pycache__" -type d -prune -exec rm -rf {} +

echo "== QuetGiaIPhone.exe"
cd "$ROOT/launcher"
x86_64-w64-mingw32-windres launcher.rc -O coff -o "$WORK/res.o"
x86_64-w64-mingw32-gcc -O2 -municode -mwindows -static -o "$OUT/QuetGiaIPhone.exe" launcher.c "$WORK/res.o"
x86_64-w64-mingw32-strip "$OUT/QuetGiaIPhone.exe"
cp "$ROOT/appsscript/NhanGia.gs" "$OUT/NhanGia_AppsScript.gs"
cp "$ROOT/HUONG_DAN.txt" "$OUT/HUONG_DAN.txt"

echo "== Zip"
cd "$WORK" && rm -f "QuetGiaIPhone_v$VER.zip"
zip -q -r -9 "QuetGiaIPhone_v$VER.zip" QuetGiaIPhone
du -sh "$OUT" "QuetGiaIPhone_v$VER.zip"
echo "$WORK/QuetGiaIPhone_v$VER.zip"
