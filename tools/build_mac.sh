#!/usr/bin/env bash
# Đóng gói bản macOS (Intel x86_64) từ Linux: QuetGiaIPhone.app
#   Contents/MacOS/QuetGiaIPhone (script khởi động) + Resources/runtime (Python 3.12 osx-64 conda-forge
#   + thư viện macOS từ PyPI) + mã nguồn. Dữ liệu người dùng: ~/Library/Application Support/QuetGiaIPhone
# Cần: micromamba, pip, python3 + Pillow, zip
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${WORK_MAC:-/tmp/qgi_mac}"
MM="${MM:-micromamba}"
VER="$(python3 -c "import re;print(re.search(r'\"(.+)\"', open('$ROOT/core/__init__.py').read().split('APP_VERSION')[1]).group(1))")"
APP="$WORK/QuetGiaIPhone.app"
rm -rf "$WORK" && mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

echo "== Python macOS (x86_64)"
"$MM" create -y -q -p "$WORK/py" --platform osx-64 -c conda-forge python=3.12 >/dev/null
RT="$APP/Contents/Resources/runtime"
cp -a "$WORK/py" "$RT"
PYV=python3.12
SP="$RT/lib/$PYV/site-packages"

echo "== Gọn runtime"
cd "$RT"
rm -rf conda-meta include share man \
       lib/$PYV/test lib/$PYV/idlelib lib/$PYV/tkinter lib/$PYV/turtledemo lib/$PYV/ensurepip \
       lib/$PYV/lib2to3 lib/$PYV/pydoc_data lib/$PYV/config-3.12-darwin \
       lib/tcl8* lib/tk8* lib/itcl* lib/tdbc* lib/thread* lib/sqlite3.* lib/pkgconfig \
       lib/$PYV/lib-dynload/_tkinter*.so lib/$PYV/lib-dynload/_test*.so lib/$PYV/lib-dynload/xxlimited*.so
rm -f lib/libtcl* lib/libtk* lib/*.a bin/{2to3*,idle3*,pydoc*,tclsh*,wish*,openssl,sqlite3,xz*,lz*,unxz,bz*,c_rehash} 2>/dev/null || true
rm -rf "$SP"/*
find . -name "__pycache__" -type d -prune -exec rm -rf {} +

echo "== Thư viện macOS x86_64"
mkdir -p "$WORK/whl"
pip download -q --python-version 3.12 --implementation cp --only-binary=:all: \
    --platform macosx_10_9_x86_64 --platform macosx_10_13_x86_64 --platform macosx_11_0_x86_64 \
    --platform macosx_10_9_universal2 --platform macosx_11_0_universal2 --platform macosx_12_0_x86_64 \
    -d "$WORK/whl" -r "$ROOT/requirements.txt"
ls "$WORK/whl"
for w in "$WORK"/whl/*.whl; do python3 -m zipfile -e "$w" "$SP/"; done
rm -rf "$SP"/*.dist-info/RECORD
# zipfile không giữ quyền chạy -> đặt lại cho file nhị phân của Playwright (node)
find "$SP/playwright/driver" -type f \( -name node -o -name "*.sh" \) -exec chmod 755 {} + 2>/dev/null || true
find "$SP" -name "*.so" -exec chmod 755 {} +

echo "== Mã nguồn"
mkdir -p "$RT/app"
cp -r "$ROOT/app.py" "$ROOT/core" "$ROOT/web" "$ROOT/appsscript" "$ROOT/cauhinh_tich_hop" "$RT/app/"
find "$RT/app" -name "__pycache__" -type d -prune -exec rm -rf {} +

echo "== QuetGiaIPhone.app"
cat > "$APP/Contents/MacOS/QuetGiaIPhone" <<'SH'
#!/bin/bash
# Khởi động Quét Giá iPhone (macOS). Dữ liệu: ~/Library/Application Support/QuetGiaIPhone
DIR="$(cd "$(dirname "$0")/.." && pwd)"
RT="$DIR/Resources/runtime"
export QGI_HOME="$HOME/Library/Application Support/QuetGiaIPhone"
mkdir -p "$QGI_HOME"
export QGI_EXE="$DIR/MacOS/QuetGiaIPhone"
export SSL_CERT_FILE="$RT/ssl/cacert.pem"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8
unset PYTHONHOME PYTHONPATH
cd "$RT/app"
exec "$RT/bin/python3.12" "$RT/app/app.py" "$@" >>"$QGI_HOME/khoidong.log" 2>&1
SH
chmod 755 "$APP/Contents/MacOS/QuetGiaIPhone"
cat > "$APP/Contents/Info.plist" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Quét Giá iPhone</string>
  <key>CFBundleDisplayName</key><string>Quét Giá iPhone</string>
  <key>CFBundleIdentifier</key><string>vn.duyanh.quetgiaiphone</string>
  <key>CFBundleExecutable</key><string>QuetGiaIPhone</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VER</string>
  <key>CFBundleVersion</key><string>$VER</string>
  <key>LSMinimumSystemVersion</key><string>10.15</string>
  <key>LSUIElement</key><true/>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSAppleEventsUsageDescription</key><string>Copy bảng giá (giữ chữ đỏ) vào clipboard.</string>
</dict></plist>
PL
python3 - "$ROOT/launcher/icon.ico" "$APP/Contents/Resources/icon.icns" <<'PY'
import sys
from PIL import Image
im = Image.open(sys.argv[1])
try:
    im.size = max(im.ico.sizes())
except Exception:
    pass
im = im.convert("RGBA").resize((512, 512), Image.LANCZOS)
im.save(sys.argv[2], format="ICNS")
PY
cp "$ROOT/HUONG_DAN_MAC.txt" "$WORK/HUONG_DAN_MAC.txt"

echo "== Zip"
cd "$WORK" && rm -f "QuetGiaIPhone_mac_v$VER.zip"
zip -q -r -y -9 "QuetGiaIPhone_mac_v$VER.zip" QuetGiaIPhone.app HUONG_DAN_MAC.txt
du -sh "$APP" "QuetGiaIPhone_mac_v$VER.zip"
echo "$WORK/QuetGiaIPhone_mac_v$VER.zip"
