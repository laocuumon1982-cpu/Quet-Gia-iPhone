"""Cài đặt nhỏ, để trong config.json cho dễ sửa tay."""
import json
import os

from .paths import CONFIG_FILE

DEFAULTS = {
    "bo_chot_tich_hop": [],         # domain shop đã bỏ chốt cấu hình tích hợp sẵn

    "shop_khong_quet": [],          # shop bỏ tích ở Bảng giá theo nhóm -> không quét

    "sheet_webapp_url": "",          # URL Web App Apps Script (đồng bộ Google Sheet)
    "sheet_tab": "GIA_DOI_THU",      # Tab nhận dữ liệu trong Google Sheet
    "auto_time": "06:30",            # Giờ quét tự động mỗi ngày
    "auto_sync_after_scan": True,    # Quét xong tự gửi lên Google Sheet
    "delay_seconds": 0.3,            # Nghỉ giữa 2 trang của CÙNG 1 shop (các shop chạy song song)
    "luong_trinh_duyet": 2,          # Số Edge ẩn chạy cùng lúc cho mỗi shop cần bấm màu (24hStore, FPT, Hoàng Hà)
    "timeout_seconds": 25,
    "thu_tu_model": ["Duo", "18 Pro Max", "18 Pro", "17 Pro Max", "17 Pro", "17"],
    "don_vi_copy": "nghin",          # "nghin" = 41.490 (giống bảng SO GIÁ) | "dong" = 41.490.000
    "che_do_tai": "nhanh",           # nhanh = tải HTML trực tiếp | auto = thiếu giá thì thử trình duyệt ẩn (cần Playwright)
    "tu_tim_dung_luong": True,       # từ 1 link tự tìm thêm các dung lượng khác của máy đó
    "auto_bat": False,               # Tự quét lặp lại khi tool đang mở
    "auto_phut": 30,                 # … mỗi bao nhiêu phút
    "thu_tu_mau": ["Đỏ", "Cam", "Xanh", "Bạc", "Đen"],
    # Thứ tự màu từng model. Dấu phẩy ngăn các màu; dấu | ghi các tên khác của cùng màu (mỗi shop gọi 1 kiểu)
    "thu_tu_mau_model": {
        "Duo": "Trắng Ánh Sao|Star White|Trắng, Trời Đêm|Night Sky|Đêm",
        "18 Pro Max / 18 Pro": "Đỏ Burgundy|Đỏ|Burgundy, Băng Thanh|Xanh Glacier|Glacier|Xanh, Bạc|Silver, Đen|Black",
        "17 Pro Max / 17 Pro": "Cam Vũ Trụ|Cam|Orange, Xanh Đậm|Xanh Đen|Xanh|Blue, Bạc|Silver|Trắng",
        "17": "Đen|Black, Trắng|White, Xanh Lam Khói|Xanh Lam|Lam|Mist Blue, Tím Oải Hương|Tím|Lavender, Xanh Lá Xô Thơm|Xanh Lá|Xô Thơm|Sage",
    },
    "zoom": 1.0,                     # Phóng to bảng giá (0.5 – 1.6)
    "dark": False,
    "co_dinh_cot_minh": True,        # Cố định cột Hoàng Phát 360 khi kéo ngang
    "xen_ke_shop": True,             # 2 tông nền xen kẽ giữa các shop
    "khay_he_thong": True,           # Thu nhỏ -> ẩn xuống khay hệ thống (Windows)
    "bao_re_hon": True,              # Quét xong có giá rẻ hơn Hoàng Phát 360 -> hiện thông báo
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
    if float(cfg.get("delay_seconds", 0.3)) >= 0.8:        # bản cũ để 0.8s – giờ quét song song nên 0.3s là đủ
        cfg["delay_seconds"] = 0.3
    # bổ sung tên "Xanh Đen" (Minh Tuấn gọi Xanh Đậm của 17 Pro Max) cho config cũ
    mc = cfg.get("thu_tu_mau_model") or {}
    for k, v in list(mc.items()):
        if "17 pro" in k.lower() and "xanh đậm" in str(v).lower() and "xanh đen" not in str(v).lower():
            mc[k] = str(v).replace("Xanh Đậm|", "Xanh Đậm|Xanh Đen|", 1) if "Xanh Đậm|" in str(v) \
                else str(v).replace("Xanh Đậm", "Xanh Đậm|Xanh Đen", 1)
    # Di Động 360 gọi màu Bạc của 17 Pro / 17 Pro Max là "Trắng"
    for k, v in list(mc.items()):
        if "17 pro" in k.lower() and "bạc" in str(v).lower() and "trắng" not in str(v).lower():
            parts = [x.strip() for x in str(v).split(",")]
            mc[k] = ", ".join(x + "|Trắng" if x.lower().startswith("bạc") else x for x in parts)
    return cfg


def save(cfg: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
