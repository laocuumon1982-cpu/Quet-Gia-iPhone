/**
 * NHẬN GIÁ TỪ TOOL "QUÉT GIÁ IPHONE" TRÊN PC
 * 1. Google Sheet > Tiện ích mở rộng > Apps Script > dán code này > Lưu.
 * 2. Triển khai > Tùy chọn triển khai mới > Loại: Ứng dụng web
 *      Thực thi với tư cách: Tôi   |   Người có quyền truy cập: Bất kỳ ai
 * 3. Bấm Triển khai, cấp quyền, copy "URL ứng dụng web" dán vào tool (tab Cài đặt).
 */
function doPost(e) {
  try {
    const data = JSON.parse(e.postData.contents);
    const ss = SpreadsheetApp.getActive();
    const tab = data.tab || 'GIA_DOI_THU';
    const sh = ss.getSheetByName(tab) || ss.insertSheet(tab);
    const rows = data.rows || [];
    const head = ['Đối thủ', 'Model', 'Dung lượng', 'Màu', 'Giá', 'Giá trước', 'Chênh', 'Trạng thái', 'Cập nhật', 'Link'];

    sh.clear();
    sh.getRange(1, 1, 1, head.length).setValues([head])
      .setFontWeight('bold').setBackground('#434343').setFontColor('#ffffff');
    if (rows.length) {
      const clean = rows.map(r => r.map(v => v === null ? '' : v));
      sh.getRange(2, 1, clean.length, head.length).setValues(clean);
      sh.getRange(2, 5, clean.length, 3).setNumberFormat('#,##0;[Red]-#,##0');
      const colors = clean.map(r => {
        const out = r[7] !== 'Còn hàng';
        return [out ? '#d00000' : '#000000'];
      });
      sh.getRange(2, 5, clean.length, 1).setFontColors(colors);
    }
    sh.setFrozenRows(1);
    return ContentService.createTextOutput(JSON.stringify({ ok: true, rows: rows.length }))
      .setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService.createTextOutput(JSON.stringify({ ok: false, error: String(err) }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

function doGet() {
  return ContentService.createTextOutput(JSON.stringify({ ok: true, msg: 'Quét Giá iPhone – Web App đang chạy' }))
    .setMimeType(ContentService.MimeType.JSON);
}
