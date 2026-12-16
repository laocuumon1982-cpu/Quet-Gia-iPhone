"""Quét tất cả link đang bật, lưu vào SQLite.
Mỗi trang: tải HTML nhanh; nếu không thấy giá theo màu thì mở lại bằng Edge ẩn (đọc đúng như người xem)."""
import time

from .fetch import FetchError, get_html
from .parsers import parser_for


def _has_price(sp):
    return any(m["gia"] for m in sp["mau"]) or any(m["trang_thai"] not in ("Còn hàng", "Không hiện giá")
                                                   for m in sp["mau"])


def _color_words():
    from .groups import MODEL_COLORS
    from .parsers import PagePrice
    words = set(PagePrice.GENERIC_COLORS)
    for lst in MODEL_COLORS.values():
        for names in lst:
            words.update(names)
    return sorted(words, key=len, reverse=True)


def _browser_colors(p, u, render_colors, log):
    """Shop đổi giá theo màu bằng JavaScript: mở Edge ẩn, bấm từng màu, đọc giá. Lỗi -> None (dùng cách thường)."""
    try:
        html, pairs = render_colors(u, _color_words(), p.prefer[0] if p.prefer else None)
    except Exception as e:                  # noqa: BLE001
        log(f"  ! Không mở được trình duyệt ẩn ({e}) – lấy giá chung")
        return None
    sp = p.parse_product(html)
    if not pairs:
        log("  ! Không thấy nút màu – lấy giá chung")
        return sp
    sp["mau"] = [{"ten": n, "gia": g, "trang_thai": "Còn hàng" if g else "Liên hệ"} for n, g in pairs]
    return sp


def run_scan(db, cfg, log=print, stop_flag=None, progress=None):
    scan_id = db.start_scan()
    rows, n_err = [], 0
    delay = float(cfg.get("delay_seconds", 0.8))
    timeout = float(cfg.get("timeout_seconds", 25))
    mode = cfg.get("che_do_tai", "auto")            # auto | edge | nhanh
    follow = cfg.get("tu_tim_dung_luong", True)
    renderer = None

    def _renderer():
        nonlocal renderer
        if renderer is None:
            from .render import EdgeRenderer
            renderer = EdgeRenderer(log)
        return renderer

    def render(u):
        return _renderer().get_html(u, timeout)

    def render_colors(u, words, label):
        return _renderer().color_prices(u, words, label, timeout)

    def err(url, msg):
        nonlocal n_err
        n_err += 1
        db.add_error(scan_id, url, msg)
        log(f"  ✗ {url} – {msg}")

    links = db.links(only_on=True)
    queue = []                                   # (doi_thu, parser, url)
    for link in links:
        p = parser_for(link["url"])
        if not p:
            err(link["url"], "Chưa hỗ trợ web này")
            continue
        if p.is_category(link["url"]):
            try:
                found = p.product_links(get_html(link["url"], timeout))
                log(f"[{link['doi_thu']}] danh mục {link['url']} → {len(found)} sản phẩm")
                queue += [(link["doi_thu"], p, u) for u in found]
            except FetchError as e:
                err(link["url"], str(e))
        else:
            queue.append((link["doi_thu"], p, p.norm(link["url"])))

    done, i = set(), 0
    json_cache = {}
    try:
        while queue:
            if stop_flag and stop_flag():
                log("Đã dừng.")
                break
            doi_thu, p, u = queue.pop(0)
            if u in done:
                continue
            done.add(u)
            i += 1
            if progress:
                progress(i, i + len([q for q in queue if q[2] not in done]), u)
            time.sleep(delay)
            sp, html, how = None, "", "nhanh"
            if getattr(p, "json_variants", False):
                ju = p.json_url(u)
                try:
                    if ju not in json_cache:
                        json_cache[ju] = get_html(ju, timeout)
                    sp, how = p.parse_json(json_cache[ju], u), "json"
                except Exception as e:      # noqa: BLE001
                    err(u, f"Không đọc được dữ liệu sản phẩm: {e}")
                    continue
                if not sp["mau"]:
                    err(u, "Không thấy biến thể (variant) trong link")
                    continue
            elif getattr(p, "browser_colors", False):
                sp = _browser_colors(p, u, render_colors, log)
                if sp is not None:
                    how = "edge"
            if sp is not None:
                pass
            elif mode != "edge":
                try:
                    html = get_html(u, timeout)
                    sp = p.parse_product(html)
                except FetchError as e:
                    if mode == "nhanh":
                        err(u, str(e))
                        continue
            if mode != "nhanh" and (sp is None or not _has_price(sp)):
                try:
                    html = render(u)
                    sp, how = p.parse_product(html), "edge"
                except Exception as e:          # noqa: BLE001
                    if sp is None:
                        err(u, f"Không mở được trang: {e}")
                        continue
                    log(f"  ! Edge lỗi ({e}) – dùng kết quả tải nhanh")
            if follow:
                for lk in sp["link_dung_luong"]:
                    if lk not in done:
                        queue.append((doi_thu, p, lk))
            if not sp["mau"]:
                err(u, f"Không đọc được mục Màu sắc (trang dài {len(html)} ký tự)")
                continue
            for k, m in enumerate(sp["mau"]):
                rows.append({"doi_thu": doi_thu, "model": sp["model"], "dung_luong": sp["dung_luong"],
                             "mau": m["ten"], "gia": m["gia"], "trang_thai": m["trang_thai"], "url": u,
                             "vi_tri": k})
            log(f"  ✓ {sp['model']} {sp['dung_luong']} [{how}]: " +
                ", ".join(f"{m['ten']} {m['gia'] or m['trang_thai']}" for m in sp["mau"]))
    finally:
        if renderer:
            renderer.close()

    uniq = {}
    for r in rows:
        uniq[(r["doi_thu"], r["model"], r["dung_luong"], r["mau"])] = r
    rows = list(uniq.values())
    db.add_prices(scan_id, rows)
    db.finish_scan(scan_id, len(rows), n_err)
    log(f"Xong: {len(rows)} giá, {n_err} lỗi.")
    return scan_id, len(rows), n_err
