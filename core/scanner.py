"""Quét tất cả link đang bật, lưu vào SQLite.

Tối ưu tốc độ:
  - Các shop quét SONG SONG (mỗi shop 1 luồng riêng; shop cần trình duyệt có 2 luồng, mỗi luồng 1 Edge ẩn).
  - Trong 1 shop vẫn quét lần lượt + nghỉ ngắn để không bị web chặn.
  - Dùng lại kết nối (keep-alive), Haravan đọc JSON 1 lần cho cả sản phẩm.
  - Edge ẩn: chặn ảnh/font/quảng cáo, đọc giá ngay khi giá ổn định (không chờ cứng).
"""
import threading
import time
from collections import OrderedDict

from .fetch import FetchError, get_html
from .parsers import parser_for


import re as _re_b
# Trang chặn vì vào quá nhanh / chống bot -> không lưu, chờ rồi quét lại
BLOCK_RE = _re_b.compile(r"thao tác quá nhanh|THAO TÁC QUÁ NHANH|quá nhiều yêu cầu|too many requests|access denied|"
                         r"just a moment|verify you are human|attention required|request blocked", _re_b.I)


def _blocked(sp, html=""):
    return bool(BLOCK_RE.search((sp or {}).get("model", "") or "")) or bool(html and BLOCK_RE.search(html[:20000])
                                                                       and not (sp or {}).get("mau"))


def _parse(p, html, url):
    """Bộ đọc cần biết link trang (vd Bạch Long: tìm nút dung lượng của chính trang)."""
    return p.parse_product(html, url) if getattr(p, "wants_url", False) else p.parse_product(html)


def _has_price(sp):
    return any(m["gia"] for m in sp["mau"]) or any(m["trang_thai"] not in ("Còn hàng", "Không hiện giá")
                                                   for m in sp["mau"])


def _color_words(p=None):
    from .groups import MODEL_COLORS
    from .parsers import PagePrice
    words = set(getattr(p, "GENERIC_COLORS", None) or PagePrice.GENERIC_COLORS)
    for lst in MODEL_COLORS.values():
        for names in lst:
            words.update(names)
    return sorted(words, key=len, reverse=True)


def _browser_colors(p, u, render_colors, log):
    """Shop đổi giá theo màu bằng JavaScript: mở Edge ẩn, bấm từng màu, đọc giá. Lỗi -> None (dùng cách thường)."""
    try:
        html, pairs = render_colors(u, _color_words(p),
                                    getattr(p, "browser_label", None) or (p.prefer[0] if p.prefer else None))
    except Exception as e:                  # noqa: BLE001
        log(f"  ! Không mở được trình duyệt ẩn ({e}) – lấy giá chung")
        return None
    sp = _parse(p, html, u)
    if not pairs:
        log("  ! Không thấy nút màu – lấy giá chung")
        return sp
    sp["mau"] = [{"ten": n, "gia": g, "trang_thai": "Còn hàng" if g else "Liên hệ"} for n, g in pairs]
    return sp


def run_scan(db, cfg, log=print, stop_flag=None, progress=None):
    t0 = time.time()
    scan_id = db.start_scan()
    timeout = float(cfg.get("timeout_seconds", 25))
    delay = float(cfg.get("delay_seconds", 0.3))
    mode = cfg.get("che_do_tai", "nhanh")
    follow = cfg.get("tu_tim_dung_luong", True)
    browser_workers = max(1, int(cfg.get("luong_trinh_duyet", 2)))

    lock = threading.Lock()
    rows, n_err = [], [0]
    done = set()
    json_cache = {}
    counter = {"i": 0, "n": 0}

    def err(url, msg):
        with lock:
            n_err[0] += 1
            db.add_error(scan_id, url, msg)
        log(f"  ✗ {url} – {msg}")

    stopped = lambda: bool(stop_flag and stop_flag())

    # ---- gom link theo shop (giữ thứ tự shop)
    groups = OrderedDict()
    skip = set(cfg.get("shop_khong_quet") or [])
    if skip:
        log("Bỏ qua (không tích chọn): " + ", ".join(sorted(skip)))
    for link in db.links(only_on=True):
        if link["doi_thu"] in skip:
            continue
        p = parser_for(link["url"])
        if not p:
            err(link["url"], "Chưa hỗ trợ web này")
            continue
        g = groups.setdefault(link["doi_thu"], [])
        if p.is_category(link["url"]):
            try:
                found = p.product_links(get_html(link["url"], timeout))
                log(f"[{link['doi_thu']}] danh mục {link['url']} → {len(found)} sản phẩm")
                g += [(p, u) for u in found]
            except FetchError as e:
                err(link["url"], str(e))
        else:
            g.append((p, p.norm(link["url"])))
    # Haravan: gom các mã biến thể (variant) đã dán theo từng sản phẩm; mỗi sản phẩm chỉ quét 1 lần
    linked_ids = {}
    for items in groups.values():
        for p, u in items:
            if getattr(p, "json_variants", False):
                vid = p.variant_id(u)
                linked_ids.setdefault(p.json_url(u), set())
                if vid is not None:
                    linked_ids[p.json_url(u)].add(vid)
    for k in list(groups):
        seen_j, keep = set(), []
        for p, u in groups[k]:
            if getattr(p, "json_variants", False):
                ju = p.json_url(u)
                if ju in seen_j:
                    continue
                seen_j.add(ju)
            keep.append((p, u))
        groups[k] = keep
    counter["n"] = sum(len(v) for v in groups.values())

    def claim(u):
        with lock:
            if u in done:
                return False
            done.add(u)
            counter["i"] += 1
            if progress:
                progress(counter["i"], max(counter["n"], counter["i"]), u)
            return True

    def scan_one(doi_thu, p, u, renderer_box, queue):
        sp, html, how = None, "", "nhanh"
        if getattr(p, "json_variants", False):
            ju = p.json_url(u)
            try:
                with lock:
                    data = json_cache.get(ju)
                if data is None:
                    data = get_html(ju, timeout)
                    with lock:
                        json_cache[ju] = data
                sp, how = p.parse_json(data, u, linked_ids.get(ju)), "json"
            except Exception as e:          # noqa: BLE001
                err(u, f"Không đọc được dữ liệu sản phẩm: {e}")
                return
            if not sp["mau"]:
                err(u, "Không thấy biến thể (variant) trong link")
                return
        elif getattr(p, "browser_colors", False):
            sp = _browser_colors(p, u, lambda uu, w, l: _renderer(renderer_box, p).color_prices(uu, w, l, timeout), log)
            if sp is not None:
                how = "edge"
        if sp is None:
            try:
                html = get_html(u, timeout)
                sp = _parse(p, html, u)
            except FetchError as e:
                if mode == "nhanh":
                    err(u, str(e))
                    return
            if mode != "nhanh" and (sp is None or not _has_price(sp)):
                try:
                    html = _renderer(renderer_box, p).get_html(u, timeout)
                    sp, how = _parse(p, html, u), "edge"
                except Exception as e:      # noqa: BLE001
                    if sp is None:
                        err(u, f"Không mở được trang: {e}")
                        return
        if _blocked(sp, html):
            return "blocked"
        if follow:
            new = [lk for lk in sp["link_dung_luong"] if lk not in done]
            if new:
                with lock:
                    counter["n"] += len(new)
                queue.extend((p, lk) for lk in new)
        if not sp.get("dung_luong"):
            # trang gốc không ghi dung lượng trong tên (vd Hoàng Hà "iPhone 18 Pro - Chính hãng") -> lấy từ link
            import re as _re
            m = _re.search(r"(\d+)\s*-?(gb|tb)\b", u, _re.I)
            sp["dung_luong"] = (m.group(1) + m.group(2)).upper() if m else "256GB"
        if not sp["mau"]:
            err(u, f"Không đọc được giá theo màu (trang dài {len(html)} ký tự)")
            return
        out = [{"doi_thu": doi_thu, "model": sp["model"], "dung_luong": sp["dung_luong"], "mau": m["ten"],
                "gia": m["gia"], "trang_thai": m["trang_thai"], "url": u, "vi_tri": k}
               for k, m in enumerate(sp["mau"])]
        with lock:
            rows.extend(out)
        log(f"  ✓ [{doi_thu}] {sp['model']} {sp['dung_luong']} ({how}): " +
            ", ".join(f"{m['ten']} {m['gia'] or m['trang_thai']}" for m in sp["mau"]))

    def _renderer(box, p=None):
        if box[0] is None:
            mod = getattr(p, "_qgi_render", None)      # shop đã chốt cấu hình: dùng code đọc giá đã chốt
            if mod is None:
                from . import render as mod
            box[0] = mod.EdgeRenderer(log)
        return box[0]

    def worker(doi_thu, queue):
        box = [None]
        try:
            while not stopped():
                with lock:
                    if not queue:
                        break
                    p, u = queue.pop(0)
                if not claim(u):
                    continue
                needs_net = not (getattr(p, "json_variants", False) and p.json_url(u) in json_cache)
                wait = max(delay, float(getattr(p, "min_delay", 0) or 0))
                if needs_net and wait > 0:
                    time.sleep(wait)
                try:
                    for attempt in range(4):
                        if scan_one(doi_thu, p, u, box, queue) != "blocked":
                            break
                        if attempt == 3 or stopped():
                            err(u, "Web báo thao tác quá nhanh – thử lại 3 lần vẫn bị chặn, giữ giá cũ")
                            break
                        pause = 8 * (attempt + 1)
                        log(f"  ⏳ {doi_thu}: web báo thao tác quá nhanh – chờ {pause} giây rồi quét lại")
                        time.sleep(pause)
                except Exception as e:      # noqa: BLE001
                    err(u, f"Lỗi: {e}")
        finally:
            if box[0]:
                box[0].close()

    threads = []
    for doi_thu, items in groups.items():
        if not items:
            continue
        log(f"[{doi_thu}] {len(items)} link")
        queue = list(items)                 # hàng đợi dùng chung cho các luồng của cùng shop
        n = browser_workers if getattr(items[0][0], "browser_colors", False) else 1
        mx = getattr(items[0][0], "max_workers", None)
        if mx:
            n = min(n, int(mx))
        for _ in range(min(n, len(items))):
            t = threading.Thread(target=worker, args=(doi_thu, queue), daemon=True)
            t.start()
            threads.append(t)
    for t in threads:
        t.join()
    if stopped():
        log("Đã dừng.")

    uniq = {}
    for r in rows:
        uniq[(r["doi_thu"], r["model"], r["dung_luong"], r["mau"])] = r
    rows = list(uniq.values())
    db.add_prices(scan_id, rows)
    db.finish_scan(scan_id, len(rows), n_err[0])
    log(f"Xong: {len(rows)} giá, {n_err[0]} lỗi – {time.time() - t0:.0f} giây.")
    return scan_id, len(rows), n_err[0]
