# Motion Control Studio (bản prototype 0.1)

App chạy trên máy của anh: clone động tác + khẩu hình từ clip gốc,
thay bằng nhân vật của anh, đổi trang phục và bối cảnh.
Menu theo đúng ảnh mẫu: Nhân vật / Trang phục / Bối cảnh / Clip gốc /
dừng xem đoạn 1 trước khi làm tiếp.

## Chạy app

- Windows: cài Python 3 (python.org, tick "Add to PATH"), rồi bấm đúp `run.bat`.
- Mac/Linux: chạy `./run.sh` hoặc `python3 server.py`.
- App tự mở trình duyệt tại http://127.0.0.1:8765
- Không cần cài thêm thư viện. Có `ffmpeg` trong PATH thì app cắt đoạn tự động được.

## Đã chạy được ngay trong bản này

- Menu đầy đủ như ảnh mẫu, nhân vật mặc định "Em gái 1" (ảnh bản 4).
- Thêm ảnh đa góc cho nhân vật; trang phục: như ảnh / theo ảnh / mô tả.
- Bối cảnh: như clip gốc / bối cảnh mới theo mô tả.
- Kéo thả nhiều clip gốc (3–60 giây), xem trước, tự tính chia đoạn ≤30 giây.
- Chọn engine + ước tính chi phí theo tổng giây.
- Bấm "Tạo hàng đợi xử lý": file được nạp vào `uploads/`,
  gói job JSON lưu vào `jobs/` (đủ thông số gửi engine).

## Chưa nối (bước tiếp theo, cần anh chốt engine)

Bản prototype chưa gọi engine tạo video, nên chưa ra video thật.
Ba đường nối, chọn một:

1. **Kling Motion Control (API, trả theo giây)** — đẹp nhất cho việc này,
   giữ tiếng gốc, clip 3–30 giây/đoạn, bối cảnh theo ảnh hoặc theo clip.
   Tham khảo giá 12/2026: Kling 3.0 khoảng $0.126/giây (720p) –
   $0.168/giây (1080p); Kling 2.6 rẻ hơn, khoảng $0.06–$0.10/giây.
   Cần API key + nạp credit.
2. **Runway Act-Two (API)** — khoảng $0.05/giây, mạnh khẩu hình,
   ra 720p rồi upscale Full HD. Cần API key Runway.
3. **Wan 2.2 Animate local qua ComfyUI** — miễn phí mỗi clip, chạy trên
   GPU máy anh. Thực tế nên có card 16–24GB VRAM + RAM 32GB trở lên,
   tải model vài chục GB, render chậm hơn API nhiều.

Lưu ý kỹ thuật: đổi trang phục/bối cảnh mới không nằm trong một lần
gọi Motion Control. Pipeline đúng là: (1) tạo ảnh nhân vật chuẩn đã mặc
trang phục + đứng trong bối cảnh mới, giữ nguyên mặt; (2) đưa ảnh đó +
clip gốc vào Motion Control; (3) ghép đoạn, gắn tiếng gốc, upscale.

## Thư mục

- `index.html` — giao diện
- `server.py` — máy chủ local (chỉ dùng thư viện chuẩn Python)
- `assets/` — ảnh nhân vật mặc định
- `uploads/` — clip/ảnh anh nạp vào
- `jobs/` — gói job JSON
- `outputs/` — video kết quả (khi đã nối engine)

## Mới ở v1.2.8 — Tài khoản Muse (demo)

Mở **Tài khoản Muse** ở menu đầu trang hoặc trong khung API key. Module nằm ở
`assets/muse/`, dùng lại Python local server hiện tại, không cần PyWebView.
Phần thêm hàng loạt, trạng thái/quota demo, luồng ảnh/chữ và video, hàng đợi
riêng, và SQLite hoạt động với thư viện chuẩn Python; chỉ tính năng mở profile
đăng nhập thủ công cần cài Playwright qua `assets/muse/install-browser.bat`.

Module không gọi API Muse thật, không tạo media thật và không tự chuyển tài khoản
khi hết quota. Các chức năng Motion Control và ComfyUI, thư mục dữ liệu và API key
cũ không đổi. Dữ liệu mới nằm ngoài thư mục server tại
`%LOCALAPPDATA%\MotionControlStudio\MuseAccountManager\`.

Xem [hướng dẫn module Muse](assets/muse/README.md).

### Cài bản ZIP này vào app đang dùng (giữ dữ liệu)
1. Tắt server Studio (Ctrl+C ở cửa sổ dòng lệnh), đóng app.
2. Sao lưu toàn bộ thư mục app hiện tại.
3. Giải nén ZIP này vào thư mục tạm. Chép đè **index.html**, **server.py**,
   **version.json**, **README.md** vào thư mục app cũ; chép cả thư mục
   **assets/muse/** vào dưới **assets/** của app cũ. Không thay toàn bộ assets.
4. Giữ nguyên uploads/, jobs/, outputs/, backups/, update-config.json và
   assets/em-gai-1.webp. Chạy lại run.bat, mở menu Tài khoản Muse.
5. Nếu muốn dùng GitHub update: commit các file vừa nêu lên repo hiện tại,
   không commit dữ liệu người dùng. Bản ZIP được tích hợp từ source 1.2.7;
   nếu app hoặc repo đang mới hơn thì không ghi đè trực tiếp, cần merge trước.
