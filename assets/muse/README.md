# Muse Account Manager — module demo (Motion Control Studio v1.2.11)

## Cách dùng
1. Chạy `run.bat` ở thư mục Motion Control Studio (như cũ).
2. Tại menu chính, mở **Tài khoản Muse**; hoặc chọn nút **Mở quản lý tài khoản Muse (demo)** trong phần API key.
3. Chọn **Nạp dữ liệu mẫu** để thử nhanh. Các tài khoản example.com là giả lập.
4. Thêm tên/email (mỗi dòng một tài khoản) hoặc Import TXT/CSV UTF-8. CSV dùng cột đầu, có thể có header email/name/account. Tối đa 500 dòng / 1 MB. Không nhập mật khẩu, key hoặc cookie.
5. **Cài đặt** để chỉnh trạng thái, quota và mức đã dùng giả lập. Bật **Nhận tác vụ demo** để chạy mô phỏng.
6. Chọn luồng ảnh/chữ (dùng chung 1–10) và video (1–3). Vào Hàng đợi tác vụ, tạo tác vụ gắn với một tài khoản cụ thể, rồi bấm Bắt đầu hàng đợi. Chi phí demo: chữ 1, ảnh 3, video 12; thời gian 2, 5, 10 giây. Không đủ quota hoặc tài khoản không sẵn sàng thì chờ, không tự đổi tài khoản. Tạm dừng chỉ chặn tác vụ mới. Quota trừ lúc bắt đầu, không hoàn lại khi hủy; không tự reset. Khi server khởi động lại và mở module, tác vụ đang chạy trước đó được đánh dấu gián đoạn, hàng đợi tạm dừng.
7. Bấm **Quay lại Studio** để tiếp tục các thao tác đang làm. Đóng module không tạm dừng hàng đợi; nếu cần, bấm tạm dừng trước.

## Đăng nhập thủ công (không bắt buộc)
- Chạy `assets/muse/install-browser.bat` trên Windows (chỉ cần làm một lần). Cần Internet, Chrome hoặc Edge. Nếu chưa có, có thể dùng `python -m playwright install chromium`.
- Bấm Đăng nhập, nhập URL HTTPS chính thức do bạn xác nhận, và tự đăng nhập trong cửa sổ Chrome/Edge riêng. Không nhập mật khẩu vào ứng dụng.
- Đóng cửa sổ profile khi xong. Phiên có thể được lưu nếu dịch vụ cho phép. Nút Kiểm tra chỉ cập nhật thời gian kiểm tra demo, không tự xác nhận phiên hay lấy quota thật.
- Nếu browser không mở, xem browser.log tại thư mục dữ liệu bên dưới. Chỉ chạy một server Studio tại một thời điểm.

## Dữ liệu
Windows: `%LOCALAPPDATA%\MotionControlStudio\MuseAccountManager\`.
Linux/macOS: `~/.local/share/MotionControlStudio/MuseAccountManager/`.

SQLite: accounts.db. Profile: profiles/<id>. Không nằm trong thư mục mã nguồn hoặc thư mục server HTTP. Không chia sẻ profile/cookie; dữ liệu profile không được ứng dụng mã hóa riêng. Bản standalone trước đây có thư mục riêng và không tự nhập vào module này. Xóa tài khoản sẽ xóa bản ghi và lịch sử demo, không tự xóa profile. Sao lưu SQLite khi server đã tắt. Module chỉ sử dụng cục bộ tại localhost/127.0.0.1.

## Phạm vi
Không có API Muse thật, không gửi prompt hoặc upload clip lên Muse, không render media, không xoay proxy, không tự chuyển account/né hạn mức, không trích cookie. Hàng đợi demo riêng với job Motion Control/ComfyUI. Hồ sơ API key chính thức của Studio vẫn độc lập, các engine và preset cũ không đổi. Đây không phải ứng dụng chính thức của Muse.

## Cập nhật GitHub đúng cách
Đưa thư mục `assets/muse/` đầy đủ, `index.html`, `server.py`, `version.json`, `README.md` lên repo hiện tại. Module đặt trong assets để tương thích với bộ cập nhật v1.2.7 vốn chỉ tải các file và thư mục nằm trong danh sách quản lý. Khi đã commit/push, kiểm tra phiên bản cập nhật trong app (1.2.8 là số dựa trên ZIP 1.2.7; nếu repo đã có phiên bản mới hơn thì merge và tăng version phù hợp). Không đưa lên GitHub dữ liệu cá nhân, token, cookies, video, hoặc file API key. Xem hướng dẫn cài đặt thay thế thủ công ở README gốc.

## Khắc phục nhập tài khoản (v1.2.9)
Nhập email hoặc tên vào ô Thêm một tài khoản Muse, bấm + Thêm tài khoản. Xem thông báo ngay dưới ô nhập. Nếu báo lỗi kết nối, tắt server, chạy lại run.bat, mở trang rồi Ctrl+F5. Có thể chọn Mở riêng để mở module trong tab mới. Không nhập mật khẩu; đăng nhập thật chỉ qua cửa sổ trình duyệt riêng.

## Nhập dạng phân cách dấu | (v1.2.10)
Mỗi dòng có thể bắt đầu bằng email, sau đó là dấu | và các trường khác. Ứng dụng chỉ giữ email đầu dòng, bỏ phần còn lại ngay trong trình duyệt trước khi gửi server. TXT/CSV cũng được xử lý như vậy; không lưu mật khẩu, OTP, cookie hoặc token. Đăng nhập vẫn thủ công bằng Chrome/Edge.


## Chạy thật qua Muse Code chính thức (v1.2.11)

Đây là đường chạy tương tác được hỗ trợ cho người dùng có tài khoản Meta/Muse,
không gọi API riêng bằng phiên đăng nhập. Tài khoản email/mật khẩu không tự
đảm bảo có quyền sử dụng Muse Code hoặc tạo ảnh/video. Kiểm tra gói, vùng hỗ
trợ, quyền model và chi phí trong Muse Code trước khi gửi prompt.

1. Cài CLI chính thức theo https://dev.meta.ai/docs/muse-code (Windows).
   Xem hướng dẫn trước khi chạy lệnh PowerShell của Meta, sau đó khởi động lại
   Studio để cập nhật PATH. Muse Video cần bản Muse Code 1.5.0 trở lên.
2. Mở tab **Chạy thật · Muse Code**. Kiểm tra cài đặt.
3. Chọn Ảnh hoặc Video, nhập mô tả, bấm Chuẩn bị thư mục & prompt.
4. Bấm Sao chép prompt rồi Mở Muse Code / Đăng nhập. Trong terminal chọn
   browser sign-in hoặc gõ /login. Tự đăng nhập trên trang chính thức của Meta
   và kiểm tra đúng tài khoản/gói; không dán mật khẩu vào Studio.
5. Dán prompt đã chuẩn bị vào CLI. Xác nhận và gửi thủ công. Không lấy credential
   của Muse Code, không sử dụng headless/CLI exec với phiên đăng nhập.
6. Khi CLI tạo xong file, quay lại Studio, bấm Làm mới kết quả. Chọn Xuất vào
   Studio để copy file vào outputs/muse-live/. Nếu CLI lưu nơi khác, tự chuyển
   file được tạo vào thư mục tác vụ (Mở thư mục).

Studio chỉ phát hiện sự hiện diện của CLI và file, không xác nhận trạng thái
đăng nhập, quota, billing hoặc job từ server Meta. Tài khoản đang đăng nhập do
CLI quản lý, không liên kết với thẻ tài khoản demo và không tự chuyển account.
Một terminal do Studio khởi động mỗi lần; không tự gửi prompt/chạy hàng loạt.
Video/ảnh thật phụ thuộc quyền truy cập của tài khoản; không đảm bảo miễn phí.
Code kiểm thử backend dùng tệp mẫu giả, chưa test tạo video trên Windows.

Thư mục tác vụ riêng: %LOCALAPPDATA%/MotionControlStudio/MuseAccountManager/live/.
Không có mật khẩu/cookie trong job. Bản cập nhật cũng làm sạch tên tài khoản cũ
nếu có dấu | và giữ ID/hàng đợi; không thể đảm bảo xóa toàn bộ bản sao lưu/phiên
trước đây, nên đổi mật khẩu và thu hồi phiên nếu đã dán nhầm.
