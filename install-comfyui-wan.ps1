# Motion Control Studio - cai custom nodes + model Wan 2.2 Animate cho RTX 5060 8GB
# Script chi clone node va tai model vao thu muc ComfyUI anh chi dinh.
# Khong sua driver, khong sua he thong. Hoi xac nhan truoc khi tai ~13-15GB.
$ErrorActionPreference = "Stop"

Write-Host "=== Kiem tra may ==="
try { nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv } catch { Write-Warning "Khong thay nvidia-smi. Hay cap nhat driver NVIDIA." }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Chua co Git. Cai Git for Windows truoc: https://git-scm.com/download/win" }
if (-not (Get-Command curl.exe -ErrorAction SilentlyContinue)) { throw "Chua co curl.exe (Windows 11 thuong co san)." }

$comfy = Read-Host "Dan duong dan thu muc ComfyUI (thu muc chua main.py)"
$comfy = $comfy.Trim('"')
if (Test-Path (Join-Path $comfy "ComfyUI\main.py")) { $comfy = Join-Path $comfy "ComfyUI" }
if (-not (Test-Path (Join-Path $comfy "main.py"))) { throw "Khong thay main.py trong: $comfy" }
Write-Host "ComfyUI: $comfy"

$ok = Read-Host "Se clone 4 custom nodes va tai khoang 21-23GB model. Tiep tuc? (y/n)"
if ($ok -ne "y") { Write-Host "Da huy."; exit 0 }

$nodes = Join-Path $comfy "custom_nodes"
New-Item -ItemType Directory -Force $nodes | Out-Null
$repos = @(
  @("ComfyUI-WanVideoWrapper",    "https://github.com/kijai/ComfyUI-WanVideoWrapper.git"),
  @("ComfyUI-WanAnimatePreprocess","https://github.com/kijai/ComfyUI-WanAnimatePreprocess.git"),
  @("ComfyUI-GGUF",               "https://github.com/city96/ComfyUI-GGUF.git"),
  @("ComfyUI-VideoHelperSuite",   "https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git")
)
foreach ($r in $repos) {
  $dest = Join-Path $nodes $r[0]
  if (Test-Path $dest) { Write-Host "Da co $($r[0]), bo qua." }
  else { git clone --depth 1 $r[1] $dest }
}

function Download($url, $dest) {
  New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
  if (Test-Path $dest) { Write-Host "Da co $(Split-Path $dest -Leaf), bo qua."; return }
  Write-Host "Tai $url"
  curl.exe -L --fail --continue-at - -o "$dest.part" $url
  Move-Item "$dest.part" $dest
}

$models = Join-Path $comfy "models"
# Model chinh GGUF Q4_K_M cho 8GB VRAM (~11.5GB)
Download "https://huggingface.co/QuantStack/Wan2.2-Animate-14B-GGUF/resolve/main/Wan2.2-Animate-14B-Q4_K_M.gguf" `
         (Join-Path $models "unet\Wan2.2-Animate-14B-Q4_K_M.gguf")
# LoRA tang toc Lightx2v
Download "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors" `
         (Join-Path $models "loras\lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors")
# Model nhan dien pose/mat cho WanAnimatePreprocess
Download "https://huggingface.co/Wan-AI/Wan2.2-Animate-14B/resolve/main/process_checkpoint/det/yolov10m.onnx" `
         (Join-Path $models "detection\yolov10m.onnx")
Download "https://huggingface.co/JunkyByte/easy_ViTPose/resolve/main/onnx/wholebody/vitpose-l-wholebody.onnx" `
         (Join-Path $models "detection\vitpose-l-wholebody.onnx")

# VAE + text encoder FP8 + CLIP vision cho workflow Wan Animate trong app
Download "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/Wan2_1_VAE_bf16.safetensors" `
         (Join-Path $models "vae\Wan2_1_VAE_bf16.safetensors")
Download "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/umt5-xxl-enc-fp8_e4m3fn.safetensors" `
         (Join-Path $models "text_encoders\umt5-xxl-enc-fp8_e4m3fn.safetensors")
Download "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/clip_vision/clip_vision_h.safetensors" `
         (Join-Path $models "clip_vision\clip_vision_h.safetensors")

# Cai dependencies cho custom nodes bang Python cua ComfyUI portable (neu co)
$py = Join-Path (Split-Path $comfy) "python_embeded\python.exe"
if (Test-Path $py) {
  foreach ($r in $repos) {
    $req = Join-Path $nodes "$($r[0])\requirements.txt"
    if (Test-Path $req) {
      Write-Host "Cai dependencies cho $($r[0])..."
      & $py -m pip install -r $req
    }
  }
  # WanAnimatePreprocess can matplotlib nhung requirements cua no khong khai bao
  Write-Host "Cai bo sung matplotlib cho WanAnimatePreprocess..."
  & $py -m pip install matplotlib
} else {
  Write-Warning "Khong thay python_embeded cua ComfyUI portable. Hay mo ComfyUI Manager de cai dependencies con thieu."
}

Write-Host ""
Write-Host "Xong phan script lo. Buoc tiep theo:"
Write-Host "1. Mo ComfyUI, cai dependencies cho custom nodes neu ComfyUI Manager bao thieu."
Write-Host "2. Mo app Motion Control Studio, muc Render local, bam Kiem tra ComfyUI + model."
Write-Host "3. App da khoa san preset RTX 5060: GGUF Q4_K_M, 480x832, 65 frame, blocks_to_swap 40, offload embedding, tiled VAE, 6 step CFG 1."
Write-Host "4. Them clip goc trong app va bam Render doan dau de duyet."
