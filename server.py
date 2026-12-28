#!/usr/bin/env python3
"""Motion Control Studio - local server, Python stdlib only (no pip install).

Run:  python server.py   ->  http://127.0.0.1:8765
Files stay on this machine: uploads/, jobs/, outputs/
API keys are NOT stored by this server; the browser keeps them locally
and sends them only to the provider the user chose (adapter step).
"""
import io, json, os, re, shutil, subprocess, sys, threading, time, urllib.request, webbrowser, zipfile
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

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
    return new_version

def apply_update(repo, branch):
    url = f"https://codeload.github.com/{repo}/zip/refs/heads/{branch}"
    return apply_update_zip(fetch_url(url, timeout=120))

def restart_server():
    time.sleep(1.0)
    os.execv(sys.executable, [sys.executable, str(ROOT / "server.py"), "--no-browser"])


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

    def do_GET(self):
        p = urlparse(self.path)
        if p.path == "/api/health":
            return self.send_json({"ok": True, "app": "Motion Control Studio",
                                   "version": current_version(),
                                   "ffmpeg": bool(_which("ffmpeg"))})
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
