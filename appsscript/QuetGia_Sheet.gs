/**
 * QUÉT GIÁ iPHONE – bản Google Apps Script (chạy ngay trong Google Sheet)
 * Cùng cách đọc giá với tool QuetGiaIPhone.exe (bản 2.9.15) cho các shop đọc được bằng tải trang thường.
 *
 * Cách cài: Sheet -> Tiện ích mở rộng -> Apps Script -> dán toàn bộ file này -> Lưu -> tải lại Sheet
 *           -> menu "💲 Quét giá" -> "⚙ Cài đặt ban đầu" (cấp quyền 1 lần) -> "▶ Quét ngay".
 *
 * Các tab tự tạo:
 *   LINK      : Shop | Link | Bật          (sửa / thêm link ở đây)
 *   CAI_DAT   : Shop | Quét (tích chọn)    + thứ tự model, thứ tự màu từng model
 *   BANG_GIA  : bảng so sánh theo nhóm (Duo, 18 Pro Max, …), cột RẺ NHẤT
 *   GIA       : giá mới nhất từng dòng (dữ liệu thô)
 *   LICH_SU   : các lần giá thay đổi
 *
 * Giới hạn so với tool trên PC: Apps Script KHÔNG bấm được nút màu (không chạy JavaScript của web).
 * 24hStore, FPT Shop, Hoàng Hà Mobile đổi giá theo màu bằng JavaScript -> ở đây chỉ lấy được
 * 1 giá cho mỗi dung lượng (giá của màu web chọn sẵn), ghi cột "Giá chung".
 */

var OWN_SHOP = 'Hoàng Phát 360';
var TAB = { LINK: 'LINK', CFG: 'CAI_DAT', BOARD: 'BANG_GIA', DATA: 'GIA', HIST: 'LICH_SU' };
var MODEL_ORDER_DEFAULT = ['Duo', '18 Pro Max', '18 Pro', '17 Pro Max', '17 Pro', '17'];
var COLOR_ORDER_DEFAULT = [
  ['Duo', 'Trắng Ánh Sao|Star White|Trắng, Trời Đêm|Night Sky|Đêm'],
  ['18 Pro Max / 18 Pro', 'Đỏ Burgundy|Đỏ|Burgundy, Băng Thanh|Xanh Glacier|Glacier|Xanh, Bạc|Silver, Đen|Black'],
  ['17 Pro Max / 17 Pro', 'Cam Vũ Trụ|Cam|Orange, Xanh Đậm|Xanh Đen|Xanh|Blue, Bạc|Silver'],
  ['17', 'Đen|Black, Trắng|White, Xanh Lam Khói|Xanh Lam|Lam|Mist Blue, Tím Oải Hương|Tím|Lavender, Xanh Lá Xô Thơm|Xanh Lá|Xô Thơm|Sage']
];
var UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36';
var TIME_LIMIT_MS = 5 * 60 * 1000;          // Apps Script cho tối đa 6 phút mỗi lần chạy

/* ======================================================================= MENU */
function onOpen() {
  SpreadsheetApp.getUi().createMenu('💲 Quét giá')
    .addItem('▶ Quét ngay', 'quetNgay')
    .addSeparator()
    .addItem('⏱ Tự quét mỗi 15 phút', 'tuQuet15')
    .addItem('⏱ Tự quét mỗi 30 phút', 'tuQuet30')
    .addItem('⏱ Tự quét mỗi 1 giờ', 'tuQuet60')
    .addItem('⏹ Tắt tự quét', 'tatTuQuet')
    .addSeparator()
    .addItem('⚙ Cài đặt ban đầu (tạo tab + link mặc định)', 'caiDatBanDau')
    .addToUi();
}

function caiDatBanDau() {
  var ss = SpreadsheetApp.getActive();
  var sh = ss.getSheetByName(TAB.LINK);
  if (!sh) {
    sh = ss.insertSheet(TAB.LINK);
    sh.getRange(1, 1, 1, 3).setValues([['Shop', 'Link', 'Bật']]).setFontWeight('bold').setBackground('#374151').setFontColor('#fff');
    var rows = DEFAULT_LINKS.map(function (x) { return [x[0], x[1], true]; });
    sh.getRange(2, 1, rows.length, 3).setValues(rows);
    sh.getRange(2, 3, rows.length, 1).insertCheckboxes().check();
    sh.setFrozenRows(1); sh.setColumnWidth(1, 150); sh.setColumnWidth(2, 520);
  }
  var c = ss.getSheetByName(TAB.CFG);
  if (!c) {
    c = ss.insertSheet(TAB.CFG);
    var shops = [];
    DEFAULT_LINKS.forEach(function (x) { if (shops.indexOf(x[0]) < 0) shops.push(x[0]); });
    c.getRange(1, 1, 1, 2).setValues([['Shop', 'Quét']]).setFontWeight('bold').setBackground('#374151').setFontColor('#fff');
    c.getRange(2, 1, shops.length, 2).setValues(shops.map(function (s) { return [s, true]; }));
    c.getRange(2, 2, shops.length, 1).insertCheckboxes().check();
    c.getRange(1, 4, 1, 2).setValues([['Thứ tự model', '']]).setFontWeight('bold').setBackground('#374151').setFontColor('#fff');
    c.getRange(2, 4).setValue(MODEL_ORDER_DEFAULT.join(', '));
    c.getRange(4, 4, 1, 2).setValues([['Model', 'Thứ tự màu (dấu | = tên khác của cùng màu)']]).setFontWeight('bold').setBackground('#374151').setFontColor('#fff');
    c.getRange(5, 4, COLOR_ORDER_DEFAULT.length, 2).setValues(COLOR_ORDER_DEFAULT);
    c.setColumnWidth(1, 160); c.setColumnWidth(4, 180); c.setColumnWidth(5, 640);
  }
  [TAB.BOARD, TAB.DATA, TAB.HIST].forEach(function (n) { if (!ss.getSheetByName(n)) ss.insertSheet(n); });
  var h = ss.getSheetByName(TAB.HIST);
  if (h.getLastRow() === 0) h.appendRow(['Thời gian', 'Shop', 'Model', 'Dung lượng', 'Màu', 'Giá cũ', 'Giá mới', 'Trạng thái']);
  SpreadsheetApp.getActive().toast('Đã tạo các tab. Bấm menu 💲 Quét giá → ▶ Quét ngay', 'Quét giá', 6);
}

function tuQuet15() { datLich_(15); }
function tuQuet30() { datLich_(30); }
function tuQuet60() { datLich_(60); }
function datLich_(phut) {
  tatTuQuet(true);
  var b = ScriptApp.newTrigger('quetTuDong').timeBased();
  if (phut >= 60) b.everyHours(1); else b.everyMinutes(phut);
  b.create();
  SpreadsheetApp.getActive().toast('Đã bật tự quét mỗi ' + phut + ' phút', 'Quét giá', 5);
}
function tatTuQuet(silent) {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'quetTuDong') ScriptApp.deleteTrigger(t);
  });
  if (silent !== true) SpreadsheetApp.getActive().toast('Đã tắt tự quét', 'Quét giá', 4);
}
function quetTuDong() { quetNgay(true); }

/* ======================================================================= QUÉT */
function quetNgay(auto) {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) { if (auto !== true) SpreadsheetApp.getActive().toast('Đang quét rồi…', 'Quét giá', 4); return; }
  try { quet_(auto === true); } finally { lock.releaseLock(); }
}

function quet_(auto) {
  var t0 = Date.now();
  var ss = SpreadsheetApp.getActive();
  if (!ss.getSheetByName(TAB.LINK)) caiDatBanDau();
  loadColorConfig_();
  var skip = shopsKhongQuet_();
  var links = ss.getSheetByName(TAB.LINK).getDataRange().getValues().slice(1)
    .filter(function (r) { return r[0] && r[1] && r[2] !== false && skip.indexOf(String(r[0])) < 0; })
    .map(function (r) { return { shop: String(r[0]).trim(), url: String(r[1]).trim() }; });
  if (!auto) ss.toast('Đang quét ' + links.length + ' link…', 'Quét giá', 5);

  // Haravan (Hoàng Phát 360): 1 file JSON cho mỗi sản phẩm, gom mã biến thể đã dán
  var jobs = [], seenJson = {}, linked = {};
  links.forEach(function (l) {
    var p = parserFor_(l.url);
    if (!p) return;
    if (p.json) {
      var ju = haravanJsonUrl_(l.url), vid = (l.url.match(/[?&]variant=(\d+)/) || [])[1];
      linked[ju] = linked[ju] || {};
      if (vid) linked[ju][vid] = true;
      if (seenJson[ju]) return;
      seenJson[ju] = true;
      jobs.push({ shop: l.shop, url: l.url, fetch: ju, p: p });
    } else {
      jobs.push({ shop: l.shop, url: l.url, fetch: l.url, p: p });
    }
  });

  var rows = [], errors = [];
  // shop hay chặn khi vào nhanh (Hoàng Hà) -> tải lần lượt, nghỉ giữa 2 trang; các shop khác tải song song
  var slow = jobs.filter(function (j) { return j.p.slow; }), fast = jobs.filter(function (j) { return !j.p.slow; });
  for (var i = 0; i < fast.length; i += 12) {
    if (Date.now() - t0 > TIME_LIMIT_MS) { errors.push('Hết giờ chạy – bỏ bớt link'); break; }
    var batch = fast.slice(i, i + 12);
    var resp = UrlFetchApp.fetchAll(batch.map(function (j) { return req_(j.fetch); }));
    batch.forEach(function (j, k) { handle_(j, resp[k], rows, errors, linked); });
  }
  slow.forEach(function (j) {
    if (Date.now() - t0 > TIME_LIMIT_MS) return;
    Utilities.sleep(j.p.slow);
    handle_(j, UrlFetchApp.fetch(j.fetch, req_(j.fetch)), rows, errors, linked);
  });

  var n = saveRows_(rows);
  buildBoard_();
  var msg = 'Xong: ' + n + ' giá, ' + errors.length + ' lỗi – ' + Math.round((Date.now() - t0) / 1000) + ' giây';
  if (errors.length) Logger.log(errors.join('\n'));
  ss.getSheetByName(TAB.BOARD).getRange('A1').setNote(msg + (errors.length ? '\n\nLỗi:\n' + errors.slice(0, 30).join('\n') : ''));
  if (!auto) ss.toast(msg, 'Quét giá', 8);
}

function req_(u) {
  return { url: u, muteHttpExceptions: true, followRedirects: true,
           headers: { 'User-Agent': UA, 'Accept-Language': 'vi-VN,vi;q=0.9,en;q=0.8' } };
}

var BLOCK_RE = /thao tác quá nhanh|quá nhiều yêu cầu|too many requests|access denied|just a moment|verify you are human|attention required|request blocked/i;

function handle_(j, r, rows, errors, linked) {
  for (var attempt = 0; attempt < 3; attempt++) {
    var code = r.getResponseCode(), body = r.getContentText('UTF-8');
    var blocked = code === 429 || (code === 200 && BLOCK_RE.test(body.slice(0, 20000)) && !/<h1[^>]*>\s*(?:Điện thoại\s*)?iPhone/i.test(body));
    if (!blocked) break;
    Utilities.sleep(8000 * (attempt + 1));
    r = UrlFetchApp.fetch(j.fetch, req_(j.fetch));
  }
  if (code !== 200) { errors.push(j.url + ' – HTTP ' + code); return; }
  var sp;
  try {
    sp = j.p.json ? haravanParse_(JSON.parse(body), j.url, linked[j.fetch]) : j.p.parse(body);
  } catch (e) { errors.push(j.url + ' – ' + e); return; }
  if (BLOCK_RE.test(sp.model || '')) { errors.push(j.url + ' – web báo thao tác quá nhanh'); return; }
  if (!sp.cap) { var m = j.url.match(/(\d+)\s*-?(gb|tb)\b/i); sp.cap = m ? (m[1] + m[2]).toUpperCase() : '256GB'; }
  if (!sp.colors.length) { errors.push(j.url + ' – không đọc được giá'); return; }
  sp.colors.forEach(function (c, k) {
    rows.push({ shop: j.shop, model: sp.model, cap: sp.cap, mau: c.ten, gia: c.gia || null, tt: c.tt, url: j.url, pos: k });
  });
}

function shopsKhongQuet_() {
  var c = SpreadsheetApp.getActive().getSheetByName(TAB.CFG);
  if (!c) return [];
  return c.getRange(2, 1, Math.max(1, c.getLastRow() - 1), 2).getValues()
    .filter(function (r) { return r[0] && r[1] === false; }).map(function (r) { return String(r[0]); });
}

/* ======================================================================= LƯU */
function key_(r) { return [r.shop, r.model, r.cap, r.mau].join('¦'); }

function saveRows_(rows) {
  var ss = SpreadsheetApp.getActive(), sh = ss.getSheetByName(TAB.DATA), hist = ss.getSheetByName(TAB.HIST);
  var head = ['Shop', 'Model', 'Dung lượng', 'Màu', 'Giá', 'Trạng thái', 'Giá trước', 'Giá gần nhất', 'Cập nhật', 'Link', 'Vị trí'];
  var old = {};
  if (sh.getLastRow() > 1) {
    sh.getRange(2, 1, sh.getLastRow() - 1, head.length).getValues().forEach(function (v) {
      old[[v[0], v[1], v[2], v[3]].join('¦')] = { gia: v[4] || null, tt: v[5], last: v[7] || null, row: v };
    });
  }
  var now = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'dd/MM/yyyy HH:mm');
  var uniq = {}, scannedPages = {};
  rows.forEach(function (r) { uniq[key_(r)] = r; scannedPages[[r.shop, r.model, r.cap].join('¦')] = true; });
  var out = [], changes = [];
  Object.keys(uniq).forEach(function (k) {
    var r = uniq[k], o = old[k];
    var last = r.gia || (o && (o.gia || o.last)) || null;
    var truoc = o ? o.gia : null;
    if (o && (o.gia !== r.gia || o.tt !== r.tt)) changes.push([now, r.shop, r.model, r.cap, r.mau, o.gia || '', r.gia || '', r.tt]);
    out.push([r.shop, r.model, r.cap, r.mau, r.gia || '', r.tt, (o && o.gia !== r.gia) ? (truoc || '') : (o ? o.row[6] : ''),
              last || '', now, r.url, r.pos]);
  });
  // giữ dòng cũ của trang không quét lần này (shop bỏ tích, lỗi tải…) – bỏ màu cũ của trang vừa quét
  Object.keys(old).forEach(function (k) {
    if (uniq[k]) return;
    var v = old[k].row;
    if (!scannedPages[[v[0], v[1], v[2]].join('¦')]) out.push(v);
  });
  sh.clearContents();
  sh.getRange(1, 1, 1, head.length).setValues([head]).setFontWeight('bold');
  if (out.length) {
    sh.getRange(2, 1, out.length, head.length).setValues(out);
    sh.getRange(2, 5, out.length, 1).setNumberFormat('#,##0');
    sh.getRange(2, 7, out.length, 2).setNumberFormat('#,##0');
  }
  if (changes.length) hist.getRange(hist.getLastRow() + 1, 1, changes.length, changes[0].length).setValues(changes);
  return Object.keys(uniq).length;
}

/* ======================================================================= BẢNG SO SÁNH */
var MODEL_ORDER = MODEL_ORDER_DEFAULT.slice(), MODEL_COLORS = {}, MODEL_DISPLAY = {};

function low_(s) { return String(s || '').normalize('NFC').toLowerCase().trim(); }
function modelKey_(m) { return low_(m).replace(/iphone/g, '').split(/\s+/).filter(String).join(' '); }

function loadColorConfig_() {
  var spec = COLOR_ORDER_DEFAULT, c = SpreadsheetApp.getActive().getSheetByName(TAB.CFG);
  if (c && c.getLastRow() >= 5) {
    var mo = String(c.getRange(2, 4).getValue() || '');
    if (mo) MODEL_ORDER = mo.split(',').map(function (x) { return x.trim(); }).filter(String);
    var v = c.getRange(5, 4, Math.max(1, c.getLastRow() - 4), 2).getValues().filter(function (r) { return r[0] && r[1]; });
    if (v.length) spec = v;
  }
  MODEL_COLORS = {}; MODEL_DISPLAY = {};
  spec.forEach(function (r) {
    var lst = [], disp = [];
    String(r[1]).split(',').forEach(function (it) {
      var raw = it.split('|').map(function (x) { return x.trim(); }).filter(String);
      if (raw.length) { lst.push(raw.map(low_)); disp.push(raw[0]); }
    });
    String(r[0]).split('/').forEach(function (k) { if (k.trim()) { MODEL_COLORS[modelKey_(k)] = lst; MODEL_DISPLAY[modelKey_(k)] = disp; } });
  });
}

function colorRank_(name, model) {
  var n = low_(name), lst = MODEL_COLORS[modelKey_(model)];
  if (!lst) return 99;
  for (var pass = 0; pass < 2; pass++)
    for (var i = 0; i < lst.length; i++)
      for (var a = 0; a < lst[i].length; a++)
        if ((pass === 0 && n.indexOf(lst[i][a]) === 0) || (pass === 1 && n.indexOf(lst[i][a]) >= 0)) return i;
  return lst.length;
}
function canonColor_(name, model) {
  var lst = MODEL_COLORS[modelKey_(model)];
  if (lst) { var i = colorRank_(name, model); if (i < lst.length) return MODEL_DISPLAY[modelKey_(model)][i]; }
  return String(name).replace(/\s+/g, ' ').trim();
}
function modelRank_(m) {
  var k = modelKey_(m);
  for (var i = 0; i < MODEL_ORDER.length; i++) if (modelKey_(MODEL_ORDER[i]) === k) return i;
  return 99;
}
function capValue_(s) { var n = parseInt(String(s).replace(/\D/g, ''), 10) || 0; return /TB/i.test(s) ? n * 1024 : n; }

function buildBoard_() {
  var ss = SpreadsheetApp.getActive(), data = ss.getSheetByName(TAB.DATA), sh = ss.getSheetByName(TAB.BOARD);
  loadColorConfig_();
  var vals = data.getLastRow() > 1 ? data.getRange(2, 1, data.getLastRow() - 1, 11).getValues() : [];
  var shopOrder = [];
  ss.getSheetByName(TAB.LINK).getRange(2, 1, Math.max(1, ss.getSheetByName(TAB.LINK).getLastRow() - 1), 1).getValues()
    .forEach(function (r) { if (r[0] && shopOrder.indexOf(String(r[0])) < 0) shopOrder.push(String(r[0])); });
  var models = {};
  vals.forEach(function (v) {
    var r = { shop: v[0], model: v[1], cap: v[2], mau: canonColor_(v[3], v[1]), gia: v[4] || null, tt: v[5],
              truoc: v[6] || null, last: v[7] || null, pos: v[10] || 0 };
    var g = models[r.model] = models[r.model] || { model: r.model, shops: {}, caps: {} };
    var s = g.shops[r.shop] = g.shops[r.shop] || {};
    if (!(r.mau in s)) s[r.mau] = r.pos;
    g.caps[r.cap] = true;
    g[r.shop + '¦' + r.cap + '¦' + r.mau] = r;
  });
  var list = Object.keys(models).map(function (k) { return models[k]; })
    .sort(function (a, b) { return modelRank_(a.model) - modelRank_(b.model) || (a.model < b.model ? -1 : 1); });

  sh.clear(); sh.clearFormats();
  var grid = [], fmts = [];                          // fmts: {r,c,rows,cols,fn}
  var row = 1, maxCol = 1;
  list.forEach(function (g) {
    var shops = Object.keys(g.shops).sort(function (a, b) {
      var ia = shopOrder.indexOf(a), ib = shopOrder.indexOf(b); return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
    });
    var cols = [];                                  // [{shop, mau}]
    shops.forEach(function (s) {
      Object.keys(g.shops[s]).sort(function (a, b) { return colorRank_(a, g.model) - colorRank_(b, g.model) || g.shops[s][a] - g.shops[s][b]; })
        .forEach(function (m) { cols.push({ shop: s, mau: m }); });
    });
    var caps = Object.keys(g.caps).sort(function (a, b) { return capValue_(a) - capValue_(b); });
    var width = cols.length + 2;
    maxCol = Math.max(maxCol, width);
    // tiêu đề nhóm
    grid.push({ r: row, vals: [g.model.toUpperCase()] }); fmts.push({ r: row, c: 1, n: 1, w: width, t: 'title' }); row++;
    // hàng shop
    var shopRow = ['Dung lượng'], c0 = 2;
    shops.forEach(function (s) {
      var n = cols.filter(function (x) { return x.shop === s; }).length;
      shopRow.push(s === OWN_SHOP ? '★ ' + s : s);
      for (var i = 1; i < n; i++) shopRow.push('');
      fmts.push({ r: row, c: c0, n: 1, w: n, t: s === OWN_SHOP ? 'own' : 'shop' });
      c0 += n;
    });
    shopRow.push('RẺ NHẤT');
    grid.push({ r: row, vals: shopRow }); fmts.push({ r: row, c: 1, n: 2, w: 1, t: 'caphead' }); fmts.push({ r: row, c: width, n: 2, w: 1, t: 'best' });
    row++;
    grid.push({ r: row, vals: [''].concat(cols.map(function (x) { return x.mau.toUpperCase(); })).concat(['']) });
    fmts.push({ r: row, c: 2, n: 1, w: cols.length, t: 'color' }); row++;
    caps.forEach(function (cap) {
      var line = [cap], best = null, bestShops = [], prices = [], rowFmt = [];
      cols.forEach(function (x, i) {
        var r = g[x.shop + '¦' + cap + '¦' + x.mau];
        if (!r) { line.push('–'); return; }
        var ok = r.tt === 'Còn hàng', v = r.gia || r.last;
        if (!v) { line.push(ok ? '–' : r.tt); rowFmt.push({ c: i + 2, t: 'out' }); return; }
        line.push(v);
        if (!ok) rowFmt.push({ c: i + 2, t: 'out' });
        else {
          if (r.truoc && r.gia && r.truoc !== r.gia) rowFmt.push({ c: i + 2, t: r.gia > r.truoc ? 'up' : 'down' });
          prices.push({ v: v, shop: x.shop, c: i + 2 });
        }
      });
      var shopsWithPrice = {};
      prices.forEach(function (p) { shopsWithPrice[p.shop] = true; });
      var mins = prices.length ? Math.min.apply(null, prices.map(function (p) { return p.v; })) : null;
      var allSame = prices.every(function (p) { return p.v === mins; });
      if (mins && Object.keys(shopsWithPrice).length > 1 && !allSame) {
        prices.forEach(function (p) { if (p.v === mins) { rowFmt.push({ c: p.c, t: 'min' }); if (bestShops.indexOf(p.shop) < 0) bestShops.push(p.shop); } });
        line.push(Utilities.formatString('%s  %s', fmtMoney_(mins), bestShops.join(', ')));
      } else line.push('');
      grid.push({ r: row, vals: line });
      fmts.push({ r: row, c: 1, n: 1, w: width, t: 'cells', extra: rowFmt });
      row++;
    });
    row++;                                          // 1 dòng trống giữa các nhóm
  });
  if (!grid.length) { sh.getRange(1, 1).setValue('Chưa có giá – menu 💲 Quét giá → ▶ Quét ngay'); return; }
  var all = [];
  for (var r = 1; r < row; r++) { var a = []; for (var c = 0; c < maxCol; c++) a.push(''); all.push(a); }
  grid.forEach(function (g) { g.vals.forEach(function (v, i) { all[g.r - 1][i] = v; }); });
  var bg = all.map(function (r) { return r.map(function () { return null; }); });
  var fc = all.map(function (r) { return r.map(function () { return '#111827'; }); });
  var fw = all.map(function (r) { return r.map(function () { return 'normal'; }); });
  var fs = all.map(function (r) { return r.map(function () { return 11; }); });
  var al = all.map(function (r) { return r.map(function () { return 'center'; }); });
  function paint(r, c, n, w, b, f, wt, size) {
    for (var i = 0; i < n; i++) for (var j = 0; j < w; j++) {
      var R = r - 1 + i, C = c - 1 + j;
      if (b !== undefined) bg[R][C] = b; if (f) fc[R][C] = f; if (wt) fw[R][C] = wt; if (size) fs[R][C] = size;
    }
  }
  var merges = [];
  fmts.forEach(function (f) {
    if (f.t === 'title') { paint(f.r, f.c, 1, f.w, '#374151', '#ffffff', 'bold', 13); al[f.r - 1][0] = 'left'; merges.push([f.r, f.c, 1, f.w]); }
    else if (f.t === 'shop') { paint(f.r, f.c, 1, f.w, '#6b7280', '#ffffff', 'bold'); if (f.w > 1) merges.push([f.r, f.c, 1, f.w]); }
    else if (f.t === 'own') { paint(f.r, f.c, 1, f.w, '#2563eb', '#ffffff', 'bold'); if (f.w > 1) merges.push([f.r, f.c, 1, f.w]); }
    else if (f.t === 'caphead') { paint(f.r, f.c, 2, 1, '#f3f4f6', null, 'bold'); merges.push([f.r, f.c, 2, 1]); }
    else if (f.t === 'best') { paint(f.r, f.c, 2, 1, '#16a34a', '#ffffff', 'bold'); merges.push([f.r, f.c, 2, 1]); }
    else if (f.t === 'color') paint(f.r, f.c, 1, f.w, '#f3f4f6', '#4b5563', 'bold', 9);
    else if (f.t === 'cells') {
      paint(f.r, 1, 1, 1, '#f9fafb', null, 'bold');
      paint(f.r, f.c + f.w - 1, 1, 1, '#e8f6ec', '#15803d', 'bold');
      (f.extra || []).forEach(function (e) {
        if (e.t === 'out') paint(f.r, e.c, 1, 1, undefined, '#dc2626', 'bold');
        else if (e.t === 'up') paint(f.r, e.c, 1, 1, '#fde3e3');
        else if (e.t === 'down') paint(f.r, e.c, 1, 1, '#dcf3e3');
        else if (e.t === 'min') paint(f.r, e.c, 1, 1, '#bbf7d0', '#14532d', 'bold');
      });
    }
  });
  var rg = sh.getRange(1, 1, all.length, maxCol);
  rg.setValues(all).setFontFamily('Arial').setVerticalAlignment('middle').setNumberFormat('#,##0')
    .setBackgrounds(bg).setFontColors(fc).setFontWeights(fw).setFontSizes(fs).setHorizontalAlignments(al);
  merges.forEach(function (m) { sh.getRange(m[0], m[1], m[2], m[3]).merge(); });
  sh.setFrozenColumns(1);
  sh.setColumnWidth(1, 110);
  for (var k = 2; k <= maxCol; k++) sh.setColumnWidth(k, 118);
  sh.setColumnWidth(maxCol, 230);
}

function fmtMoney_(v) { return String(v).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }
var DEFAULT_LINKS = [
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-256gb-chinh-hang?variant=1174400356"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-256gb-chinh-hang?variant=1174400355"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-512gb-chinh-hang?variant=1174402250"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-512gb-chinh-hang?variant=1174402249"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-1tb-chinh-hang?variant=1174402551"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-1tb-chinh-hang?variant=1174402550"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-2tb-chinh-hang?variant=1174402683"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-duo-2tb-chinh-hang?variant=1174402682"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-256gb?variant=1174369392"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-256gb?variant=1174397125"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-256gb?variant=1174397126"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-256gb?variant=1174397127"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-512gb?variant=1174369408"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-512gb?variant=1174397268"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-512gb?variant=1174397269"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-512gb?variant=1174397270"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-1tb?variant=1177352984"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-1tb?variant=1177352985"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-1tb?variant=1177352982"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-1tb?variant=1177352983"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-2tb?variant=1177353207"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-2tb?variant=1177353206"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-2tb?variant=1177353208"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-max-2tb?variant=1177353205"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-256gb?variant=1174369388"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-256gb?variant=1174397419"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-256gb?variant=1174397420"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-256gb?variant=1174397421"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-512gb?variant=1174369389"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-512gb?variant=1174397934"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-512gb?variant=1174397935"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-512gb?variant=1174397936"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-1tb?variant=1174369390"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-1tb?variant=1174398327"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-1tb?variant=1174398328"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-1tb?variant=1174398329"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-2tb-chinh-hang?variant=1174398418"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-2tb-chinh-hang?variant=1174398419"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-2tb-chinh-hang?variant=1174398420"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-18-pro-2tb-chinh-hang?variant=1174398421"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-max-256gb-vn-a?variant=1158951235"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-max-512gb-vn-a?variant=1161342109"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-max-1tb-vn-a?variant=1161342363"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-max-2tb-vn-a?variant=1161342473"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-256gb-vn-a?variant=1158960110"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-512gb-vn-a?variant=1158960605"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-pro-1tb-vn-a?variant=1158960934"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-256gb-vn-a?variant=1158970105"],
  ["Hoàng Phát 360", "https://hoangphat360.vn/products/iphone-17-512gb-vn-a?variant=1158970242"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-duo-256gb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-duo-512gb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-duo-1tb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-duo-2tb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-18-pro-max.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-18-pro-max-512gb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-18-pro-max-1tb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-18-pro-max-2tb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-18-pro.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-18-pro-512gb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-18-pro-1tb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-18-pro-2tb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-17-pro-max.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-17-pro-max-512gb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-17-pro-max-1tb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-17-pro-max-2tb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-17-pro.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-17-pro-512gb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-17-pro-1tb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-17-256gb.html"],
  ["CellphoneS", "https://cellphones.com.vn/iphone-17-512gb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-duo.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-duo-512gb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-duo-1tb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-duo-2tb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-max.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-max-512gb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-max-1tb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-max-2tb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-512gb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-1tb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-18-pro-2tb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-max-256gb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-max-512gb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-max-2tb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-256gb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-512gb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-pro-1tb.html"],
  ["Di Động Việt", "https://didongviet.vn/dien-thoai/iphone-17-256gb.html"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-duo/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-duo-512gb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-duo-1tb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-duo-2tb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-max/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-max-512gb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-max-1tb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-max-2tb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-512gb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-1tb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-18-pro-2tb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-max/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-max-512gb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-max-1tb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-max-2tb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-512gb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-pro-1tb/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-25091002335142/"],
  ["Minh Tuấn Mobile", "https://minhtuanmobile.com/iphone-17-512gb-25091002375661/"],
  ["24hStore", "https://24hstore.vn/iphone-duo/iphone-duo-256gb-p12570"],
  ["24hStore", "https://24hstore.vn/iphone-duo/iphone-duo-512gb-p12571"],
  ["24hStore", "https://24hstore.vn/iphone-duo/iphone-duo-1tb-p12572"],
  ["24hStore", "https://24hstore.vn/iphone-duo/iphone-duo-2tb-p12573"],
  ["24hStore", "https://24hstore.vn/iphone-18-pro-max/iphone-18-pro-max-256gb-p12566"],
  ["24hStore", "https://24hstore.vn/iphone-18-pro-max/iphone-18-pro-max-512gb-p12567"],
  ["24hStore", "https://24hstore.vn/iphone-18-pro-max/iphone-18-pro-max-1tb-p12568"],
  ["24hStore", "https://24hstore.vn/iphone-18-pro-max/iphone-18-pro-max-2tb-p12569"],
  ["24hStore", "https://24hstore.vn/iphone-18-pro/iphone-18-pro-256gb-p12562"],
  ["24hStore", "https://24hstore.vn/iphone-18-pro/iphone-18-pro-512gb-p12563"],
  ["24hStore", "https://24hstore.vn/iphone-18-pro/iphone-18-pro-1tb-p12564"],
  ["24hStore", "https://24hstore.vn/iphone-18-pro/iphone-18-pro-2tb-p12565"],
  ["24hStore", "https://24hstore.vn/iphone-17-pro-max/iphone-17-pro-max-256gb-p11584"],
  ["24hStore", "https://24hstore.vn/iphone-17-pro-max/iphone-17-pro-max-512gb-p11585"],
  ["24hStore", "https://24hstore.vn/iphone-17-pro-max/iphone-17-pro-max-1tb-p11586"],
  ["24hStore", "https://24hstore.vn/iphone-17-pro-max/iphone-17-pro-max-2tb-p11587"],
  ["24hStore", "https://24hstore.vn/iphone-17-pro/iphone-17-pro-256gb-p11588"],
  ["24hStore", "https://24hstore.vn/iphone-17-pro/iphone-17-pro-512gb-p11589"],
  ["24hStore", "https://24hstore.vn/iphone-17-pro/iphone-17-pro-1tb-p11590"],
  ["24hStore", "https://24hstore.vn/iphone-17/iphone-17-256gb-p11591"],
  ["24hStore", "https://24hstore.vn/iphone-17/iphone-17-512gb-p11592"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-duo?sku=00930751"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-duo?sku=00930753"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-duo?sku=00930755"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-duo?sku=00930757"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro-max?sku=00930830"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro-max?sku=00930834"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro-max?sku=00930838"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro-max?sku=00930842"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro?sku=00930910"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro?sku=00930914"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro?sku=00930918"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-18-pro?sku=00932222"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-max-256gb?sku=00921799"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-max-512gb?sku=00921803"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-max-1tb?sku=00921807"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-max-2tb?sku=00921956"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-256gb?sku=00921741"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-512gb?sku=00921745"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-pro-1tb?sku=00921749"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-256gb?sku=00921653"],
  ["FPT Shop", "https://fptshop.com.vn/dien-thoai/iphone-17-512gb?sku=00921658"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-duo"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-duo-512gb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-duo-1tb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-duo-2tb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-max"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-max-512gb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-max-1tb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-max-2tb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-512gb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-1tb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-18-pro-2tb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-max"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-max-512gb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-max-1tb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-max-2tb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-512gb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-pro-1tb"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17"],
  ["Hoàng Hà Mobile", "https://hoanghamobile.com/dien-thoai/iphone-17-512gb"]
];
/* ======================================================================= BỘ ĐỌC GIÁ
 * Chép từ tool PC (core/parsers.py – cấu hình đã chốt) sang JavaScript. */
var PRICE_RE = /^\d{1,3}(?:[.,]\d{3}){2,}\s*[đ₫]$/;
var NOT_COLOR = /flash|sale|giá sốc|online|độc quyền|trả góp|giảm|ưu đãi|%|hot|mới về|chính hãng|bảo hành/i;
var OUT_RE = /(giá liên hệ|liên hệ|hết hàng|tạm hết|ngừng kinh doanh|đặt trước|sắp về|sắp có hàng|ngừng bán)/i;
var CAP_RE = /(\d+)\s?(GB|TB)\b/i;

var ENT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', agrave: 'à', aacute: 'á', acirc: 'â', atilde: 'ã',
  egrave: 'è', eacute: 'é', ecirc: 'ê', igrave: 'ì', iacute: 'í', ograve: 'ò', oacute: 'ó', ocirc: 'ô', otilde: 'õ',
  ugrave: 'ù', uacute: 'ú', yacute: 'ý', Agrave: 'À', Aacute: 'Á', Acirc: 'Â', Atilde: 'Ã', Egrave: 'È', Eacute: 'É',
  Ecirc: 'Ê', Igrave: 'Ì', Iacute: 'Í', Ograve: 'Ò', Oacute: 'Ó', Ocirc: 'Ô', Otilde: 'Õ', Ugrave: 'Ù', Uacute: 'Ú',
  Yacute: 'Ý', ndash: '–', mdash: '—', hellip: '…', times: '×', rsquo: '’', lsquo: '‘', rdquo: '”', ldquo: '“' };
function unescape_(s) {
  return String(s).replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, function (m, e) {
    if (e[0] === '#') return String.fromCodePoint(e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10));
    return ENT.hasOwnProperty(e) ? ENT[e] : m;
  });
}
function clean_(s) { return unescape_(s).replace(/\s+/g, ' ').trim(); }

function textTokens_(html) {
  html = html.replace(/<script\b[\s\S]*?<\/script>/gi, ' ').replace(/<style\b[\s\S]*?<\/style>/gi, ' ').replace(/<!--[\s\S]*?-->/g, ' ');
  return html.split(/<[^>]+>/).map(clean_).filter(String);
}
function money_(s) { return parseInt(String(s).replace(/\D/g, ''), 10) || 0; }
function cap1_(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

function splitCap_(title) {
  var t = String(title).replace(/\s+/g, ' ').trim();
  var i = t.toLowerCase().indexOf('iphone');
  if (i > 0) t = t.slice(i);
  var m = CAP_RE.exec(t);
  var cap = m ? (m[1] + m[2]).toUpperCase() : '';
  var model = m ? t.slice(0, m.index) : t;
  model = model.split(/[|(\[–]| - |chính hãng|vn\/a|cũ|like new/i)[0].replace(/\s+/g, ' ').replace(/^[\s-]+|[\s-]+$/g, '');
  if (model.toLowerCase().indexOf('iphone') === 0) {
    var words = model.slice(6).split(' ').filter(String).map(function (w) {
      var alpha = /^[A-Za-zÀ-ỹ]+$/.test(w);
      return alpha && (w === w.toUpperCase() || w === w.toLowerCase()) ? cap1_(w.toLowerCase()) : w;
    });
    model = ['iPhone'].concat(words).join(' ');
  }
  return [model, cap];
}
function h1_(html) {
  var m = /<h1[^>]*>([\s\S]*?)<\/h1>/i.exec(html);
  return m ? clean_(m[1].replace(/<[^>]+>/g, '')) : '';
}
function status_(x) { return cap1_(x); }

/* ---------------- CellphoneS: neo theo ảnh màu alt="<tên máy>-<Màu>", giá trong nút màu */
function parseCellphoneS_(html) {
  var title = h1_(html), titleFull = title;
  title = title.split('|')[0].trim();
  var mc = splitCap_(title), res = { model: mc[0], cap: mc[1], colors: [] };
  var bases = [titleFull.replace(/\s+/g, ' ').trim().toLowerCase(), title.toLowerCase(), mc[0].replace(/\s+/g, ' ').trim().toLowerCase()];
  var anchors = [], seen = {}, re = /<img\b[^>]*?\balt="([^"]*)"[^>]*>/gi, m;
  while ((m = re.exec(html))) {
    var a = clean_(m[1]);
    var k = a.lastIndexOf('-');
    if (k < 0) continue;
    var pre = a.slice(0, k), col = a.slice(k + 1).trim();
    if (/ $/.test(pre) || bases.indexOf(pre.replace(/\s+/g, ' ').trim().toLowerCase()) < 0 || !col || col.length > 30
        || /^\d+$/.test(col) || NOT_COLOR.test(col) || seen[col]) continue;
    seen[col] = true;
    anchors.push([m.index, m.index + m[0].length, col]);
  }
  if (anchors.length) {
    anchors.forEach(function (an, i) {
      var stop = i + 1 < anchors.length ? anchors[i + 1][0] : an[1] + 3000;
      var toks = textTokens_(html.slice(an[1], stop)).slice(0, 8);
      var c = { ten: an[2], gia: null, tt: 'Còn hàng' };
      for (var j = 0; j < toks.length; j++) {
        var t = toks[j];
        if (c.gia === null && PRICE_RE.test(t)) c.gia = money_(t);
        else if (OUT_RE.test(t) && t.length < 30) { c.tt = status_(t); break; }
        else if (/khuyến mãi|ưu đãi/i.test(t)) break;
      }
      if (c.gia === null && c.tt === 'Còn hàng') c.tt = 'Không hiện giá';
      res.colors.push(c);
    });
    return res;
  }
  // dự phòng: chuỗi chữ sau "Màu sắc"
  var t = textTokens_(html), best = [];
  t.forEach(function (s, i) {
    if (s !== 'Màu sắc') return;
    var cur = null, colors = [];
    for (var j = i + 1; j < Math.min(t.length, i + 60); j++) {
      var s2 = t[j];
      if (s2 === 'Màu sắc' || s2 === 'Phiên bản') break;
      if (/khuyến mãi|ưu đãi|thông tin vận chuyển|mua ngay|thông số|trả góp/i.test(s2)) break;
      if (PRICE_RE.test(s2)) { if (cur && cur.gia === null) cur.gia = money_(s2); continue; }
      if (OUT_RE.test(s2) && s2.length < 30) { if (cur) cur.tt = status_(s2); continue; }
      if (NOT_COLOR.test(s2)) continue;
      if (s2.length <= 30 && !/^\d/.test(s2)) { cur = { ten: s2, gia: null, tt: 'Còn hàng' }; colors.push(cur); }
    }
    colors = colors.filter(function (c) { return !/^iphone|^\d/i.test(c.ten) && !CAP_RE.test(c.ten) && (c.gia !== null || c.tt !== 'Còn hàng'); });
    if (colors.length && colors.length >= best.length) best = colors;
  });
  res.colors = best;
  return res;
}

/* ---------------- Di Động Việt: từng NÚT trong khối "Màu sắc sản phẩm" */
var DDV_JUNK = /xem|chi tiết|đăng ký|đăng nhập|kiểm tra|làm mới|(^|\s)mã(\s|$)|gửi|đóng|so sánh|chia sẻ|mua|giỏ|trả góp|thông số|bảo hành|tư vấn|gọi|nhận tin|thông báo|xác nhận|hủy|huỷ|tiếp|quay lại/i;
var COLOR_WORD = /đỏ|xanh|bạc|đen|trắng|tím|cam|vàng|hồng|xám|titan|trời đêm|ánh sao|băng thanh|burgundy|glacier|oải hương|xô thơm|lavender|sage|night|star|silver|black|white|blue|orange|gold|natural|desert|green|pink|purple|gr[ae]y|teal|ultramarine/i;

function attr_(tag, name) {
  var m = new RegExp('\\b' + name + '="([^"]*)"', 'i').exec(tag);
  return m ? clean_(m[1]) : '';
}
function parseDiDongViet_(html) {
  var mc = splitCap_(h1_(html)), res = { model: mc[0], cap: mc[1], colors: [] };
  var i = html.indexOf('Màu sắc sản phẩm');
  if (i >= 0) {
    var seg = html.slice(i, i + 30000);
    var st = /Flash sale|Khuyến mãi|Trả góp 0%|MUA NGAY|Thông số kỹ thuật/i.exec(seg.slice(20));
    if (st) seg = seg.slice(0, st.index + 20);
    var re = /<button\b([^>]*)>([\s\S]*?)<\/button>/gi, m, seen = {};
    while ((m = re.exec(seg))) {
      var attrs = m[1], inner = m[2], toks = textTokens_(inner);
      var pt = toks.filter(function (x) { return PRICE_RE.test(x); })[0], price = pt ? money_(pt) : null;
      var names = toks.filter(function (x) { return !PRICE_RE.test(x) && !OUT_RE.test(x) && !NOT_COLOR.test(x) && !/^[\d\-+%]/.test(x) && x.length <= 30; });
      var name = '', am, are = /\b(?:title|aria-label|data-title|data-name|alt)="([^"]*)"/gi;
      while ((am = are.exec(inner))) {
        var v = clean_(am[1]);
        if (v && !/\d{1,3}[.,]\d{3}/.test(v) && v.length <= 30 && !/^iphone/i.test(v)) { name = v; break; }
      }
      if (!name && names.length) name = names[0];
      if (/(\.\.\.|…)$/.test(name)) name = '';
      if (!name) name = (attr_(attrs, 'aria-label') || attr_(attrs, 'title')).replace(/\d{1,3}(?:[.,]\d{3}){2,}\s*[đ₫]?/g, '').trim();
      if (!name || seen[name] || /^iphone/i.test(name) || CAP_RE.test(name) || DDV_JUNK.test(name)) continue;
      if (price === null && !COLOR_WORD.test(name)) continue;
      seen[name] = true;
      var s = toks.filter(function (x) { return OUT_RE.test(x) && x.length < 30; })[0];
      res.colors.push({ ten: name, gia: price, tt: s ? status_(s) : (price === null ? 'Liên hệ' : 'Còn hàng') });
    }
    if (res.colors.length) return res;
  }
  var STOP = /khuyến mãi|trả góp|ưu đãi|mua ngay|giỏ hàng|^hoặc$|thông số/i;
  var t = textTokens_(html), best = [];
  t.forEach(function (x0, st0) {
    if (x0.toLowerCase().indexOf('màu sắc') !== 0) return;
    var cur = null, colors = [];
    for (var j = st0 + 1; j < Math.min(t.length, st0 + 50); j++) {
      var x = t[j];
      if (STOP.test(x)) break;
      if (PRICE_RE.test(x)) { if (cur && cur.gia === null && cur.tt === 'Còn hàng') cur.gia = money_(x); continue; }
      if (OUT_RE.test(x) && x.length < 30) { if (cur) cur.tt = status_(x); continue; }
      if (NOT_COLOR.test(x)) continue;
      if (x.length <= 30 && !/^[\d\-+%]/.test(x)) { cur = { ten: x, gia: null, tt: 'Còn hàng' }; colors.push(cur); }
    }
    colors = colors.filter(function (c) { return (c.gia !== null || c.tt !== 'Còn hàng') && !/^iphone/i.test(c.ten) && !CAP_RE.test(c.ten) && !NOT_COLOR.test(c.ten); });
    if (colors.length > best.length) best = colors;
  });
  res.colors = best;
  return res;
}

/* ---------------- Minh Tuấn Mobile: từng ô màu (label/radio) trong khối "Màu sắc" sau "Giá bán" */
function parseMinhTuan_(html) {
  var mc = splitCap_(h1_(html)), res = { model: mc[0], cap: mc[1], colors: [] };
  var iGb = html.indexOf('Giá bán'), iMs = iGb >= 0 ? html.indexOf('Màu sắc', iGb) : -1;
  if (iMs < 0) iMs = html.indexOf('Màu sắc');
  if (iMs >= 0) {
    var seg = html.slice(iMs, iMs + 20000);
    var st = /Khuyến mãi|Ưu đãi thanh toán|Mua ngay|Thêm giỏ/i.exec(seg);
    if (st) seg = seg.slice(0, st.index);
    var parts = seg.split(/(?=<label\b)/i);
    if (parts.length < 2) parts = seg.split(/(?=<input\b[^>]*type=["']?radio)/i);
    var seen = {};
    parts.slice(1).forEach(function (ch) {
      var toks = textTokens_(ch).filter(function (x) { return x !== '✓' && x !== '✔'; });
      var pt = toks.filter(function (x) { return PRICE_RE.test(x); })[0], price = pt ? money_(pt) : null;
      var name = '', am, are = /\b(?:title|alt|data-name|data-title)="([^"]*)"/gi;
      while ((am = are.exec(ch))) {
        var v = clean_(am[1]);
        if (v && v.length <= 30 && !/\d{1,3}[.,]\d{3}/.test(v) && !/^iphone/i.test(v)) { name = v; break; }
      }
      if (!name) name = toks.filter(function (x) { return !PRICE_RE.test(x) && !OUT_RE.test(x) && !NOT_COLOR.test(x) && x.length <= 30 && !/^[\d\-+%]/.test(x); })[0] || '';
      if (!name || seen[name] || CAP_RE.test(name) || /^iphone/i.test(name)) return;
      var s = toks.filter(function (x) { return OUT_RE.test(x) && x.length < 30; })[0];
      if (price === null && !s) return;
      seen[name] = true;
      res.colors.push({ ten: name, gia: price, tt: s ? status_(s) : 'Còn hàng' });
    });
    if (res.colors.length) return res;
  }
  var STOP = /khuyến mãi|ưu đãi|mua ngay|đặt hàng|đăng ký|thêm giỏ|trả góp|thông số|học sinh/i;
  var t = textTokens_(html), best = [];
  t.forEach(function (x0, st0) {
    if (x0 !== 'Màu sắc') return;
    var cur = null, colors = [];
    for (var j = st0 + 1; j < Math.min(t.length, st0 + 40); j++) {
      var x = t[j];
      if (STOP.test(x) || x === 'Màu sắc' || x === 'Giá bán') break;
      if (x === '✓' || x === '✔') continue;
      if (PRICE_RE.test(x)) { if (cur && cur.gia === null) cur.gia = money_(x); continue; }
      if (OUT_RE.test(x) && x.length < 30) { if (cur) cur.tt = status_(x); continue; }
      if (NOT_COLOR.test(x)) continue;
      if (x.length <= 30 && !/^[\d\-+%]/.test(x)) { cur = { ten: x, gia: null, tt: 'Còn hàng' }; colors.push(cur); }
    }
    colors = colors.filter(function (c) { return c.gia !== null && !CAP_RE.test(c.ten) && !/^iphone/i.test(c.ten); });
    if (colors.length > best.length) best = colors;
  });
  res.colors = best;
  return res;
}

/* ---------------- 24hStore / FPT Shop / Hoàng Hà: 1 giá mỗi trang (không bấm được nút màu) */
function parseOnePrice_(html, opt) {
  var mc = splitCap_(h1_(html)), res = { model: mc[0], cap: mc[1], colors: [] };
  var t = textTokens_(html), price = null, norm = function (x) { return x.replace(/\s+/g, ' ').toLowerCase(); };
  var start = 0;
  for (var s = 0; s < t.length; s++) if (t[s] === h1_(html)) { start = s; break; }
  if (opt.after) {                       // giá ngay SAU nhãn (24hStore "Giá Mua Ngay", Hoàng Hà "Giá bán")
    for (var i = start; i < t.length && price === null; i++) {
      if (norm(t[i]) === norm(opt.after) || (t[i].length < 30 && norm(t[i]).indexOf(norm(opt.after)) >= 0)) {
        for (var k = i + 1; k < Math.min(t.length, i + 4); k++) if (PRICE_RE.test(t[k])) { price = money_(t[k]); break; }
      }
    }
  }
  if (price === null && opt.before) {    // giá ngay TRƯỚC nhãn (FPT: "64.990.000đ  Hoặc  3.804.000đ/tháng")
    for (var i2 = start; i2 < t.length && price === null; i2++) {
      if (norm(t[i2]) === norm(opt.before)) {
        for (var k2 = i2 - 1; k2 >= Math.max(0, i2 - 3); k2--) if (PRICE_RE.test(t[k2])) { price = money_(t[k2]); break; }
      }
    }
  }
  if (price === null && !opt.strict) {
    for (var i3 = start; i3 < Math.min(t.length, start + 200); i3++) if (PRICE_RE.test(t[i3])) { price = money_(t[i3]); break; }
  }
  res.colors.push({ ten: 'Giá chung', gia: price, tt: price ? 'Còn hàng' : 'Liên hệ' });
  return res;
}

/* ---------------- Hoàng Phát 360 (Haravan): đọc /products/<handle>.js */
function haravanJsonUrl_(url) {
  var m = /^(https?:\/\/[^\/?#]+)([^?#]*)/.exec(url);
  var path = m[2].replace(/\/+$/, '').replace(/\.js$/, '');
  return m[1] + path + '.js';
}
function haravanParse_(data, url, linkedIds) {
  var mc = splitCap_(String(data.title || '')), res = { model: mc[0], cap: mc[1], colors: [] };
  var linked = {};
  Object.keys(linkedIds || {}).forEach(function (k) { linked[k] = true; });
  var vid = (url.match(/[?&]variant=(\d+)/) || [])[1];
  if (vid) linked[vid] = true;
  var vs = data.variants || [];
  var names = (data.options || []).map(function (o) { return String(o && o.name !== undefined ? o.name : o).toLowerCase(); });
  var ci = 0;
  for (var i = 0; i < names.length; i++) if (/màu|color|colour/.test(names[i])) { ci = i; break; }
  var key = 'option' + (ci + 1), byColor = {}, order = [];
  vs.forEach(function (v) {
    var color = String(v[key] || v.option1 || v.title || '').split('/')[0].trim();
    if (!color) return;
    if (!byColor[color]) { byColor[color] = []; order.push(color); }
    byColor[color].push(v);
  });
  var opts = function (v) { return [v.option1, v.option2, v.option3].map(function (x) { return String(x || ''); }).join(' ').toLowerCase(); };
  var isNew = function (v) { return /\bnew\b/.test(opts(v)); };
  var isUnactive = function (v) { return /chưa\s*active|chua\s*active|nguyên seal/.test(opts(v)); };
  var want = vs.some(isNew) ? isNew : (vs.some(isUnactive) ? isUnactive : null);
  var avail = function (v) { return v.available === undefined ? true : !!v.available; };
  order.forEach(function (color) {
    var lst = byColor[color];
    if (want) lst = lst.filter(want);
    if (!lst.length || !lst.some(avail)) { res.colors.push({ ten: color, gia: null, tt: 'Liên hệ' }); return; }
    var v = lst.slice().sort(function (a, b) {
      var sa = (linked[String(a.id)] ? 2 : 0) + (a.available ? 1 : 0), sb = (linked[String(b.id)] ? 2 : 0) + (b.available ? 1 : 0);
      return sb - sa;
    })[0];
    if (!avail(v)) v = lst.filter(avail)[0];
    var price = Math.round(Number(v.price || 0) / 100) || null;
    res.colors.push({ ten: color, gia: price, tt: price ? 'Còn hàng' : 'Liên hệ' });
  });
  return res;
}

/* ---------------- chọn bộ đọc theo tên miền */
function parserFor_(url) {
  var host = (String(url).match(/^https?:\/\/([^\/?#]+)/i) || [])[1] || '';
  host = host.toLowerCase();
  var end = function (d) { return host === d || host.slice(-d.length - 1) === '.' + d; };
  if (end('hoangphat360.vn')) return { json: true };
  if (end('cellphones.com.vn')) return { parse: parseCellphoneS_ };
  if (end('didongviet.vn')) return { parse: parseDiDongViet_ };
  if (end('minhtuanmobile.com')) return { parse: parseMinhTuan_ };
  if (end('24hstore.vn')) return { parse: function (h) { return parseOnePrice_(h, { after: 'Giá Mua Ngay', strict: true }); } };
  if (end('fptshop.com.vn')) return { parse: function (h) { return parseOnePrice_(h, { before: 'Hoặc' }); } };
  if (end('hoanghamobile.com')) return { slow: 2500, parse: function (h) { return parseOnePrice_(h, { after: 'Giá bán' }); } };
  return null;
}
