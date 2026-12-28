"""Interactive handoff to the official Muse Code CLI.

No authentication tokens are read or written by Studio. No headless commands,
prompt injection into a terminal, or account switching.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import uuid

MEDIA_TYPES = {".mp4", ".mov", ".webm", ".png", ".jpg", ".jpeg", ".webp"}


class LiveMuse:
    def __init__(self, data, outputs):
        self.root = Path(data) / "live"
        self.outputs = Path(outputs)
        self.lock = threading.RLock()
        self.process = None

    @staticmethod
    def executable():
        # Official Windows installer provides a native binary on PATH.
        return shutil.which("muse.exe" if os.name == "nt" else "muse")

    def status(self):
        with self.lock:
            return {"installed": bool(self.executable()), "windows": os.name == "nt",
                    "terminal_open": self.process is not None and self.process.poll() is None,
                    "environment_api_key": bool(os.environ.get("META_API_KEY"))}

    def _directory(self, job_id):
        if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f]{32}", job_id):
            raise ValueError("Mã tác vụ không hợp lệ.")
        folder = self.root / job_id
        if not folder.is_dir() or folder.is_symlink() or folder.resolve().parent != self.root.resolve():
            raise ValueError("Không tìm thấy thư mục tác vụ.")
        return folder

    def create(self, kind, prompt):
        if kind not in ("image", "video"):
            raise ValueError("Chọn ảnh hoặc video.")
        if not isinstance(prompt, str) or not 0 < len(prompt.strip()) <= 4000:
            raise ValueError("Nhập mô tả từ 1 đến 4000 ký tự.")
        job_id = uuid.uuid4().hex
        folder = self.root / job_id
        folder.mkdir(parents=True, exist_ok=False)
        result = "result.mp4" if kind == "video" else "result.png"
        command = ("Tạo video thật bằng Muse Video" if kind == "video" else "Tạo ảnh thật bằng Muse Image")
        prepared = f"{command} theo mô tả dưới đây. Lưu file kết quả trong thư mục hiện tại với tên {result}.\n\n{prompt.strip()}"
        info = {"id": job_id, "kind": kind, "prompt": prepared, "result": result}
        (folder / "studio-job.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        return {**info, "folder": str(folder)}

    def jobs(self):
        if not self.root.is_dir():
            return []
        results = []
        for folder in sorted(self.root.iterdir(), key=lambda f: f.name):
            try:
                safe = self._directory(folder.name)
                if (safe / "studio-job.json").is_symlink():
                    continue
                info = json.loads((safe / "studio-job.json").read_text(encoding="utf-8"))
                if not isinstance(info, dict) or info.get("id") != folder.name or info.get("kind") not in ("image","video"):
                    continue
                results.append({**info, "folder": str(safe), "files": self._files(safe)})
            except (OSError, ValueError, TypeError):
                continue
        return results

    @staticmethod
    def _files(folder):
        files = []
        for f in folder.iterdir():
            if f.is_symlink() or not f.is_file() or f.suffix.lower() not in MEDIA_TYPES or f.resolve().parent != folder.resolve():
                continue
            files.append({"name": f.name, "bytes": f.stat().st_size})
        return sorted(files, key=lambda f: f["name"])

    def launch(self, job_id):
        folder = self._directory(job_id)
        if os.name != "nt":
            raise ValueError("Mở terminal từ Studio được thiết kế cho Windows.")
        with self.lock:
            exe = self.executable()
            if not exe:
                raise ValueError("Chưa tìm thấy Muse Code. Cài theo tài liệu Meta, sau đó khởi động lại Studio.")
            if os.environ.get("META_API_KEY"):
                raise ValueError("Đang có META_API_KEY trong môi trường. Hãy mở Studio từ phiên Windows không chứa key nếu muốn đăng nhập tài khoản.")
            if self.process is not None and self.process.poll() is None:
                raise ValueError("Muse Code đang mở. Đóng phiên terminal cũ trước khi mở phiên khác.")
            self.process = subprocess.Popen([exe], cwd=folder, creationflags=subprocess.CREATE_NEW_CONSOLE)
        return {"opened": True}

    def open_folder(self, job_id):
        folder = self._directory(job_id)
        if os.name != "nt":
            raise ValueError("Mở thư mục tự động chỉ hỗ trợ Windows.")
        os.startfile(str(folder))
        return {"opened": True}

    def export(self, job_id, filename):
        folder = self._directory(job_id)
        if not isinstance(filename, str) or not filename or Path(filename).name != filename or filename not in {x["name"] for x in self._files(folder)}:
            raise ValueError("Không tìm thấy file ảnh/video hợp lệ trong thư mục tác vụ.")
        src = folder / filename
        # Never serve private workspace directly. Copy only the user's chosen media.
        dest_dir = self.outputs / "muse-live"
        dest_dir.mkdir(parents=True, exist_ok=True)
        if dest_dir.is_symlink() or dest_dir.resolve().parent != self.outputs.resolve():
            raise ValueError("Thư mục xuất không hợp lệ.")
        out = dest_dir / (job_id + "-" + uuid.uuid4().hex[:8] + src.suffix.lower())
        shutil.copy2(src, out)
        return {"path":"outputs/muse-live/" + out.name, "bytes":out.stat().st_size}
