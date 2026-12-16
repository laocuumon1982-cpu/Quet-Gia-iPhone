"""Quét tất cả link đang bật, lưu vào SQLite."""
import time

from .fetch import FetchError, get_html
from .parsers import parser_for


def run_scan(db, cfg, log=print, stop_flag=None):
    scan_id = db.start_scan()
    rows, n_err = [], 0
    delay = float(cfg.get("delay_seconds", 0.8))
    timeout = float(cfg.get("timeout_seconds", 25))

    def err(url, msg):
        nonlocal n_err
        n_err += 1
        db.add_error(scan_id, url, msg)
        log(f"  ✗ {url} – {msg}")

    done = set()   # trang sản phẩm đã quét trong lần này
    for link in db.links(only_on=True):
        if stop_flag and stop_flag():
            log("Đã dừng.")
            break
        url, doi_thu = link["url"], link["doi_thu"]
        p = parser_for(url)
        if not p:
            err(url, "Chưa hỗ trợ web này")
            continue
        log(f"[{doi_thu}] {url}")

        queue = []
        if p.is_category(url):
            try:
                html = get_html(url, timeout)
                found = p.product_links(html)
                log(f"  → danh mục có {len(found)} sản phẩm")
                queue.extend(found)
            except FetchError as e:
                err(url, str(e))
                continue
        else:
            queue.append(p.norm(url))

        seen = set()
        while queue:
            if stop_flag and stop_flag():
                break
            u = queue.pop(0)
            if u in seen or u in done:
                continue
            seen.add(u)
            done.add(u)
            time.sleep(delay)
            try:
                html = get_html(u, timeout)
            except FetchError as e:
                err(u, str(e))
                continue
            sp = p.parse_product(html)
            for lk in sp["link_dung_luong"]:
                if lk not in seen and lk not in done:
                    queue.append(lk)
            if not sp["mau"]:
                err(u, f"Không đọc được mục Màu sắc (trang dài {len(html)} ký tự)")
                continue
            for i, m in enumerate(sp["mau"]):
                rows.append({"doi_thu": doi_thu, "model": sp["model"], "dung_luong": sp["dung_luong"],
                             "mau": m["ten"], "gia": m["gia"], "trang_thai": m["trang_thai"], "url": u,
                             "vi_tri": i})
            log(f"  ✓ {sp['model']} {sp['dung_luong']}: " +
                ", ".join(f"{m['ten']} {m['gia'] or m['trang_thai']}" for m in sp["mau"]))

    # Bỏ trùng (cùng biến thể quét 2 lần)
    uniq = {}
    for r in rows:
        uniq[(r["doi_thu"], r["model"], r["dung_luong"], r["mau"])] = r
    rows = list(uniq.values())
    db.add_prices(scan_id, rows)
    db.finish_scan(scan_id, len(rows), n_err)
    log(f"Xong: {len(rows)} giá, {n_err} lỗi.")
    return scan_id, len(rows), n_err
