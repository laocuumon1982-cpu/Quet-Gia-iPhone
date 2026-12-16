"""Cài đặt nhỏ, để trong config.json cho dễ sửa tay."""
import json
import os

from .paths import CONFIG_FILE

DEFAULTS = {
    "sheet_webapp_url": "",          # URL Web App Apps Script (đồng bộ Google Sheet)
    "sheet_tab": "GIA_DOI_THU",      # Tab nhận dữ liệu trong Google Sheet
    "auto_time": "06:30",            # Giờ quét tự động mỗi ngày
    "auto_sync_after_scan": True,    # Quét xong tự gửi lên Google Sheet
    "delay_seconds": 0.8,            # Nghỉ giữa 2 lần tải trang
    "timeout_seconds": 25,
    "thu_tu_model": ["Duo", "18 Pro Max", "18 Pro", "17 Pro Max", "17 Pro", "17"],
    "don_vi_copy": "nghin",          # "nghin" = 41.490 (giống bảng SO GIÁ) | "dong" = 41.490.000
    "che_do_tai": "nhanh",           # nhanh = tải HTML trực tiếp | auto = thiếu giá thì thử trình duyệt ẩn (cần Playwright)
    "tu_tim_dung_luong": True,       # từ 1 link tự tìm thêm các dung lượng khác của máy đó
    "auto_bat": False,               # Tự quét lặp lại khi tool đang mở
    "auto_phut": 30,                 # … mỗi bao nhiêu phút
    "thu_tu_mau": ["Đỏ", "Cam", "Xanh", "Bạc", "Đen"],
    "dark": False,
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    else:
        save(cfg)
    return cfg


def save(cfg: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
