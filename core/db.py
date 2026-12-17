"""SQLite: link đối thủ, các lần quét, giá từng biến thể (lịch sử đầy đủ)."""
import os
import shutil
import sqlite3
import time
from datetime import datetime

from .paths import DB_FILE

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doi_thu TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    ghi_chu TEXT DEFAULT '',
    bat INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bat_dau TEXT,
    ket_thuc TEXT,
    so_dong INTEGER DEFAULT 0,
    so_loi INTEGER DEFAULT 0,
    da_gui_sheet INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER,
    doi_thu TEXT,
    model TEXT,
    dung_luong TEXT,
    mau TEXT,
    gia INTEGER,
    trang_thai TEXT,
    url TEXT,
    thoi_gian TEXT,
    vi_tri INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_prices_key ON prices(doi_thu, model, dung_luong, mau, scan_id);
CREATE TABLE IF NOT EXISTS errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER,
    url TEXT,
    loi TEXT,
    thoi_gian TEXT
);
"""

LINKS_VERSION = 13
DEFAULT_LINKS = [
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-256gb-chinh-hang?variant=1174400356"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-256gb-chinh-hang?variant=1174400355"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-512gb-chinh-hang?variant=1174402250"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-512gb-chinh-hang?variant=1174402249"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-1tb-chinh-hang?variant=1174402551"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-1tb-chinh-hang?variant=1174402550"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-2tb-chinh-hang?variant=1174402683"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-2tb-chinh-hang?variant=1174402682"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-256gb?variant=1174369392"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-256gb?variant=1174397125"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-256gb?variant=1174397126"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-256gb?variant=1174397127"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-512gb?variant=1174369408"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-512gb?variant=1174397268"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-512gb?variant=1174397269"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-512gb?variant=1174397270"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-1tb?variant=1177352984"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-1tb?variant=1177352985"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-1tb?variant=1177352982"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-1tb?variant=1177352983"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-2tb?variant=1177353207"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-2tb?variant=1177353206"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-2tb?variant=1177353208"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-2tb?variant=1177353205"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-256gb?variant=1174369388"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-256gb?variant=1174397419"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-256gb?variant=1174397420"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-256gb?variant=1174397421"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-512gb?variant=1174369389"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-512gb?variant=1174397934"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-512gb?variant=1174397935"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-512gb?variant=1174397936"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-1tb?variant=1174369390"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-1tb?variant=1174398327"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-1tb?variant=1174398328"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-1tb?variant=1174398329"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-2tb-chinh-hang?variant=1174398418"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-2tb-chinh-hang?variant=1174398419"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-2tb-chinh-hang?variant=1174398420"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-2tb-chinh-hang?variant=1174398421"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-max-256gb-vn-a?variant=1158951235"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-max-512gb-vn-a?variant=1161342109"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-max-1tb-vn-a?variant=1161342363"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-max-2tb-vn-a?variant=1161342473"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-256gb-vn-a?variant=1158960110"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-512gb-vn-a?variant=1158960605"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-1tb-vn-a?variant=1158960934"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-256gb-vn-a?variant=1158970105"),
    ("Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-512gb-vn-a?variant=1158970242"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-duo-256gb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-duo-512gb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-duo-1tb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-duo-2tb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-18-pro-max.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-18-pro-max-512gb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-18-pro-max-1tb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-18-pro-max-2tb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-18-pro.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-18-pro-512gb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-18-pro-1tb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-18-pro-2tb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-17-pro-max.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-17-pro-max-512gb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-17-pro-max-1tb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-17-pro-max-2tb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-17-pro.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-17-pro-512gb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-17-pro-1tb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-17-256gb.html"),
    ("CellphoneS", "https://cellphones.com.vn/iphone-17-512gb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-duo.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-duo-512gb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-duo-1tb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-duo-2tb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-max.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-max-512gb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-max-1tb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-max-2tb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-512gb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-1tb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-2tb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-max-256gb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-max-512gb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-max-2tb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-256gb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-512gb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-1tb.html"),
    ("Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-256gb.html"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-duo/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-duo-512gb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-duo-1tb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-duo-2tb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-max/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-max-512gb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-max-1tb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-max-2tb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-512gb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-1tb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-2tb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-max/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-max-512gb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-max-1tb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-max-2tb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-512gb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-1tb/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-25091002335142/"),
    ("Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-512gb-25091002375661/"),
    ("24hStore", "https://24hstore.vn/iphone-duo/iphone-duo-256gb-p12570"),
    ("24hStore", "https://24hstore.vn/iphone-duo/iphone-duo-512gb-p12571"),
    ("24hStore", "https://24hstore.vn/iphone-duo/iphone-duo-1tb-p12572"),
    ("24hStore", "https://24hstore.vn/iphone-duo/iphone-duo-2tb-p12573"),
    ("24hStore", "https://24hstore.vn/iphone-18-pro-max/iphone-18-pro-max-256gb-p12566"),
    ("24hStore", "https://24hstore.vn/iphone-18-pro-max/iphone-18-pro-max-512gb-p12567"),
    ("24hStore", "https://24hstore.vn/iphone-18-pro-max/iphone-18-pro-max-1tb-p12568"),
    ("24hStore", "https://24hstore.vn/iphone-18-pro-max/iphone-18-pro-max-2tb-p12569"),
    ("24hStore", "https://24hstore.vn/iphone-18-pro/iphone-18-pro-256gb-p12562"),
    ("24hStore", "https://24hstore.vn/iphone-18-pro/iphone-18-pro-512gb-p12563"),
    ("24hStore", "https://24hstore.vn/iphone-18-pro/iphone-18-pro-1tb-p12564"),
    ("24hStore", "https://24hstore.vn/iphone-18-pro/iphone-18-pro-2tb-p12565"),
    ("24hStore", "https://24hstore.vn/iphone-17-pro-max/iphone-17-pro-max-256gb-p11584"),
    ("24hStore", "https://24hstore.vn/iphone-17-pro-max/iphone-17-pro-max-512gb-p11585"),
    ("24hStore", "https://24hstore.vn/iphone-17-pro-max/iphone-17-pro-max-1tb-p11586"),
    ("24hStore", "https://24hstore.vn/iphone-17-pro-max/iphone-17-pro-max-2tb-p11587"),
    ("24hStore", "https://24hstore.vn/iphone-17-pro/iphone-17-pro-256gb-p11588"),
    ("24hStore", "https://24hstore.vn/iphone-17-pro/iphone-17-pro-512gb-p11589"),
    ("24hStore", "https://24hstore.vn/iphone-17-pro/iphone-17-pro-1tb-p11590"),
    ("24hStore", "https://24hstore.vn/iphone-17/iphone-17-256gb-p11591"),
    ("24hStore", "https://24hstore.vn/iphone-17/iphone-17-512gb-p11592"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-duo?sku=00930751"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-duo?sku=00930753"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-duo?sku=00930755"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-duo?sku=00930757"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro-max?sku=00930830"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro-max?sku=00930834"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro-max?sku=00930838"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro-max?sku=00930842"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro?sku=00930910"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro?sku=00930914"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro?sku=00930918"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro?sku=00932222"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-max-256gb?sku=00921799"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-max-512gb?sku=00921803"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-max-1tb?sku=00921807"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-max-2tb?sku=00921956"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-256gb?sku=00921741"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-512gb?sku=00921745"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-1tb?sku=00921749"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-256gb?sku=00921653"),
    ("FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-512gb?sku=00921658"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-duo"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-duo-512gb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-duo-1tb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-duo-2tb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-max"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-max-512gb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-max-1tb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-max-2tb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-512gb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-1tb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-2tb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-max"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-max-512gb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-max-1tb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-max-2tb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-512gb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-1tb"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17"),
    ("Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-512gb"),
    ("Didong360", "https://didong360.vn/iphone-duo-256gb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-duo-512gb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-duo-1tb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-duo-2tb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-18-pro-max-256gb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-18-pro-max-512gb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-18-pro-max-1tb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-18-pro-max-2tb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-18-pro-256gb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-18-pro-512gb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-18-pro-1tb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-18-pro-2tb-newseal-viet-nam"),
    ("Didong360", "https://didong360.vn/iphone-17-pro-max256gb-chinh-hang-vna"),
    ("Didong360", "https://didong360.vn/iphone-17-pro-max512gb-chinh-hang-vna"),
    ("Didong360", "https://didong360.vn/iphone-17-pro-max1tb-chinh-hang-vna"),
    ("Didong360", "https://didong360.vn/iphone-17-pro-max2tb-chinh-hang-vna"),
    ("Didong360", "https://didong360.vn/iphone-17-pro-256gb-chinh-hang-vna"),
    ("Didong360", "https://didong360.vn/iphone-17-pro-512gb-chinh-hang-vna"),
    ("Didong360", "https://didong360.vn/iphone-17-pro-1tb-chinh-hang-vna"),
    ("Didong360", "https://didong360.vn/iphone-17-256gb-chinh-hang-vna"),
    ("Didong360", "https://didong360.vn/iphone-17-512gb-chinh-hang-vna"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-duo-256gb-chinh-hang-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-duo-512gb-chinh-hang-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-duo-1tb-chinh-hang-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-duo-2tb-chinh-hang-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-18-pro-max-256gb-chinh-hang-apple-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-18-pro-max-512gb-chinh-hang-apple-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-18-pro-max-1tb-chinh-hang-apple-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-18-pro-max-2tb-chinh-hang-apple-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-18-pro-256gb-chinh-hang-apple-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-18-pro-512gb-chinh-hang-apple-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-18-pro-1tb-chinh-hang-apple-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-18-pro-2tb-chinh-hang-apple-zpa/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-17-pro-max-256gb-chinh-hang-vna/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-17-pro-max-512gb-chinh-hang/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-17-pro-max-512gb-chinh-hang-cam-vu-tru-6/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-17-pro-max-2tb-chinh-hang-apple-vn/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-17-pro-512gb-chinh-hang-vna-2/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-17-pro-512gb-chinh-hang-vna/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-17-pro-1tb-chinh-hang-vna/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-17-256gb-chinh-hang-vna/"),
    ("Bạch Long Mobile", "https://bachlongmobile.com/products/iphone-17-512gb-chinh-hang-vna/"),
]


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class DB:
    def __init__(self, path: str = DB_FILE, locked=None):
        self.path = path
        locked = locked or {}          # {domain: (tên shop, [link])} shop đã chốt cấu hình – không đụng link
        if os.path.exists(path):
            self._backup()
        self.con = sqlite3.connect(path, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)
        cols = [r[1] for r in self.con.execute("PRAGMA table_info(prices)")]
        if "vi_tri" not in cols:  # nâng cấp DB cũ
            self.con.execute("ALTER TABLE prices ADD COLUMN vi_tri INTEGER DEFAULT 0")
        self.con.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
        self.con.execute("CREATE TABLE IF NOT EXISTS shops (ten TEXT PRIMARY KEY, thu_tu INTEGER DEFAULT 0)")
        self.con.execute("INSERT OR IGNORE INTO shops(ten,thu_tu) VALUES('CellphoneS',0)")
        ver = self.con.execute("SELECT v FROM meta WHERE k='links_version'").fetchone()
        if self.con.execute("SELECT COUNT(*) FROM links").fetchone()[0] == 0 or not ver or int(ver[0]) < LINKS_VERSION:
            # Cập nhật danh sách link CellphoneS mặc định (giữ link đối thủ khác bạn đã thêm)
            # xoá toàn bộ link cũ của các shop có sẵn, nạp lại danh sách mới
            for dom in ("hoangphat360.vn", "cellphones.com.vn", "didongviet.vn", "minhtuanmobile.com", "24hstore.vn",
                        "fptshop.com.vn", "hoanghamobile.com"):
                if dom in locked:          # shop đã chốt cấu hình: giữ nguyên link
                    continue
                self.con.execute("DELETE FROM links WHERE url LIKE ?", (f"%{dom}%",))
            # Hoàng Phát 360 (shop của Duy Anh) luôn đứng đầu
            self.con.execute("INSERT OR IGNORE INTO shops(ten,thu_tu) VALUES('Hoàng Phát 360',"
                             "(SELECT COALESCE(MIN(thu_tu),0)-1 FROM shops))")
            for shop in ("CellphoneS", "Di Động Việt", "Minh Tuấn Mobile", "24hStore", "FPT Shop", "Hoàng Hà Mobile",
                         "Didong360", "Bạch Long Mobile"):
                self.con.execute("INSERT OR IGNORE INTO shops(ten,thu_tu) VALUES(?,(SELECT COALESCE(MAX(thu_tu),0)+1 FROM shops))", (shop,))
            self.con.executemany("INSERT OR IGNORE INTO links(doi_thu,url) VALUES(?,?)",
                                 [(sh, u) for sh, u in DEFAULT_LINKS if not any(d in u for d in locked)])
            self.con.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('links_version',?)", (str(LINKS_VERSION),))
            # Dọn dữ liệu sai của bản cũ (đọc nhầm bảng mô tả: "màu" là tên máy/dung lượng)
            self.con.execute("DELETE FROM prices WHERE mau LIKE 'iphone%' OR mau GLOB '*[0-9]GB*' "
                             "OR mau GLOB '*[0-9]TB*' OR mau GLOB '*[0-9] GB*' OR mau GLOB '*[0-9] TB*'")
        # Bạch Long: đã bỏ (thêm nhầm shop) -> xoá link, giá, tên shop
        self.con.execute("DELETE FROM links WHERE url LIKE '%bachlongstore.vn%'")
        self.con.execute("DELETE FROM prices WHERE doi_thu='Bạch Long'")
        self.con.execute("DELETE FROM shops WHERE ten='Bạch Long' AND NOT EXISTS (SELECT 1 FROM links WHERE doi_thu='Bạch Long')")
        # shop đã chốt cấu hình mà mất hết link (vd xoá data.db) -> nạp lại link đã chốt
        for dom, (shop, urls) in locked.items():
            if urls and not self.con.execute("SELECT 1 FROM links WHERE url LIKE ? LIMIT 1", (f"%{dom}%",)).fetchone():
                self.con.execute("INSERT OR IGNORE INTO shops(ten,thu_tu) VALUES(?,(SELECT COALESCE(MAX(thu_tu),0)+1 FROM shops))", (shop,))
                self.con.executemany("INSERT OR IGNORE INTO links(doi_thu,url) VALUES(?,?)", [(shop, u) for u in urls])
        # nút khác bị đọc nhầm thành màu (Di Động Việt bản 2.9.8)
        self.con.execute("DELETE FROM prices WHERE lower(mau) IN ('xem chi tiết','làm mới mã kiểm tra','đăng ký')")
        # trang chặn "Bạn thao tác quá nhanh!" bị lưu nhầm thành 1 model (Hoàng Hà)
        self.con.execute("DELETE FROM prices WHERE model LIKE '%THAO TÁC QUÁ NHANH%' OR model LIKE '%thao tác quá nhanh%' "
                         "OR model LIKE '%Thao tác quá nhanh%' OR model LIKE 'Bạn thao tác%'")
        # nhãn khuyến mãi bị đọc nhầm thành màu ở bản cũ
        self.con.execute("DELETE FROM prices WHERE lower(mau) LIKE '%flash%' OR lower(mau) LIKE '%sale%'")
        self.con.execute("DELETE FROM prices WHERE dung_luong IS NULL OR dung_luong=''")   # dòng thiếu dung lượng (bản cũ)
        self.con.commit()

    def _backup(self):
        """Giữ 1 bản sao lưu mỗi ngày, tối đa 7 bản."""
        bdir = os.path.join(os.path.dirname(self.path), "backup")
        os.makedirs(bdir, exist_ok=True)
        dst = os.path.join(bdir, "data_" + datetime.now().strftime("%Y%m%d") + ".db")
        if not os.path.exists(dst):
            try:
                shutil.copy2(self.path, dst)
            except Exception:
                pass
        files = sorted(f for f in os.listdir(bdir) if f.startswith("data_"))
        for f in files[:-7]:
            try:
                os.remove(os.path.join(bdir, f))
            except Exception:
                pass

    # ---------- shops (mỗi shop 1 tab) ----------
    def shops(self):
        # shop có link nhưng chưa có trong bảng shops -> thêm vào cuối
        for (t,) in self.con.execute("SELECT DISTINCT doi_thu FROM links WHERE doi_thu NOT IN (SELECT ten FROM shops)").fetchall():
            self.add_shop(t)
        return [r[0] for r in self.con.execute("SELECT ten FROM shops ORDER BY thu_tu, rowid")]

    def add_shop(self, ten):
        ten = (ten or "").strip()
        if ten:
            n = self.con.execute("SELECT COALESCE(MAX(thu_tu),0)+1 FROM shops").fetchone()[0]
            self.con.execute("INSERT OR IGNORE INTO shops(ten,thu_tu) VALUES(?,?)", (ten, n))
            self.con.commit()
        return ten

    def rename_shop(self, old, new):
        new = (new or "").strip()
        if not new or new == old:
            return
        self.con.execute("UPDATE shops SET ten=? WHERE ten=?", (new, old))
        self.con.execute("UPDATE links SET doi_thu=? WHERE doi_thu=?", (new, old))
        self.con.execute("UPDATE prices SET doi_thu=? WHERE doi_thu=?", (new, old))
        self.con.commit()

    def delete_shop(self, ten):
        self.con.execute("DELETE FROM links WHERE doi_thu=?", (ten,))
        self.con.execute("DELETE FROM shops WHERE ten=?", (ten,))
        self.con.commit()

    def move_shop(self, ten, step):
        lst = self.shops()
        if ten not in lst:
            return
        i = lst.index(ten)
        j = max(0, min(len(lst) - 1, i + step))
        lst.insert(j, lst.pop(i))
        for k, t in enumerate(lst):
            self.con.execute("UPDATE shops SET thu_tu=? WHERE ten=?", (k, t))
        self.con.commit()

    # ---------- links ----------
    def links(self, only_on=False):
        q = "SELECT * FROM links" + (" WHERE bat=1" if only_on else "") + " ORDER BY doi_thu, id"
        return [dict(r) for r in self.con.execute(q)]

    def add_link(self, doi_thu, url, ghi_chu=""):
        self.con.execute("INSERT OR IGNORE INTO links(doi_thu,url,ghi_chu) VALUES(?,?,?)",
                         (doi_thu, url.strip(), ghi_chu))
        self.con.commit()

    def update_link(self, link_id, **kw):
        cols = ", ".join(f"{k}=?" for k in kw)
        self.con.execute(f"UPDATE links SET {cols} WHERE id=?", (*kw.values(), link_id))
        self.con.commit()

    def delete_link(self, link_id):
        self.con.execute("DELETE FROM links WHERE id=?", (link_id,))
        self.con.commit()

    # ---------- scans ----------
    def start_scan(self):
        cur = self.con.execute("INSERT INTO scans(bat_dau) VALUES(?)", (now(),))
        self.con.commit()
        return cur.lastrowid

    def finish_scan(self, scan_id, so_dong, so_loi):
        self.con.execute("UPDATE scans SET ket_thuc=?, so_dong=?, so_loi=? WHERE id=?",
                         (now(), so_dong, so_loi, scan_id))
        self.con.commit()

    def mark_synced(self, scan_id):
        self.con.execute("UPDATE scans SET da_gui_sheet=1 WHERE id=?", (scan_id,))
        self.con.commit()

    def add_prices(self, scan_id, rows):
        t = now()
        self.con.executemany(
            "INSERT INTO prices(scan_id,doi_thu,model,dung_luong,mau,gia,trang_thai,url,thoi_gian,vi_tri)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            [(scan_id, r["doi_thu"], r["model"], r["dung_luong"], r["mau"], r["gia"],
              r["trang_thai"], r["url"], t, r.get("vi_tri", 0)) for r in rows])
        self.con.commit()

    def add_error(self, scan_id, url, loi):
        self.con.execute("INSERT INTO errors(scan_id,url,loi,thoi_gian) VALUES(?,?,?,?)",
                         (scan_id, url, loi, now()))
        self.con.commit()

    def last_scan(self):
        r = self.con.execute("SELECT * FROM scans WHERE ket_thuc IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
        return dict(r) if r else None

    def errors_of(self, scan_id):
        return [dict(r) for r in self.con.execute("SELECT * FROM errors WHERE scan_id=?", (scan_id,))]

    def latest_table(self, order=None):
        """Giá mới nhất của từng biến thể + giá lần quét trước đó (để so tăng/giảm)."""
        q = """
        WITH ranked AS (
            SELECT p.*, ROW_NUMBER() OVER (
                PARTITION BY doi_thu, model, dung_luong, mau ORDER BY scan_id DESC, id DESC) rn
            FROM prices p
        )
        SELECT a.doi_thu, a.model, a.dung_luong, a.mau, a.gia, a.trang_thai, a.url, a.thoi_gian, a.vi_tri,
               b.gia AS gia_truoc,
               (SELECT p2.gia FROM prices p2 WHERE p2.doi_thu=a.doi_thu AND p2.model=a.model
                  AND p2.dung_luong=a.dung_luong AND p2.mau=a.mau AND p2.gia IS NOT NULL
                ORDER BY p2.id DESC LIMIT 1) AS gia_gan_nhat
        FROM ranked a
        LEFT JOIN ranked b ON b.doi_thu=a.doi_thu AND b.model=a.model AND b.dung_luong=a.dung_luong
             AND b.mau=a.mau AND b.rn=2
        WHERE a.rn=1
          -- chỉ giữ màu có trong lần quét mới nhất của trang đó (màu cũ/sai không còn trên web thì ẩn)
          AND a.scan_id = (SELECT MAX(p3.scan_id) FROM prices p3 WHERE p3.doi_thu=a.doi_thu
                           AND p3.model=a.model AND p3.dung_luong=a.dung_luong)
        """
        rows = [dict(r) for r in self.con.execute(q)]
        rows.sort(key=lambda r: sort_key(r, order))
        return rows

    def history(self, doi_thu, model, dung_luong, mau, limit=200):
        q = """SELECT thoi_gian, gia, trang_thai FROM prices
               WHERE doi_thu=? AND model=? AND dung_luong=? AND mau=?
               ORDER BY id DESC LIMIT ?"""
        return [dict(r) for r in self.con.execute(q, (doi_thu, model, dung_luong, mau, limit))]

    def changes(self, days=30):
        """Các lần giá thay đổi trong N ngày gần đây."""
        q = """
        WITH x AS (
            SELECT p.*, LAG(gia) OVER (PARTITION BY doi_thu, model, dung_luong, mau ORDER BY id) AS gia_cu,
                        LAG(trang_thai) OVER (PARTITION BY doi_thu, model, dung_luong, mau ORDER BY id) AS tt_cu
            FROM prices p
        )
        SELECT thoi_gian, doi_thu, model, dung_luong, mau, gia_cu, gia, tt_cu, trang_thai FROM x
        WHERE (gia_cu IS NOT NULL AND (gia IS NOT gia_cu OR trang_thai IS NOT tt_cu))
          AND thoi_gian >= datetime('now','localtime', ?)
        ORDER BY id DESC
        """
        return [dict(r) for r in self.con.execute(q, (f"-{int(days)} days",))]


def cap_value(s: str) -> int:
    s = (s or "").upper()
    try:
        n = int("".join(ch for ch in s if ch.isdigit()) or 0)
    except ValueError:
        n = 0
    return n * 1024 if "TB" in s else n


MODEL_ORDER = ["Duo", "18 Pro Max", "18 Pro", "17 Pro Max", "17 Pro", "17"]


def model_rank(model: str, order=None) -> int:
    """Vị trí model theo thứ tự trong config (thu_tu_model); model lạ xếp cuối."""
    order = order or MODEL_ORDER
    m = " ".join(model.lower().replace("iphone", "").split())
    for i, o in enumerate(order):
        if m == " ".join(o.lower().replace("iphone", "").split()):
            return i
    return len(order)


def sort_key(r, order=None):
    return (model_rank(r["model"], order), r["model"], r["doi_thu"], cap_value(r["dung_luong"]),
            r.get("vi_tri") or 0, r["mau"])
