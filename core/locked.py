"""Chốt cấu hình quét giá từng shop.

Khi bấm "Lưu cấu hình" cho 1 shop, tool chép NGUYÊN BẢN code đọc giá đang chạy (parsers.py + render.py)
cùng thông số + danh sách link của shop đó vào thư mục  "Cấu hình/<Tên shop>/"  nằm cạnh file exe.

Mỗi lần mở tool: shop nào có cấu hình đã chốt thì dùng code trong thư mục đó, KHÔNG dùng code của bản mới.
=> Nâng cấp lên bản sau (giải nén đè) không làm thay đổi cách quét của shop đã chốt.
Muốn dùng lại code của bản mới cho shop đó: bấm "Bỏ chốt" (thư mục được đổi tên thành _bo_chot_..., không xoá).
"""
import importlib.util
import json
import os
import re
import shutil
import sys
from datetime import datetime

from . import APP_VERSION
from . import parsers as builtin_parsers
from .paths import data_path

DIR_NAME = "Cấu hình"
CFG_FILE = "cauhinh.json"
CORE_DIR = os.path.dirname(os.path.abspath(__file__))
# Cấu hình đã chốt NHÚNG SẴN trong chương trình (đi kèm exe, nằm trong runtime/app/cauhinh_tich_hop)
BUILTIN_DIR = os.path.join(os.path.dirname(CORE_DIR), "cauhinh_tich_hop")

REMOVED_DOMAINS = {"bachlongstore.vn"}      # shop đã bỏ: không nạp cấu hình đã chốt nữa
_loaded = {}          # domain -> {"info": dict, "parser": obj, "dir": path}
_errors = {}          # tên thư mục -> lỗi khi nạp
_builtin = {}         # domain -> parser gốc của bản đang chạy


def base_dir():
    return data_path(DIR_NAME)


def _safe(name):
    return re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or "shop"


def _jsonable(v):
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    raise TypeError(type(v).__name__)


def _state(p):
    st = {}
    for k, v in vars(p).items():
        if k.startswith("_qgi"):
            continue
        try:
            st[k] = {"t": "tuple", "v": _jsonable(v)} if isinstance(v, tuple) else {"v": _jsonable(v)}
        except TypeError:
            pass
    return st


def _restore(cls, st):
    obj = cls.__new__(cls)
    for k, x in st.items():
        v = x.get("v")
        obj.__dict__[k] = tuple(v) if x.get("t") == "tuple" else v
    return obj


def _import(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _remember_builtin():
    if not _builtin:
        for p in builtin_parsers.PARSERS:
            _builtin[p.domain] = p


def _disabled_builtin():
    """Các domain mà người dùng đã bấm 'Bỏ chốt' cấu hình tích hợp (ghi trong config.json)."""
    try:
        from . import config as cm
        return set(cm.load().get("bo_chot_tich_hop") or [])
    except Exception:                # noqa: BLE001
        return set()


def _set_disabled_builtin(domain, on):
    from . import config as cm
    cfg = cm.load()
    lst = set(cfg.get("bo_chot_tich_hop") or [])
    (lst.add if on else lst.discard)(domain)
    cfg["bo_chot_tich_hop"] = sorted(lst)
    cm.save(cfg)


def _load_dir(d, tag, info_extra):
    f = os.path.join(d, CFG_FILE)
    with open(f, encoding="utf-8") as fh:
        info = json.load(fh)
    info.update(info_extra)
    pmod = _import(os.path.join(d, "parsers.py"), tag + "_parsers")
    cls = getattr(pmod, info["lop"])
    parser = _restore(cls, info.get("thong_so", {}))
    rp = os.path.join(d, "render.py")
    if os.path.isfile(rp):
        parser._qgi_render = _import(rp, tag + "_render")
    parser._qgi_locked = info
    return info, parser


def load_all(log=print):
    """Nạp cấu hình đã chốt: trước hết bản NHÚNG SẴN trong chương trình, sau đó thư mục "Cấu hình" cạnh exe
    (nếu có, cùng shop thì thư mục cạnh exe được ưu tiên). Gọi 1 lần khi mở tool."""
    _remember_builtin()
    for dom in list(_loaded):
        _uninstall(dom)
    _loaded.clear()
    _errors.clear()
    off = _disabled_builtin()
    sources = []
    if os.path.isdir(BUILTIN_DIR):
        sources += [(os.path.join(BUILTIN_DIR, sub), sub, True) for sub in sorted(os.listdir(BUILTIN_DIR))]
    root = base_dir()
    if os.path.isdir(root):
        sources += [(os.path.join(root, sub), sub, False) for sub in sorted(os.listdir(root))]
    for i, (d, sub, builtin) in enumerate(sources):
        if sub.startswith("_") or not os.path.isfile(os.path.join(d, CFG_FILE)):
            continue
        try:
            info, parser = _load_dir(d, f"qgi_locked_{i}", {"tich_hop": builtin})
            if parser.domain in REMOVED_DOMAINS:
                continue
            if builtin and parser.domain in off:
                continue
            _install(parser)
            _loaded[parser.domain] = {"info": info, "parser": parser, "dir": d, "tich_hop": builtin}
        except Exception as e:      # noqa: BLE001
            _errors[sub] = str(e)
            log(f"! Không nạp được cấu hình '{sub}': {e} – shop này dùng code bản hiện tại")
    for lk in _loaded.values():
        inf = lk["info"]
        log(f"🔒 Dùng cấu hình đã chốt{' (tích hợp sẵn)' if lk['tich_hop'] else ''}: {inf.get('shop')} "
            f"(chốt ở bản {inf.get('phien_ban')}, {inf.get('luu_luc')})")
    return list(_loaded)


def _uninstall(dom):
    lst = builtin_parsers.PARSERS
    for k, p in enumerate(lst):
        if p.domain == dom:
            if dom in _builtin:
                lst[k] = _builtin[dom]
            else:
                lst.pop(k)
            break


def _install(parser):
    lst = builtin_parsers.PARSERS
    for k, p in enumerate(lst):
        if p.domain == parser.domain:
            lst[k] = parser
            return
    lst.append(parser)


def _builtin_domains():
    out = set()
    if os.path.isdir(BUILTIN_DIR):
        for sub in os.listdir(BUILTIN_DIR):
            try:
                with open(os.path.join(BUILTIN_DIR, sub, CFG_FILE), encoding="utf-8") as fh:
                    out.add(json.load(fh)["domain"])
            except Exception:        # noqa: BLE001
                pass
    return out


def _parser_of(shop, links):
    """Bộ đọc giá của shop: theo tên miền trong link, không có link thì theo tên."""
    for x in builtin_parsers.PARSERS:
        if any(x.domain in u for u in links):
            return x
    return next((x for x in builtin_parsers.PARSERS if x.name == shop), None)


def locked_domains():
    return set(_loaded)


def for_db():
    """{domain: (tên shop, [link])} của các shop đã chốt – DB không ghi đè link của các shop này."""
    return {d: (x["info"]["shop"], x["info"].get("links", [])) for d, x in _loaded.items()}


def status(shop_names, links_by_shop):
    """Danh sách hàng cho tab Chốt cấu hình."""
    _remember_builtin()
    rows, seen = [], set()
    for name in shop_names:
        p = _parser_of(name, links_by_shop.get(name, []))
        row = {"shop": name, "so_link": len(links_by_shop.get(name, [])), "ho_tro": p is not None,
               "domain": p.domain if p else "", "chot": False,
               "co_tich_hop": bool(p is not None and p.domain in _builtin_domains())}
        if p is not None:
            seen.add(p.domain)
            lk = _loaded.get(p.domain)
            if lk:
                inf = lk["info"]
                row.update(chot=True, phien_ban=inf.get("phien_ban"), luu_luc=inf.get("luu_luc"),
                           so_link_chot=len(inf.get("links", [])), thu_muc=lk["dir"], tich_hop=lk["tich_hop"])
        rows.append(row)
    for dom, lk in _loaded.items():            # cấu hình đã chốt mà shop không còn trong danh sách
        if dom not in seen:
            inf = lk["info"]
            rows.append({"shop": inf.get("shop"), "so_link": 0, "ho_tro": True, "domain": dom, "chot": True,
                         "tich_hop": lk["tich_hop"],
                         "phien_ban": inf.get("phien_ban"), "luu_luc": inf.get("luu_luc"),
                         "so_link_chot": len(inf.get("links", [])), "thu_muc": lk["dir"]})
    errs = [{"thu_muc": k, "loi": v} for k, v in _errors.items()]
    return {"thu_muc": base_dir(), "hang": rows, "loi": errs}


def save(shop, links, log=print):
    """Chốt cấu hình 1 shop: chép code đọc giá đang dùng + thông số + link vào Cấu hình/<shop>/."""
    _remember_builtin()
    cur = _parser_of(shop, links)
    if cur is None:
        raise ValueError(f"Shop '{shop}' chưa có bộ đọc giá riêng – chưa chốt được")
    lk = _loaded.get(cur.domain)
    d = os.path.join(base_dir(), _safe(shop))
    os.makedirs(d, exist_ok=True)
    if lk and os.path.abspath(lk["dir"]) != os.path.abspath(d):
        # đã chốt dưới tên thư mục khác (đổi tên shop) -> chép code đã chốt sang
        for fn in ("parsers.py", "render.py"):
            src = os.path.join(lk["dir"], fn)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(d, fn))
    elif not lk:
        # chốt lần đầu: chép code của bản đang chạy
        shutil.copy2(os.path.join(CORE_DIR, "parsers.py"), os.path.join(d, "parsers.py"))
        if getattr(cur, "browser_colors", False):
            shutil.copy2(os.path.join(CORE_DIR, "render.py"), os.path.join(d, "render.py"))
    # đã chốt rồi mà lưu lại: GIỮ NGUYÊN code đã chốt, chỉ cập nhật link + thời gian
    old = lk["info"] if lk else {}
    info = {
        "shop": shop,
        "ten_bo_doc": cur.name,
        "domain": cur.domain,
        "lop": type(cur).__name__,
        "thong_so": _state(cur),
        "phien_ban": old.get("phien_ban") or APP_VERSION,
        "chot_lan_dau": old.get("chot_lan_dau") or datetime.now().strftime("%d/%m/%Y %H:%M"),
        "luu_luc": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "links": list(links),
        "ghi_chu": "Cấu hình đã chốt – tool bản sau sẽ dùng nguyên code trong thư mục này cho shop này. "
                   "Muốn bỏ chốt: bấm 'Bỏ chốt' trong tool.",
    }
    with open(os.path.join(d, CFG_FILE), "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=2)
    _write_readme()
    load_all(log)
    return {"thu_muc": d, "moi": not lk}


def unlock(shop):
    """Bỏ chốt. Thư mục "Cấu hình" cạnh exe: đổi tên thành _bo_chot_… (không xoá).
    Cấu hình tích hợp sẵn: ghi vào config.json để không nạp nữa (bấm 'Dùng lại cấu hình tích hợp' để bật lại)."""
    _remember_builtin()
    for dom, lk in list(_loaded.items()):
        if lk["info"].get("shop") == shop or lk["parser"].name == shop:
            if lk["tich_hop"]:
                _set_disabled_builtin(dom, True)
                dst = "tích hợp sẵn (tắt)"
            else:
                dst = os.path.join(base_dir(), f"_bo_chot_{_safe(shop)}_{datetime.now():%Y%m%d_%H%M%S}")
                shutil.move(lk["dir"], dst)
            load_all(lambda *a: None)
            return dst
    return None


def use_builtin(shop, links):
    """Bật lại cấu hình tích hợp sẵn cho shop (sau khi đã bỏ chốt)."""
    p = _parser_of(shop, links)
    if p is None:
        return False
    _set_disabled_builtin(p.domain, False)
    load_all(lambda *a: None)
    return True


def _write_readme():
    f = os.path.join(base_dir(), "DOC_TRUOC.txt")
    if os.path.exists(f):
        return
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(
            "THƯ MỤC CẤU HÌNH ĐÃ CHỐT – Quét Giá iPhone\n\n"
            "Mỗi thư mục con = 1 shop đã chốt cách quét giá (bấm 'Lưu cấu hình' trong Cài đặt > Chốt cấu hình shop).\n"
            "  cauhinh.json : thông số, danh sách link, thời gian chốt\n"
            "  parsers.py / render.py : code đọc giá tại thời điểm chốt\n\n"
            "Mỗi lần mở, tool nạp các cấu hình ở đây. Bản tool mới (giải nén đè) KHÔNG sửa/xoá thư mục này,\n"
            "và shop đã chốt luôn quét bằng code trong thư mục của nó.\n"
            "Thư mục bắt đầu bằng _bo_chot_ là cấu hình đã bỏ chốt (lưu lại phòng khi cần), tool bỏ qua.\n")
