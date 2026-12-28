"""Local-only Muse simulator service for Motion Control Studio.

All persistent account state is outside the HTTP document root.
Playwright is optional, and only needed for manually opening a browser.
"""
import csv
import importlib.util
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import threading

from .manager import Manager
from .browser import validate_url
from .live import LiveMuse

DATA = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share") / "MotionControlStudio" / "MuseAccountManager"


class MuseService:
    def __init__(self, data=DATA, outputs=None):
        self.data = Path(data)
        self.manager = Manager(self.data / "accounts.db")
        self.live = LiveMuse(self.data, outputs or Path(__file__).resolve().parents[2] / "outputs")
        self.sessions = {}
        self.lock = threading.RLock()

    def snapshot(self):
        state = self.manager.snapshot()
        with self.lock:
            state["browser_open"] = [k for k, p in self.sessions.items() if p.poll() is None]
            state["browser_errors"] = [k for k, p in self.sessions.items() if p.poll() not in (None, 0)]
        state["playwright_available"] = importlib.util.find_spec("playwright") is not None
        return state

    def login(self, account_id, url):
        url = validate_url(url)
        if not re.fullmatch(r"[a-f0-9]{32}", account_id):
            raise ValueError("ID tài khoản không hợp lệ.")
        if importlib.util.find_spec("playwright") is None:
            raise ValueError("Chưa cài Playwright. Chạy assets/muse/install-browser.bat rồi thử lại.")
        with self.lock:
            self.manager.update(account_id, {"login_url": url})
            existing = self.sessions.get(account_id)
            if existing and existing.poll() is None:
                raise ValueError("Profile này đang mở.")
            self.data.mkdir(parents=True, exist_ok=True)
            profile = self.data / "profiles" / account_id
            with open(self.data / "browser.log", "a", encoding="utf-8") as log:
                self.sessions[account_id] = subprocess.Popen(
                    [sys.executable, "-m", "assets.muse.browser", str(profile), url],
                    stdout=log, stderr=log, stdin=subprocess.DEVNULL)

    def delete(self, account_id):
        with self.lock:
            session = self.sessions.get(account_id)
            if session and session.poll() is None:
                raise ValueError("Đóng trình duyệt đăng nhập trước khi xóa.")
            self.manager.delete(account_id)

    def import_file(self, filename, content):
        if not isinstance(content, str) or len(content.encode("utf-8")) > 1_000_000:
            raise ValueError("File tối đa 1 MB, định dạng UTF-8.")
        content = content.lstrip("\ufeff")
        if str(filename).lower().endswith(".csv"):
            rows = list(csv.reader(io.StringIO(content)))
            names = [r[0] for r in rows if r]
            if names and names[0].strip().lower() in ("email", "name", "account", "tài khoản"):
                names.pop(0)
        elif str(filename).lower().endswith(".txt"):
            names = content.splitlines()
        else:
            raise ValueError("Chỉ hỗ trợ file TXT hoặc CSV.")
        return self.manager.add(names)

    def dispatch(self, action, args):
        if not isinstance(args, list):
            raise ValueError("Tham số không hợp lệ.")
        m = self.manager
        actions = {
            "add": m.add, "seed": m.seed, "update": m.update, "check": m.check,
            "delete": self.delete, "enqueue": m.enqueue, "cancel": m.cancel,
            "pause": m.pause, "login": self.login, "import_file": self.import_file,
            "live_status": self.live.status, "live_create": self.live.create, "live_jobs": self.live.jobs,
            "live_launch": self.live.launch, "live_folder": self.live.open_folder, "live_export": self.live.export,
        }
        if action not in actions:
            raise ValueError("Thao tác không hợp lệ.")
        if action == "update" and len(args) == 2 and isinstance(args[1], dict):
            if "login_url" in args[1] and args[1]["login_url"]:
                args[1]["login_url"] = validate_url(args[1]["login_url"])
        return actions[action](*args)


_service = None
_lock = threading.Lock()


def get_service():
    global _service
    with _lock:
        if _service is None:
            _service = MuseService()
            def worker():
                import time
                while True:
                    time.sleep(0.5)
                    try:
                        _service.manager.tick()
                    except Exception as exc:
                        print("Muse simulator:", exc, file=sys.stderr)
            threading.Thread(target=worker, daemon=True, name="muse-simulator").start()
        return _service
