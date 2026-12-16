"""Gửi bảng giá mới nhất lên Google Sheet qua Web App Apps Script (không cần đăng nhập Google trên PC)."""
from .fetch import post_json


def build_payload(db, cfg):
    rows = []
    for r in db.latest_table(cfg.get("thu_tu_model")):
        chenh = (r["gia"] - r["gia_truoc"]) if (r["gia"] and r["gia_truoc"]) else None
        # Không có giá (liên hệ/hết hàng) -> ghi giá gần nhất, chữ đỏ + cột Trạng thái báo rõ
        rows.append([r["doi_thu"], r["model"], r["dung_luong"], r["mau"], r["gia"] or r["gia_gan_nhat"], r["gia_truoc"],
                     chenh, r["trang_thai"], r["thoi_gian"], r["url"]])
    return {"tab": cfg.get("sheet_tab", "GIA_DOI_THU"), "rows": rows}


def sync(db, cfg, scan_id=None):
    url = (cfg.get("sheet_webapp_url") or "").strip()
    if not url:
        return False, "Chưa nhập URL Web App trong Cài đặt."
    payload = build_payload(db, cfg)
    try:
        code, text = post_json(url, payload)
    except Exception as e:
        return False, f"Lỗi kết nối: {e}"
    if code == 200 and '"ok":true' in text.replace(" ", ""):
        if scan_id:
            db.mark_synced(scan_id)
        return True, f"Đã gửi {len(payload['rows'])} dòng lên tab {payload['tab']}."
    return False, f"Google trả về HTTP {code}: {text[:200]}"
