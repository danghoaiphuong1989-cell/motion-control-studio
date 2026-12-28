# Đưa Motion Control Studio lên GitHub và cập nhật bằng một nút

## Cách hoạt động

- Mã nguồn nằm trong một repository GitHub của anh.
- App trên máy anh có mục **Cập nhật từ GitHub**: nhập `owner/repo`, bấm
  **Kiểm tra bản mới**, nếu có bản mới thì bấm **Cập nhật ngay**.
- App tự tải mã mới từ GitHub, sao lưu bản cũ vào thư mục `backups/`,
  thay file chương trình, giữ nguyên `uploads/`, `jobs/`, `outputs/` và
  dữ liệu trong trình duyệt, rồi tự khởi động lại. Anh không phải tải zip lại.

## Điều kiện

- Repository nên để **public** để nút cập nhật tải được mà không cần token.
  Chỉ đưa mã nguồn lên; API key, video, job và dữ liệu cá nhân đã bị chặn
  bởi `.gitignore`, không nằm trong repository.
- Nếu repository để private, nút cập nhật không tải được khi chưa có xác thực.
  Không dán mật khẩu hay token GitHub vào chat.

## Mỗi lần phát hành bản mới

1. Sửa code.
2. Tăng số `version` trong `version.json` (ví dụ `1.1.0` → `1.2.0`).
3. Commit và push lên nhánh `main`.
4. Trên máy đang dùng app, bấm **Kiểm tra bản mới** → **Cập nhật ngay**.

## Lần đầu

1. Tạo repository mới trên GitHub, ví dụ `motion-control-studio`.
2. Đưa toàn bộ thư mục app này lên repository (trừ các thư mục dữ liệu
   đã ghi trong `.gitignore`).
3. Mở app, vào mục **Cập nhật từ GitHub**, nhập `tên-github/motion-control-studio`,
   bấm **Lưu repository**, rồi **Kiểm tra bản mới** để thử.
