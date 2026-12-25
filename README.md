# Quét Giá iPhone

Tool portable cho Windows (giải nén là chạy, không cần cài Python) để quét giá iPhone của đối thủ theo **dung lượng + màu**. Giá được lưu vào **SQLite** (`data.db`, có lịch sử) và gửi lên **Google Sheet**.

## Tính năng
- **Bảng nhóm**: mỗi model một khung giống bảng SO GIÁ (hàng = dung lượng, cột = màu), theo thứ tự Duo → 18 Pro Max → 18 Pro → 17 Pro Max → 17 Pro → 17. Thứ tự này sửa được ở `thu_tu_model` trong config.json. Nút **Copy** từng nhóm hoặc **Copy tất cả**: dán vào Google Sheet/Excel thành bảng, giữ chữ đỏ. Giá copy dạng `41.490` (nghìn) hoặc `41.490.000`. Bấm vào 1 ô để copy riêng ô đó.
- **Bảng giá**: giá mới nhất của từng biến thể, kèm giá lần trước và mức chênh. Hết hàng hoặc đặt trước thì chữ đỏ, tăng giá nền hồng, giảm giá nền xanh. Nhấp đúp một dòng để xem lịch sử giá.
- **Thay đổi giá**: những lần đổi giá hoặc đổi trạng thái trong 1, 3, 7, 30 hoặc 90 ngày.
- **Link đối thủ**: dán link trang danh mục (tool tự tìm mọi sản phẩm) hoặc link trang sản phẩm (tool tự lấy đủ dung lượng và màu).
- **Google Sheet**: gửi bảng giá vào tab `GIA_DOI_THU` qua Web App Apps Script. Không cần đăng nhập Google trên PC.
- **Quét tự động mỗi ngày** bằng Lịch Windows (Task Scheduler). Lịch vẫn chạy khi tool đang tắt.
- **Xuất CSV** để mở bằng Excel.

Web đang hỗ trợ: **CellphoneS** (có sẵn 24 link: iPhone Duo, 18 Pro Max, 18 Pro, 17 Pro Max, 17 Pro, 17). Màu "Giá liên hệ" / hết hàng được ghi trạng thái, cột Giá giữ giá gần nhất và tô đỏ.

## Dữ liệu (nằm cạnh file exe)
| File | Nội dung |
|---|---|
| `data.db` | SQLite: link, các lần quét, toàn bộ lịch sử giá, lỗi |
| `config.json` | Cài đặt: URL Web App, giờ quét, thời gian nghỉ giữa 2 trang… |
| `backup/` | Bản sao lưu `data.db` theo ngày, giữ 7 bản gần nhất |
| `quetgia.log` | Nhật ký các lần quét tự động |

## Kết nối Google Sheet
1. Mở tool, vào **Cài đặt → Copy code Apps Script**. Code này cũng có sẵn trong file `NhanGia.gs`.
2. Mở Google Sheet, vào **Tiện ích mở rộng → Apps Script**, dán code rồi bấm Lưu.
3. Chọn **Triển khai → Tùy chọn triển khai mới → Ứng dụng web**, đặt *Thực thi: Tôi* và *Quyền truy cập: Bất kỳ ai*.
4. Copy URL ứng dụng web, dán vào tool rồi bấm **Lưu cài đặt**.

## Chạy dòng lệnh
```
QuetGiaIPhone.exe --auto     # quét + gửi Sheet rồi thoát
```

## Bản 2.0
- Giao diện mới: mở trong cửa sổ riêng của Microsoft Edge, nút bấm kiểu 3D, có giao diện tối.
- **Tự quét mỗi N phút** khi tool đang mở (chọn 5 phút đến 12 giờ, hoặc tự nhập), có đồng hồ đếm ngược.
- Đọc CellphoneS theo ảnh của từng màu trong khối chọn màu. Bản cũ đọc nhầm bảng mô tả, ra cột "IPHONE DUO 256GB"; bản này đã sửa lỗi đó và tự dọn dữ liệu sai.
- Đóng gói: `tools/build_portable.sh` tạo `QuetGiaIPhone.exe` (launcher), thư mục `runtime\` (Python 3.12) và mã nguồn.

## Bản 2.1
- **Link đối thủ chia tab theo shop**: thêm, đổi tên, xoá và sắp xếp shop. Mỗi tab có ô dán link riêng.
- Shop chưa có bộ đọc riêng dùng **bộ đọc chung**: lấy giá từ dữ liệu sản phẩm chuẩn của web (JSON-LD hoặc thẻ meta).
- **Bảng so sánh**: khi có từ 2 shop trở lên, mỗi model là một bảng với các shop đặt cạnh nhau. Giá rẻ nhất mỗi dung lượng được viền xanh, cột **RẺ NHẤT** ghi giá và tên shop. Nút Copy dán sang Google Sheet giữ đúng bố cục này.
- Tên model được chuẩn hoá ("Điện thoại iPhone 17 Pro Max 256GB VN/A" thành "iPhone 17 Pro Max") để các shop khớp với nhau.
- Bỏ hàng ô thống kê ở đầu trang.

## Bản 2.2
- Thêm **bộ đọc riêng cho Di Động Việt**: đọc giá từng màu trong khối "Màu sắc sản phẩm", và ghi trạng thái "Liên hệ" hoặc hết hàng.
- Link mặc định được cập nhật: CellphoneS 19 link, Di Động Việt 19 link (theo file của Duy Anh).

## Bản 2.3
- Nút **🌐 Mở web** mở link bằng trình duyệt mặc định. Bấm vào chữ link cũng mở được.
- Trong bảng giá: **bấm đúp** một ô giá để mở trang web của máy đó. Dấu ↗ cạnh dung lượng cũng mở trang web.
- Di Động Việt: bỏ nhãn "Flash Sale" bị đọc nhầm thành màu, và tự xoá dữ liệu sai cũ.
- **Thứ tự màu đồng bộ cho mọi shop**: Đỏ, Cam, Xanh, Bạc, Đen (sửa được trong Cài đặt). "Xanh Đậm" và "Băng Thanh" tính là Xanh.

## Bản 2.3.1
- Tắt thông báo "Dịch trang" của Edge trên cửa sổ tool.
- Cột **RẺ NHẤT** chỉ ghi khi có shop thật sự rẻ hơn. Dung lượng mà các shop cùng giá thì để trống, không tô viền. Model chỉ có 1 shop thì ẩn hẳn cột này.

## Bản 2.4
- Thêm **bộ đọc riêng cho Minh Tuấn Mobile**: lấy giá từng màu (giá dạng 31,490,000đ). Trang có nút "Đăng ký nhận thông tin khi có hàng" thì màu đang chọn được ghi là Hết hàng.
- Xoá hết link cũ, nạp lại: CellphoneS 19, Di Động Việt 19, Minh Tuấn Mobile 21.

## Bản 2.5
- Link CellphoneS mới (21 link): thêm 17 Pro 512GB, 17 512GB, và sửa link 18 Pro Max 2TB bị thiếu chữ "l" ở đuôi ".htm".
- **Thứ tự màu riêng từng model** (Cài đặt → "Thứ tự màu từng model"). Dấu `|` ghi các tên khác nhau giữa shop:
  - Duo: Trắng Ánh Sao (Star White), Trời Đêm (Night Sky)
  - 18 Pro Max / 18 Pro: Đỏ Burgundy, Băng Thanh (Xanh Glacier), Bạc, Đen
  - 17 Pro Max / 17 Pro: Cam Vũ Trụ, Xanh Đậm, Bạc
  - 17: Đen, Trắng, Xanh Lam Khói, Tím Oải Hương, Xanh Lá Xô Thơm

## Bản 2.5.1
- Minh Tuấn Mobile: không tự đoán "hết hàng" nữa. Bản trước dựa vào nút "Đăng ký nhận thông tin khi có hàng", nhưng nút này có sẵn (ẩn) trong mọi trang nên bị báo sai. Giờ chỉ tô đỏ khi chính ô màu ghi hết hàng hoặc liên hệ.
- 17 Pro Max / 17 Pro: "Xanh Đen" (cách Minh Tuấn gọi) được gộp vào cột Xanh Đậm. Các tên khác của cùng một màu khai trong Cài đặt đều gộp về một cột.
- Cửa sổ tool mở toàn màn hình (phóng to tối đa).

## Bản 2.6
- Thêm 3 shop, mỗi shop 21 link: **24hStore**, **FPT Shop**, **Hoàng Hà Mobile**.
- 3 shop này chỉ ghi **1 giá cho mỗi dung lượng** (mọi màu cùng giá), nên mỗi shop chỉ có 1 cột **"Giá chung"** trong bảng so sánh.
  - 24hStore: CHỈ lấy "Giá Mua Ngay" (không lấy Giá Thu Cũ / DEAL Sốc); trang không có Giá Mua Ngay thì ghi "Liên hệ".
  - Hoàng Hà: lấy giá ở nút dung lượng đang xem.
  - FPT Shop: link giữ nguyên `?sku=…`, vì mỗi sku là một dung lượng.

## Bản 2.7
- 24hStore, FPT Shop, Hoàng Hà Mobile: **lấy giá theo từng màu**. Tool mở trang bằng Microsoft Edge chạy ẩn (Edge có sẵn trên Windows), bấm lần lượt từng nút màu rồi đọc giá:
  - 24hStore: đọc giá ở ô **Giá Mua Ngay** sau khi bấm từng màu.
  - FPT Shop, Hoàng Hà: đọc giá bán chính sau khi bấm từng màu.
- Nếu không mở được Edge hoặc không thấy nút màu, tool lấy 1 giá chung cho cả trang như trước và ghi lý do vào Nhật ký.
- Gói kèm thư viện Playwright (khoảng 40 MB) để điều khiển Edge. Không phải tải thêm trình duyệt.

## Bản 2.8
- Thêm shop **Hoàng Phát 360**, xếp đầu tiên (48 link, mỗi link là một màu qua `?variant=`). Tool đọc thẳng dữ liệu sản phẩm của Haravan (`/products/<tên>.js`), có giá và tình trạng còn hàng của đúng biến thể trong link. Tên màu tiếng Anh (Night Sky, Glacier, Cosmic Orange…) tự gộp về cột tiếng Việt.
- Trong bảng so sánh, cột Hoàng Phát 360 có tiêu đề xanh dương ★ và nền xanh nhạt.
- Bảng nhiều shop có **thanh kéo ngang** ngay dưới tiêu đề. Cũng có thể kéo bằng chuột trên bảng, hoặc giữ Shift rồi lăn chuột. Cột "Dung lượng" luôn đứng yên khi kéo.
- FPT Shop, Hoàng Hà: lấy giá bán chính là số tiền chữ to nhất trên trang. Bản trước có lúc lấy nhầm giá 256GB ở danh sách dung lượng.

## Bản 2.9: quét nhanh hơn
- **Các shop quét song song**: mỗi shop có luồng riêng. 3 shop phải bấm màu (24hStore, FPT, Hoàng Hà) mỗi shop có 2 Edge ẩn chạy cùng lúc; sửa số này trong Cài đặt.
- Trong cùng một shop vẫn quét lần lượt, nghỉ 0,3 giây giữa 2 trang (bản cũ 0,8 giây) để không bị web chặn.
- Dùng lại kết nối (keep-alive). Lỗi tạm thời (429/503, mất mạng) thì tự thử lại một lần.
- Edge ẩn chặn ảnh, font, video, quảng cáo, thống kê và chat. Sau khi bấm màu, tool đọc giá ngay khi giá đứng yên thay vì chờ cố định 1,3 giây.
- Hoàng Phát 360: mỗi sản phẩm chỉ tải dữ liệu một lần, dùng chung cho mọi màu.
- Nhật ký ghi tổng thời gian mỗi lần quét.

## Bản 2.9.1
- Sửa dòng thừa "–" không có dung lượng: trang gốc của Hoàng Hà (vd `/iphone-18-pro`) không ghi dung lượng trong tên máy. Giờ tool lấy dung lượng từ link, link không có thì mặc định 256GB. Dữ liệu sai cũ tự xoá.
- Thêm nút **phóng to / thu nhỏ** bảng giá (− 100% +). Có thể dùng Ctrl + lăn chuột; bấm vào số % để về 100%. Mức phóng to được lưu lại.
- Bỏ thanh "Kéo để xem thêm shop", giữ thanh cuộn ngang ở đáy bảng.
- Nạp lại link Hoàng Phát 360 (49 link, sửa link 18 Pro 1TB bị trùng).

## Bản 2.9.2
- Hoàng Phát 360: mỗi sản phẩm (mỗi dung lượng) lấy **đủ tất cả màu** kèm giá riêng từng màu, dù chỉ dán 1 link (vd 17 Pro Max, 17 Pro, 17).
  - Mỗi màu chọn 1 bản theo thứ tự: bản có mã trong link bạn dán, rồi bản "New"/"Chưa active", rồi bản đầu tiên.
  - Mỗi sản phẩm chỉ tải dữ liệu 1 lần.

## Bản 2.9.3
- Hoàng Phát 360: sản phẩm có bản **New** (Duo, 18 Pro Max, 18 Pro) thì **chỉ lấy bản New**, bỏ hẳn "Active Online", kể cả khi link dán là mã của bản Active Online. Màu nào chưa có bản New thì ghi "Chưa có bản New" (chữ đỏ, không có giá).

## Bản 2.9.4
- Hoàng Phát 360: màu nào trên web hiện nút **mờ, gạch ngang** (hết hàng, hoặc không có bản New / Chưa active) thì ghi **"Liên hệ"** (chữ đỏ, giữ giá gần nhất). Dòng 17 chỉ lấy bản "Chưa active", không lấy bản "Đã active".

## Bản 2.9.5
- 24hStore: chỉ lấy giá chữ to trong ô "Giá Mua Ngay" đang hiện trên trang; bỏ giá chữ nhỏ gạch ngang, bỏ khung ẩn (popup mua nhanh…), chờ giá cập nhật xong sau khi bấm màu.
- Không đổi code Hoàng Phát 360, CellphoneS, Di Động Việt, Minh Tuấn Mobile.

## Bản 2.9.6
- Cài đặt có thêm tab **🔒 Chốt cấu hình shop**: mỗi shop 1 hàng, nút **Lưu cấu hình** chép nguyên code đọc giá (parsers.py, render.py) + thông số + danh sách link vào `Cấu hình/<Tên shop>/` cạnh exe.
- Mỗi lần mở, tool nạp các cấu hình đã chốt và dùng chúng thay code của bản mới; cập nhật link mặc định ở bản sau cũng không đụng link shop đã chốt.
- Lưu lại shop đã chốt: giữ nguyên code đã chốt, chỉ cập nhật link. **Bỏ chốt**: đổi tên thư mục thành `_bo_chot_…` (không xoá).

## Bản 2.9.7
- CellphoneS: giá từng màu lấy đúng trong nút màu sắc (đọc theo ảnh của nút màu). Web đặt tên ảnh màu không kèm dung lượng ("iPhone 18 Pro-Đen") nên bản cũ phải dùng cách dự phòng; nay đọc thẳng từng nút.

## Bản 2.9.8
- Bảng giá theo nhóm: hàng **Quét shop** – tích chọn shop muốn quét (lưu trong config.json `shop_khong_quet`). Shop bỏ tích không quét, giá cũ vẫn giữ trên bảng.
- Di Động Việt: giá từng màu lấy trong chính nút màu (tên màu đọc cả khi web rút gọn "Trắng Ánh ...").
- Nút **⟳ Kiểm tra cập nhật** (góc trên trái): tải bản mới từ GitHub Releases, tự đóng – chép đè – mở lại; giữ data.db, config.json, thư mục Cấu hình.

## Bản 2.9.9
- Di Động Việt: bỏ các cột thừa "Xem chi tiết", "Làm mới mã kiểm tra", "Đăng ký" (nút khác bị đọc nhầm thành màu). Nút không có giá chỉ được tính là màu khi đúng là tên màu (khi đó ghi "Liên hệ"). Xoá luôn dữ liệu sai đã lưu.

## Bản 2.9.10
- Cập nhật: mở lại tool chắc hơn (thử qua Explorer, rồi mở trực tiếp, rồi qua cmd; kiểm tra tool đã chạy mới thôi). Ghi nhật ký cập nhật vào `capnhat.log` cạnh exe.

## Bản 2.9.11
- Minh Tuấn Mobile: giá từng màu lấy trong chính ô màu của khối "Màu sắc" (không lấy "Giá bán" hay giá nút dung lượng).

## Bản 2.9.12
- FPT Shop: lấy giá chữ to trong khung giá phía trên (khung có chữ "Hoặc", bên trái), không lấy giá trả góp /tháng, giá thanh dính đầu trang hay giá ở "Ưu đãi được hưởng".
- Cập nhật: bỏ PowerShell (hay bị phần mềm diệt virus chặn). Trình cài chạy bằng Python của bản mới: chờ tool cũ thoát, đóng cửa sổ cũ, chép đè (thử lại khi file bị khoá), mở lại tool; ghi `capnhat.log`.

## Bản 2.9.13
- Hoàng Hà Mobile: lấy giá chữ to dưới chữ "Giá bán" trong khung nền xanh nhạt (không lấy giá trên nút dung lượng, giá trả góp).
- Cập nhật: kiểm tra trình cài có thực sự chạy; nếu bị chặn thì KHÔNG tắt tool, báo lỗi + nút mở trang tải bản mới. Ghi capnhat.log ngay từ lúc gọi trình cài.

## Bản 2.9.14
- Trang chặn "Bạn thao tác quá nhanh!" (Hoàng Hà) không còn bị lưu thành 1 nhóm máy: tool nhận ra, chờ 8/16/24 giây rồi quét lại trang đó (tối đa 3 lần); vẫn bị chặn thì giữ giá cũ. Xoá dữ liệu sai đã lưu.
- Hoàng Hà quét chậm lại cho đỡ bị chặn: 1 Edge ẩn, nghỉ 2,5 giây giữa 2 trang.

## Bản 2.9.15
- Nhúng sẵn cấu hình đã chốt của 7 shop (Hoàng Phát 360, CellphoneS, Di Động Việt, Minh Tuấn, 24hStore, FPT Shop, Hoàng Hà) vào chương trình (`runtime/app/cauhinh_tich_hop`). Máy mới giải nén là quét đúng ngay, không cần thư mục "Cấu hình".
- Thư mục "Cấu hình" cạnh exe (nếu có) vẫn được ưu tiên. "Bỏ chốt" cấu hình tích hợp ghi vào config.json (`bo_chot_tich_hop`), bấm "↺ Dùng lại cấu hình tích hợp" để bật lại.

## Bản Google Apps Script (appsscript/QuetGia_Sheet.gs)
- Chạy ngay trong Google Sheet (menu "💲 Quét giá"): quét, tự quét 15/30/60 phút, tab LINK / CAI_DAT / BANG_GIA / GIA / LICH_SU.
- Cùng cách đọc giá đã chốt với tool PC cho Hoàng Phát 360, CellphoneS, Di Động Việt, Minh Tuấn. 24hStore, FPT, Hoàng Hà: 1 "Giá chung" mỗi dung lượng (Apps Script không bấm được nút màu).

## Bản 2.9.16
- Copy dán vào Excel: giá giữ đúng "61.990" (ô dạng chữ). Trước đây Excel (định dạng số kiểu Mỹ) hiểu "61.990" là số thập phân 61,99 nên mất số 0 cuối.

## Bản 2.9.17
- Bảng so sánh: cột ★ Hoàng Phát 360 cố định cạnh cột Dung lượng khi kéo thanh trượt ngang (có bóng mờ ngăn cách), đúng cả khi phóng to / thu nhỏ.

## Bản 2.9.18
- Sửa lỗi "Failed to fetch": tool không còn tự tắt phần chạy nền khi cửa sổ bị thu nhỏ lâu hoặc máy ngủ qua đêm (Edge làm chậm "ping" -> tool tưởng cửa sổ đã đóng). Giờ tool theo dõi chính tiến trình cửa sổ; tắt chế độ làm chậm nền của Edge; phát hiện máy vừa ngủ dậy.
- Nếu phần chạy nền thật sự đã tắt: hiện thông báo rõ "Tool đã tắt – đóng cửa sổ rồi mở lại" thay vì "Failed to fetch".

## Bản 2.9.19 – có thêm bản macOS
- `QuetGiaIPhone_mac_vX.zip`: QuetGiaIPhone.app cho Mac Intel (macOS 10.15+), cùng code và cấu hình đã chốt với bản Windows. Cần Chrome hoặc Edge. Dữ liệu ở ~/Library/Application Support/QuetGiaIPhone. Copy giữ chữ đỏ (HTML) qua AppleScript, lịch quét hằng ngày bằng LaunchAgent, cập nhật tự thay .app. Đóng gói: `tools/build_mac.sh`.

## Bản 2.9.20
- Thêm shop **Bạch Long** (bachlongstore.vn, 21 link): giá từng màu trong khối "Chọn màu để xem giá và tình trạng hàng"; trang không có khối màu (17 Pro Max Công Ty) lấy giá trong nút dung lượng đang chọn (nút có dấu tích, đúng link của trang) – không lấy giá các nút 256GB khác (máy like new, bản khác). Không đi theo link dung lượng khác.

## Bản 2.9.21
- Sửa lỗi quét Bạch Long: "'BachLong' object has no attribute 'is_category'".

## Bản 2.9.22
- Bạch Long 17 Pro Max Công Ty: bỏ cột "Giá chung", ghi giá của nút dung lượng đang chọn vào từng cột màu của dòng máy (Cam Vũ Trụ, Xanh Đậm, Bạc – theo thứ tự màu trong Cài đặt), giống trang 2TB.

## Bản 2.9.23
- Thêm shop **Didong360** (didong360.vn, 21 link): giá từng màu trong khối "Lựa chọn màu" (tải trang thường, không cần bấm nút). Dòng trùng 17 Pro Max 2TB trong danh sách được thay bằng 17 Pro 256GB.
- 17 Pro / 17 Pro Max: thêm tên khác "Trắng" cho màu Bạc (Didong360 gọi là Trắng) -> cùng cột Bạc.

## Bản 2.9.24
- Nhúng sẵn cấu hình đã chốt của **Bạch Long** (chốt ở bản 2.9.22) và **Didong360** (chốt ở bản 2.9.23) – tổng 9 shop tích hợp sẵn trong cả bản Windows và macOS.

## Bản 2.9.25
- Bỏ shop **Bạch Long** (thêm nhầm): xoá bộ đọc, link mặc định, cấu hình tích hợp; khi mở tool tự xoá link, giá và tên shop Bạch Long trong dữ liệu; bỏ qua thư mục "Cấu hình/Bạch Long" nếu còn.

## Bản 2.9.26
- Thêm shop **Bạch Long Mobile** (bachlongmobile.com, 21 link): chỉ lấy giá trong các nút màu của khối "Chọn màu để xem giá và chi nhánh có hàng" (giá dạng "… VNĐ"); tên máy + dung lượng lấy từ tiêu đề sản phẩm (link có tên khác dung lượng vẫn đúng).

## Bản 2.9.27
- Nhúng sẵn cấu hình đã chốt của **Bạch Long Mobile** (bản 2.9.26) – 9 shop tích hợp.
- Bảng so sánh: nút **📌 Cố định Hoàng Phát** (bật/tắt cố định cột ★ Hoàng Phát 360 khi kéo ngang) và **🎨 Màu xen kẽ** (2 tông nền xanh nhạt / vàng kem xen kẽ giữa các shop; không che màu tăng/giảm, rẻ nhất, hết hàng). Lưu trong config.json: co_dinh_cot_minh, xen_ke_shop.

## Bản 2.9.28
- Copy bảng so sánh (nút 📋 Copy từng model và "Copy tất cả" khi đang xem So sánh) giữ màu giống trong tool: thanh tiêu đề, cột ★ Hoàng Phát 360 xanh, 2 tông nền xen kẽ theo shop, ô rẻ nhất viền xanh, giá tăng nền hồng / giảm nền xanh lá, hết hàng chữ đỏ, gộp ô tên shop.
- Excel giữ luôn độ rộng cột và chiều cao hàng; Google Sheet giữ màu, viền, chữ đậm, gộp ô (Google Sheet tự đặt độ rộng cột).
- Copy tất cả gộp thành 1 bảng, các nhóm cách nhau 1 hàng trống; giá vẫn là dạng chữ nên không mất số 0.

## Bản 2.9.29
- Bảng so sánh: cột **RẺ NHẤT** chia theo từng màu (mỗi màu 1 cột: giá thấp nhất còn hàng + tên shop). Các shop cùng giá thì để trống. Copy sang Excel / Google Sheet cũng chia theo màu (giá và tên shop 2 dòng trong 1 ô).
- Bản macOS chạy trực tiếp trên chip Apple M (M1–M4), không cần Rosetta; vẫn chạy trên Mac Intel (app có sẵn 2 bộ chạy, tự chọn).

## Bản 2.9.30
- Windows: tool có biểu tượng ở khay hệ thống (góc phải taskbar). Thu nhỏ cửa sổ là ẩn xuống khay; bấm biểu tượng để mở lại; chuột phải: Mở / Quét ngay / Thoát.
- Quét xong nếu có giá đối thủ (còn hàng) rẻ hơn Hoàng Phát 360 cùng model + dung lượng + màu thì hiện thông báo pop-up góc phải (chênh nhiều nhất trước). Bấm vào thông báo để mở tool. Quét theo lịch Windows cũng báo. macOS: dùng thông báo của hệ thống.
- Cài đặt > Chung: bật/tắt "Thu nhỏ ẩn xuống khay" và "Thông báo giá rẻ hơn".
- Sửa: nút Cố định Hoàng Phát / Màu xen kẽ giờ lưu được khi mở lại tool.
