#!/usr/bin/env python3
"""Motion Control Studio - local server, Python stdlib only (no pip install).

Run:  python server.py   ->  http://127.0.0.1:8765
Files stay on this machine: uploads/, jobs/, outputs/
API keys are NOT stored by this server; the browser keeps them locally
and sends them only to the provider the user chose (adapter step).
"""
import io, json, mimetypes, os, re, shutil, subprocess, sys, threading, time, urllib.parse, urllib.request, uuid, webbrowser, zipfile
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
from assets.muse.service import get_service as get_muse_service

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
for d in ("uploads", "jobs", "outputs", "backups"):
    (ROOT / d).mkdir(exist_ok=True)

# --- GitHub self-update -------------------------------------------------
# Only program files are replaced. User data (uploads/, jobs/, outputs/,
# backups/, update-config.json) and browser localStorage are never touched.
MANAGED_FILES = ["index.html", "server.py", "version.json", "README.md",
                 "HUONG-DAN-LOCAL-RTX5060.md", "HUONG-DAN-GITHUB-UPDATE.md",
                 "run.bat", "run.sh", "install-comfyui-wan.bat",
                 "install-comfyui-wan.ps1", ".gitignore"]
MANAGED_DIRS = ["assets", "chrome-extension", ".github"]
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9_./-]+$")

def current_version():
    try:
        return str(json.loads((ROOT / "version.json").read_text(encoding="utf-8"))["version"])
    except Exception:
        return "0.0.0"

def version_tuple(v):
    parts = []
    for x in re.split(r"[.-]", str(v)):
        parts.append(int(x) if x.isdigit() else 0)
    return tuple(parts)

def update_config():
    try:
        cfg = json.loads((ROOT / "update-config.json").read_text(encoding="utf-8"))
        return {"repo": str(cfg.get("repo", "")), "branch": str(cfg.get("branch", "main"))}
    except Exception:
        return {"repo": "danghoaiphuong1989-cell/motion-control-studio", "branch": "main"}

def valid_repo_branch(repo, branch):
    return bool(REPO_RE.match(repo or "")) and bool(BRANCH_RE.match(branch or "")) \
        and ".." not in (repo + branch)

def fetch_url(url, timeout=30, limit=60 * 1024 * 1024):
    req = urllib.request.Request(url, headers={"User-Agent": "MotionControlStudio-Updater"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Gói cập nhật quá lớn")
    return data

def check_update(repo, branch):
    url = f"https://raw.githubusercontent.com/{repo}/{branch}/version.json"
    remote = json.loads(fetch_url(url, timeout=20, limit=1024 * 1024).decode("utf-8"))
    latest = str(remote["version"])
    cur = current_version()
    return {"ok": True, "current": cur, "latest": latest,
            "update_available": version_tuple(latest) > version_tuple(cur),
            "repo": repo, "branch": branch}

def apply_update_zip(data: bytes):
    """Replace managed program files from a GitHub codeload zip.
    Returns the new version. Raises on any invalid package."""
    zf = zipfile.ZipFile(io.BytesIO(data))
    names = zf.namelist()
    if not names:
        raise ValueError("Gói cập nhật trống")
    top = names[0].split("/")[0] + "/"
    # safety: every entry must stay inside the top folder, no traversal
    for n in names:
        if n.startswith("/") or ".." in Path(n).parts:
            raise ValueError("Gói cập nhật chứa đường dẫn không an toàn")
    def read_managed(rel):
        try:
            return zf.read(top + rel)
        except KeyError:
            return None
    version_raw = read_managed("version.json")
    if not version_raw or read_managed("index.html") is None or read_managed("server.py") is None:
        raise ValueError("Gói cập nhật thiếu file chương trình bắt buộc")
    new_version = str(json.loads(version_raw.decode("utf-8"))["version"])
    # backup current program files first
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = ROOT / "backups" / f"backup-{current_version()}-{stamp}"
    backup.mkdir(parents=True, exist_ok=True)
    for rel in MANAGED_FILES:
        src = ROOT / rel
        if src.exists():
            shutil.copy2(src, backup / rel)
    for rel in MANAGED_DIRS:
        src = ROOT / rel
        if src.exists():
            shutil.copytree(src, backup / rel, dirs_exist_ok=True)
    # preserve the user's local character image (not in the public repo)
    char_img = ROOT / "assets" / "em-gai-1.webp"
    char_bytes = char_img.read_bytes() if char_img.exists() else None
    # write new program files
    for rel in MANAGED_FILES:
        content = read_managed(rel)
        if content is not None:
            (ROOT / rel).write_bytes(content)
    for rel in MANAGED_DIRS:
        prefix = top + rel + "/"
        members = [n for n in names if n.startswith(prefix) and not n.endswith("/")]
        if not members:
            continue
        dest_dir = ROOT / rel
        if dest_dir.exists():
            shutil.rmtree(dest_dir)
        for n in members:
            target = ROOT / n[len(top):]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(n))
    if char_bytes is not None:
        char_img.parent.mkdir(parents=True, exist_ok=True)
        char_img.write_bytes(char_bytes)
    return new_version

def apply_update(repo, branch):
    url = f"https://codeload.github.com/{repo}/zip/refs/heads/{branch}"
    return apply_update_zip(fetch_url(url, timeout=120))

def restart_server():
    # Windows: os.execv spawns the new process while this one still holds
    # port 8765, so the new server fails to bind and the app stays dead.
    # Spawn a detached copy that waits for this process to exit (releasing
    # the port), then exit.
    time.sleep(1.0)
    helper = ("import time,subprocess,sys;"
              "time.sleep(2);"
              "subprocess.Popen([sys.executable, r'%s', '--no-browser'], cwd=r'%s')"
              % (ROOT / "server.py", ROOT))
    kwargs = {"cwd": str(ROOT)}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED | NEW_GROUP
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen([sys.executable, "-c", helper], **kwargs)
    os._exit(0)


def safe_name(name: str) -> str:
    name = unquote(name or "file")
    name = re.sub(r"[^\w.\- ()À-ỹ]", "_", name, flags=re.UNICODE).strip()
    return name[:140] or "file"

def probe(path: Path):
    """Duration/size via ffprobe if available, else None."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, timeout=20)
        data = json.loads(out.stdout or "{}")
        dur = float(data.get("format", {}).get("duration") or 0) or None
        vs = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
        return {"duration": dur, "width": vs.get("width"), "height": vs.get("height")}
    except Exception:
        return {"duration": None, "width": None, "height": None}

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (datetime.now().strftime("%H:%M:%S"), fmt % args))

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def muse_local_request(self):
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        host = self.headers.get("Host", "").lower()
        origin = self.headers.get("Origin")
        return (host in hosts and self.headers.get("X-Muse-Local") == "1"
                and (not origin or origin == "http://" + host)
                and self.headers.get("Sec-Fetch-Site", "") not in ("cross-site", "same-site"))

    def muse_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = urlparse(self.path)
        if p.path == "/api/muse/snapshot":
            if not self.muse_local_request():
                return self.muse_json({"ok": False, "error": "Chỉ cho phép ứng dụng local."}, 403)
            try:
                return self.muse_json({"ok": True, "data": get_muse_service().snapshot()})
            except Exception as e:
                return self.muse_json({"ok": False, "error": str(e)}, 500)
        if p.path == "/api/health":
            return self.send_json({"ok": True, "app": "Motion Control Studio",
                                   "version": current_version(),
                                   "ffmpeg": bool(_which("ffmpeg"))})
        if p.path == "/api/comfy/status":
            q = parse_qs(p.query)
            try:
                return self.send_json(comfy_status(comfy_base(q.get("url", [""])[0])))
            except Exception as e:
                return self.send_json({"error": f"Chưa nối được ComfyUI: {e}. "
                    "Anh mở ComfyUI (run_nvidia_gpu.bat) rồi thử lại."}, 502)
        if p.path == "/api/comfy/job":
            q = parse_qs(p.query)
            job = COMFY_JOBS.get(q.get("id", [""])[0])
            if not job:
                return self.send_json({"error": "Không tìm thấy job render"}, 404)
            return self.send_json({"ok": True, "job": job})
        if p.path == "/api/update/config":
            return self.send_json({"ok": True, "version": current_version(), **update_config()})
        if p.path == "/api/update/check":
            q = parse_qs(p.query)
            cfg = update_config()
            repo = q.get("repo", [cfg["repo"]])[0].strip()
            branch = q.get("branch", [cfg["branch"]])[0].strip() or "main"
            if not valid_repo_branch(repo, branch):
                return self.send_json({"error": "Anh nhập repository dạng owner/repo trước đã."}, 400)
            try:
                return self.send_json(check_update(repo, branch))
            except Exception as e:
                return self.send_json({"error": f"Chưa kiểm tra được bản mới từ GitHub: {e}"}, 502)
        if p.path == "/api/jobs":
            jobs = []
            for f in sorted((ROOT / "jobs").glob("*.json"), reverse=True):
                try:
                    jobs.append(json.loads(f.read_text(encoding="utf-8")))
                except Exception:
                    pass
            return self.send_json({"jobs": jobs})
        if p.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_PUT(self):
        """Raw file upload: PUT /api/upload?name=<filename>  body = file bytes."""
        p = urlparse(self.path)
        if p.path != "/api/upload":
            return self.send_json({"error": "not found"}, 404)
        name = safe_name(parse_qs(p.query).get("name", ["file"])[0])
        dest = ROOT / "uploads" / name
        stem, suffix, i = dest.stem, dest.suffix, 1
        while dest.exists():
            dest = ROOT / "uploads" / f"{stem} ({i}){suffix}"; i += 1
        length = int(self.headers.get("Content-Length") or 0)
        remaining = length
        with open(dest, "wb") as fh:
            while remaining > 0:
                chunk = self.rfile.read(min(1024 * 256, remaining))
                if not chunk:
                    break
                fh.write(chunk); remaining -= len(chunk)
        info = probe(dest) if dest.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv") else {}
        return self.send_json({"ok": True, "file": f"uploads/{dest.name}",
                               "name": dest.name, "bytes": dest.stat().st_size, **info})

    def do_POST(self):
        p = urlparse(self.path)
        if p.path == "/api/muse/action":
            if not self.muse_local_request():
                return self.muse_json({"ok": False, "error": "Chỉ cho phép ứng dụng local."}, 403)
            try:
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("Chỉ nhận JSON.")
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 2_000_000:
                    raise ValueError("Kích thước dữ liệu không hợp lệ.")
                req = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(req, dict):
                    raise ValueError("JSON không hợp lệ.")
                data = get_muse_service().dispatch(req.get("action"), req.get("args", []))
                return self.muse_json({"ok": True, "data": data})
            except Exception as e:
                return self.muse_json({"ok": False, "error": str(e)}, 400)
        if p.path == "/api/comfy/render":
            length = int(self.headers.get("Content-Length") or 0)
            try:
                req = json.loads(self.rfile.read(length).decode("utf-8"))
                base = comfy_base(req.get("comfy_url", ""))
                _local_file(req.get("character_image", "assets/em-gai-1.webp"))
                _local_file(req.get("clip", ""))
            except Exception as e:
                return self.send_json({"error": str(e)}, 400)
            job_id = datetime.now().strftime("%Y%m%d-%H%M%S")
            COMFY_JOBS[job_id] = {"id": job_id, "status": "queued",
                                  "created_at": datetime.now().isoformat(timespec="seconds")}
            threading.Thread(target=comfy_render_worker, daemon=True, args=(
                job_id, base, req.get("character_image", "assets/em-gai-1.webp"),
                req.get("clip", ""), req)).start()
            return self.send_json({"ok": True, "job": COMFY_JOBS[job_id]})
        if p.path in ("/api/update/config", "/api/update/apply"):
            length = int(self.headers.get("Content-Length") or 0)
            try:
                req = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            except Exception:
                return self.send_json({"error": "JSON không hợp lệ"}, 400)
            cfg = update_config()
            repo = str(req.get("repo", cfg["repo"])).strip()
            branch = str(req.get("branch", cfg["branch"])).strip() or "main"
            if not valid_repo_branch(repo, branch):
                return self.send_json({"error": "Anh nhập repository dạng owner/repo trước đã."}, 400)
            if p.path == "/api/update/config":
                (ROOT / "update-config.json").write_text(
                    json.dumps({"repo": repo, "branch": branch}, ensure_ascii=False, indent=2),
                    encoding="utf-8")
                return self.send_json({"ok": True, "repo": repo, "branch": branch,
                                       "version": current_version()})
            try:
                info = check_update(repo, branch)
                if not info["update_available"]:
                    return self.send_json({"ok": True, "updated": False, **info})
                new_version = apply_update(repo, branch)
            except Exception as e:
                return self.send_json({"error": f"Cập nhật chưa thành công, bản cũ vẫn nguyên: {e}"}, 502)
            self.send_json({"ok": True, "updated": True, "version": new_version,
                            "restarting": True})
            threading.Thread(target=restart_server, daemon=True).start()
            return
        if p.path == "/api/jobs":
            length = int(self.headers.get("Content-Length") or 0)
            try:
                job = json.loads(self.rfile.read(length).decode("utf-8"))
            except Exception as e:
                return self.send_json({"error": f"JSON không hợp lệ: {e}"}, 400)
            job_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + re.sub(r"\W", "", str(job.get("id", "")))[:8]
            job["id"] = job_id
            job["created_at"] = datetime.now().isoformat(timespec="seconds")
            job.setdefault("status", "queued")
            (ROOT / "jobs" / f"{job_id}.json").write_text(
                json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
            return self.send_json({"ok": True, "job": job})
        if p.path == "/api/split":
            """Split a clip into <=30s segments with ffmpeg (stream copy when possible)."""
            length = int(self.headers.get("Content-Length") or 0)
            try:
                req = json.loads(self.rfile.read(length).decode("utf-8"))
            except Exception:
                return self.send_json({"error": "JSON không hợp lệ"}, 400)
            src = (ROOT / req.get("file", "")).resolve()
            if ROOT not in src.parents or not src.exists():
                return self.send_json({"error": "Không tìm thấy clip trong uploads/"}, 404)
            if not _which("ffmpeg"):
                return self.send_json({"error": "Máy chưa có ffmpeg, không cắt đoạn tự động được."}, 400)
            seg = max(3, min(30, int(req.get("segment_seconds", 30))))
            out_pattern = ROOT / "uploads" / f"{src.stem}-doan%02d.mp4"
            cmd = ["ffmpeg", "-y", "-i", str(src), "-map", "0", "-c", "copy",
                   "-f", "segment", "-segment_time", str(seg),
                   "-reset_timestamps", "1", str(out_pattern)]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            parts = sorted(str(x.relative_to(ROOT)) for x in (ROOT / "uploads").glob(f"{src.stem}-doan*.mp4"))
            if r.returncode != 0 or not parts:
                return self.send_json({"error": "ffmpeg cắt đoạn thất bại", "detail": r.stderr[-800:]}, 500)
            return self.send_json({"ok": True, "parts": parts})
        return self.send_json({"error": "not found"}, 404)

# --- ComfyUI local adapter (Wan 2.2 Animate, RTX 5060 preset) ----------
COMFY_REQUIRED_NODES = ["LoadImage", "VHS_LoadVideo", "VHS_VideoCombine",
    "OnnxDetectionModelLoader", "PoseAndFaceDetection", "DrawViTPose",
    "WanVideoModelLoader", "WanVideoBlockSwap", "WanVideoLoraSelectMulti",
    "WanVideoSetLoRAs", "WanVideoVAELoader", "CLIPVisionLoader",
    "WanVideoClipVisionEncode", "WanVideoTextEncodeCached",
    "WanVideoAnimateEmbeds", "WanVideoSampler", "WanVideoDecode"]
COMFY_EXPECTED_MODELS = {
    "model": "Wan2.2-Animate-14B-Q4_K_M.gguf",
    "vae": "Wan2_1_VAE_bf16.safetensors",
    "text_encoder": "umt5-xxl-enc-fp8_e4m3fn.safetensors",
    "clip_vision": "clip_vision_h.safetensors",
    "lora": "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors",
    "vitpose": "vitpose-l-wholebody.onnx",
    "yolo": "yolov10m.onnx",
}
COMFY_JOBS = {}

def comfy_base(url):
    url = (url or "http://127.0.0.1:8188").strip().rstrip("/")
    if not re.match(r"^https?://[A-Za-z0-9_.-]+(:\d+)?$", url):
        raise ValueError("Địa chỉ ComfyUI không hợp lệ, ví dụ http://127.0.0.1:8188")
    return url

def comfy_json(base, path, payload=None, timeout=30):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(base + path, data=data,
        headers={"Content-Type": "application/json", "User-Agent": "MotionControlStudio"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def _combo_options(object_info, node, field):
    try:
        spec = object_info[node]["input"]["required"][field][0]
        return spec if isinstance(spec, list) else []
    except Exception:
        return []

def _pick(options, wanted):
    for opt in options:
        if str(opt).replace("\\", "/").endswith(wanted):
            return opt
    return None

def comfy_status(base):
    stats = comfy_json(base, "/system_stats", timeout=10)
    info = comfy_json(base, "/object_info", timeout=30)
    missing_nodes = [n for n in COMFY_REQUIRED_NODES if n not in info]
    found = {
        "model": _pick(_combo_options(info, "WanVideoModelLoader", "model"),
                       COMFY_EXPECTED_MODELS["model"]),
        "vae": _pick(_combo_options(info, "WanVideoVAELoader", "model_name"),
                     COMFY_EXPECTED_MODELS["vae"]),
        "text_encoder": _pick(_combo_options(info, "WanVideoTextEncodeCached", "model_name"),
                              COMFY_EXPECTED_MODELS["text_encoder"]),
        "clip_vision": _pick(_combo_options(info, "CLIPVisionLoader", "clip_name"),
                             COMFY_EXPECTED_MODELS["clip_vision"]),
        "lora": _pick(_combo_options(info, "WanVideoLoraSelectMulti", "lora_0"),
                      COMFY_EXPECTED_MODELS["lora"]),
        "vitpose": _pick(_combo_options(info, "OnnxDetectionModelLoader", "vitpose_model"),
                         COMFY_EXPECTED_MODELS["vitpose"]),
        "yolo": _pick(_combo_options(info, "OnnxDetectionModelLoader", "yolo_model"),
                      COMFY_EXPECTED_MODELS["yolo"]),
    }
    devices = stats.get("devices") or []
    return {"ok": True, "comfy_url": base,
            "gpu": devices[0].get("name") if devices else None,
            "vram_total": devices[0].get("vram_total") if devices else None,
            "missing_nodes": missing_nodes, "models": found,
            "missing_models": [k for k, v in found.items() if not v],
            "ready": not missing_nodes and all(found.values())}

def build_wan_animate_workflow(char_image, driving_video, models, prompt="",
                               negative="", width=480, height=832, frames=65,
                               fps=16, seed=42):
    """API-format Wan 2.2 Animate (animate mode) graph, RTX 5060 8GB preset:
    GGUF Q4_K_M, block swap 40, embedding offload, Lightx2v 6 steps CFG 1,
    tiled VAE. Character image performs the driving clip motion/expression;
    original audio is carried into the output."""
    def node(class_type, **inputs):
        return {"class_type": class_type, "inputs": inputs}
    return {
        "1": node("LoadImage", image=char_image),
        "2": node("VHS_LoadVideo", video=driving_video, force_rate=fps,
                  custom_width=width, custom_height=height,
                  frame_load_cap=frames, skip_first_frames=0,
                  select_every_nth=1, format="AnimateDiff"),
        "3": node("OnnxDetectionModelLoader", vitpose_model=models["vitpose"],
                  yolo_model=models["yolo"], onnx_device="CUDAExecutionProvider"),
        "4": node("PoseAndFaceDetection", model=["3", 0], images=["2", 0],
                  width=width, height=height, retarget_image=["1", 0],
                  face_padding=64),
        "5": node("DrawViTPose", pose_data=["4", 0], width=width, height=height,
                  retarget_padding=16, body_stick_width=-1, hand_stick_width=-1,
                  draw_head=True),
        "6": node("WanVideoBlockSwap", blocks_to_swap=40, offload_img_emb=True,
                  offload_txt_emb=True, use_non_blocking=True, prefetch_blocks=0),
        "7": node("WanVideoLoraSelectMulti", lora_0=models["lora"], strength_0=1.2,
                  lora_1="none", strength_1=1.0, lora_2="none", strength_2=1.0,
                  lora_3="none", strength_3=1.0, lora_4="none", strength_4=1.0,
                  merge_loras=False),
        "8": node("WanVideoModelLoader", model=models["model"],
                  base_precision="fp16_fast", quantization="disabled",
                  load_device="offload_device", attention_mode="sdpa",
                  block_swap_args=["6", 0], lora=["7", 0]),
        "9": node("WanVideoVAELoader", model_name=models["vae"], precision="bf16"),
        "10": node("CLIPVisionLoader", clip_name=models["clip_vision"]),
        "11": node("WanVideoClipVisionEncode", clip_vision=["10", 0],
                   image_1=["1", 0], strength_1=1.0, strength_2=1.0,
                   crop="center", combine_embeds="average", force_offload=True),
        "12": node("WanVideoTextEncodeCached", model_name=models["text_encoder"],
                   precision="bf16", positive_prompt=prompt or
                   "a young woman performing the exact movements and facial "
                   "expressions from the reference video, natural realistic motion",
                   negative_prompt=negative or
                   "blurry, distorted face, deformed hands, extra fingers, "
                   "low quality, subtitles, watermark",
                   quantization="fp8_e4m3fn", use_disk_cache=True, device="cpu"),
        "13": node("WanVideoAnimateEmbeds", vae=["9", 0], width=width,
                   height=height, num_frames=frames, force_offload=True,
                   frame_window_size=min(77, frames), colormatch="disabled",
                   pose_strength=1.0, face_strength=1.0, clip_embeds=["11", 0],
                   ref_images=["1", 0], pose_images=["5", 0],
                   face_images=["4", 1], tiled_vae=True),
        "14": node("WanVideoSampler", model=["8", 0], image_embeds=["13", 0],
                   text_embeds=["12", 0], steps=6, cfg=1.0, shift=5.0,
                   seed=seed, force_offload=True, scheduler="dpm++_sde",
                   riflex_freq_index=0, denoise_strength=1.0),
        "15": node("WanVideoDecode", vae=["9", 0], samples=["14", 0],
                   enable_vae_tiling=True, tile_x=272, tile_y=272,
                   tile_stride_x=144, tile_stride_y=128),
        "16": node("VHS_VideoCombine", images=["15", 0], audio=["2", 2],
                   frame_rate=fps, loop_count=0,
                   filename_prefix="MotionControl", format="video/h264-mp4",
                   pix_fmt="yuv420p", crf=19, save_metadata=True,
                   trim_to_audio=False, pingpong=False, save_output=True),
    }

def comfy_upload(base, path: Path):
    boundary = "----MotionControl" + uuid.uuid4().hex
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; "
            f"filename=\"{path.name}\"\r\nContent-Type: {ctype}\r\n\r\n").encode() \
        + path.read_bytes() \
        + f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(base + "/upload/image", data=body, headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "MotionControlStudio"})
    with urllib.request.urlopen(req, timeout=300) as r:
        result = json.loads(r.read().decode("utf-8"))
    sub = result.get("subfolder") or ""
    return f"{sub}/{result['name']}" if sub else result["name"]

def _local_file(rel):
    path = (ROOT / str(rel or "")).resolve()
    if ROOT not in path.parents or not path.exists():
        raise ValueError(f"Không tìm thấy file trong app: {rel}")
    return path

def comfy_render_worker(job_id, base, char_rel, clip_rel, opts):
    job = COMFY_JOBS[job_id]
    try:
        job["status"] = "checking"
        status = comfy_status(base)
        if not status["ready"]:
            raise ValueError("ComfyUI chưa đủ node/model: "
                + ", ".join(status["missing_nodes"] + status["missing_models"]))
        job["status"] = "uploading"
        char_name = comfy_upload(base, _local_file(char_rel))
        clip_name = comfy_upload(base, _local_file(clip_rel))
        workflow = build_wan_animate_workflow(
            char_name, clip_name, status["models"],
            prompt=opts.get("prompt", ""), negative=opts.get("negative", ""),
            width=int(opts.get("width", 480)), height=int(opts.get("height", 832)),
            frames=int(opts.get("frames", 65)), fps=int(opts.get("fps", 16)),
            seed=int(opts.get("seed", 42)))
        job["status"] = "rendering"
        queued = comfy_json(base, "/prompt",
                            {"prompt": workflow, "client_id": job_id}, timeout=60)
        prompt_id = queued["prompt_id"]
        job["prompt_id"] = prompt_id
        deadline = time.time() + 4 * 3600
        while time.time() < deadline:
            history = comfy_json(base, f"/history/{prompt_id}", timeout=30)
            entry = history.get(prompt_id)
            if entry:
                status_info = entry.get("status") or {}
                if status_info.get("status_str") == "error":
                    raise ValueError("ComfyUI báo lỗi khi render: "
                                     + json.dumps(status_info)[:600])
                outputs = entry.get("outputs") or {}
                for out in outputs.values():
                    for item in (out.get("gifs") or out.get("videos") or []):
                        params = urllib.parse.urlencode({
                            "filename": item["filename"],
                            "subfolder": item.get("subfolder", ""),
                            "type": item.get("type", "output")})
                        data = fetch_url(base + "/view?" + params,
                                         timeout=300, limit=500 * 1024 * 1024)
                        dest = ROOT / "outputs" / safe_name(
                            f"motion-control-{job_id}.mp4")
                        dest.write_bytes(data)
                        job.update(status="done",
                                   output=f"outputs/{dest.name}",
                                   finished_at=datetime.now().isoformat(timespec="seconds"))
                        return
                if status_info.get("completed"):
                    raise ValueError("Render xong nhưng không thấy file video đầu ra")
            time.sleep(5)
        raise ValueError("Render quá 4 giờ, đã dừng chờ kết quả")
    except Exception as e:
        job.update(status="error", error=str(e))

def _which(cmd):
    from shutil import which
    return which(cmd)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"Motion Control Studio dang chay tai {url}  (Ctrl+C de dung)")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDa dung.")
