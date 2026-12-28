# Chạy local trên máy anh: i5-14600KF · RAM 32GB · RTX 5060 8GB

## Kết luận ngắn

Chạy được Wan 2.2 Animate local, nhưng phải chạy theo preset tiết kiệm VRAM.
Card 8GB không render thẳng Full HD và không chạy đoạn 30 giây một lần.
Cách đúng cho máy anh:

- Model: `Wan2.2-Animate-14B-Q4_K_M.gguf` (khoảng 11,5GB)
- Render: 480×832, mỗi đoạn 4 giây (65 frame), ghép đoạn sau
- `blocks_to_swap: 40`, bật `offload_img_emb` và `offload_txt_emb`
- Tiled VAE decode, text encoder UMT5 bản FP8/offload CPU
- LoRA tăng tốc Lightx2v, 6 step, CFG 1
- Xong mới upscale lên 1080×1920 và gắn tiếng gốc

Mỗi đoạn 4 giây có thể mất nhiều phút. RAM 32GB là mức tối thiểu cho kiểu
offload này; lúc render nên đóng game/Chrome nhiều tab. Nếu báo thiếu bộ nhớ
hệ thống, tăng page file trên SSD NVMe rồi thử lại đoạn ngắn hơn (49 frame).

## Cài đặt

1. Cập nhật driver NVIDIA bản mới (RTX 5060 là Blackwell, cần PyTorch CUDA
   12.8 trở lên; bản ComfyUI portable hiện tại dùng CUDA 13.0).
2. Tải ComfyUI Windows portable bản NVIDIA mới nhất từ comfy.org/download,
   giải nén, chạy thử `run_nvidia_gpu.bat` một lần cho nó mở ở
   http://127.0.0.1:8188 rồi tắt.
3. Bấm đúp `install-comfyui-wan.bat` trong thư mục app này, dán đường dẫn
   thư mục ComfyUI (thư mục chứa `main.py` hoặc `ComfyUI` bên trong portable).
   Script sẽ:
   - clone custom nodes: WanVideoWrapper, WanAnimatePreprocess,
     ComfyUI-GGUF, VideoHelperSuite;
   - tải model GGUF Q4_K_M, LoRA Lightx2v, YOLO + ViTPose vào đúng thư mục.
   Tổng tải khoảng 21–23GB cho phần script lo (gồm VAE, text encoder FP8 và CLIP vision). Script hỏi xác nhận trước
   khi tải, không tự chạy gì khác.
4. Mở ComfyUI bằng `run_nvidia_gpu.bat`, để nó chạy ở http://127.0.0.1:8188.
5. Mở Motion Control Studio, vào mục **Render local bằng ComfyUI**,
   bấm **Kiểm tra ComfyUI + model**. App báo rõ còn thiếu node/model nào.
6. Thêm clip gốc ở cột trái, viết mô tả cảnh, bấm **Render đoạn đầu
   để duyệt**. App tự gửi ảnh nhân vật + clip sang ComfyUI, chạy workflow
   Wan Animate preset RTX 5060, lấy video về thư mục `outputs/` và hiện
   ngay trong app cho anh duyệt. Tiếng gốc được giữ trong video ra.

## Về tài khoản Muse / nhiều tài khoản / proxy / API

App nhập được nhiều **hồ sơ API key chính thức**: Meta Model API
(Muse Video 2, lấy key ở dev.meta.ai), Kling, Runway, và địa chỉ
ComfyUI local. Key chỉ lưu trong trình duyệt trên máy anh.

App không làm các việc sau: nhập mật khẩu/cookie đăng nhập tài khoản
Muse app, xoay nhiều tài khoản, hay xoay proxy để lách chặn khu vực
hoặc hạn mức. Tài khoản Muse app không có đường chính thức để app
ngoài gọi thay; đường chính thức là API key Meta Model API, và tài
khoản đó phải đủ điều kiện khu vực/thanh toán của Meta.

Nếu anh có API key Meta Model API hợp lệ, thêm vào mục "Tài khoản /
API key" trong app là dùng được cho bước tạo ảnh nhân vật trang phục/
bối cảnh và video tham chiếu. Còn clone động tác chính xác từng khung
hình thì vẫn là việc của Wan Animate local (hoặc Kling Motion Control).
