"""Local database and deterministic, offline task simulator."""
import sqlite3
import re
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

COST = {"image": 3, "text": 1, "video": 12}
DURATION = {"image": 5, "text": 2, "video": 10}
STATES = ("unverified", "ready", "limited", "offline")


class Manager:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS accounts(
              id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
              note TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'unverified',
              accept INTEGER NOT NULL DEFAULT 0, used INTEGER NOT NULL DEFAULT 0,
              quota INTEGER NOT NULL DEFAULT 100, extra INTEGER NOT NULL DEFAULT 0,
              image_threads INTEGER NOT NULL DEFAULT 2, video_threads INTEGER NOT NULL DEFAULT 1,
              checked TEXT NOT NULL DEFAULT '', login_url TEXT NOT NULL DEFAULT '',
              created REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tasks(
              id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id),
              kind TEXT NOT NULL, prompt TEXT NOT NULL, cost INTEGER NOT NULL,
              state TEXT NOT NULL DEFAULT 'queued', created REAL NOT NULL,
              started REAL, finished REAL, message TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)
            # Earlier releases could store a pasted credential-bearing row as a label.
            # Preserve its account ID and jobs while removing the sensitive suffix.
            db.execute("PRAGMA secure_delete=ON")
            for row in db.execute("SELECT id,name FROM accounts WHERE instr(name,'|')>0").fetchall():
                candidate = row["name"].split("|",1)[0].strip().strip('"').strip()
                valid = bool(re.fullmatch(r'[^\s@|;,="<>]+@[^\s@|;,="<>]+\.[^\s@|;,="<>]+',candidate)) and len(candidate)<=200
                if not valid or db.execute("SELECT 1 FROM accounts WHERE name=? AND id<>?", (candidate,row["id"])).fetchone():
                    candidate = "Tài khoản cũ cần kiểm tra " + row["id"]
                db.execute("UPDATE accounts SET name=?,status='unverified',accept=0 WHERE id=?", (candidate,row["id"]))
            db.execute("UPDATE tasks SET state='interrupted', finished=?, message='Ứng dụng đã đóng; không tự chạy lại.' WHERE state='running'", (time.time(),))
            db.execute("INSERT OR REPLACE INTO settings VALUES('paused','1')")

    @contextmanager
    def db(self):
        with self.lock:
            con = sqlite3.connect(self.path, timeout=10)
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys=ON")
            try:
                yield con
                con.commit()
            except Exception:
                con.rollback()
                raise
            finally:
                con.close()

    @staticmethod
    def require(db, account_id):
        row = db.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
        if row is None:
            raise ValueError("Không tìm thấy tài khoản.")
        return row

    def add(self, names):
        if not isinstance(names, list) or len(names) > 500:
            raise ValueError("Tối đa 500 dòng mỗi lần.")
        added = skipped = 0
        with self.db() as db:
            for name in names:
                name = str(name).strip().lstrip("\ufeff").strip()
                if not name:
                    continue
                # Backward-compatible defense: preserve the email only, not secrets.
                if "|" in name:
                    name = name.split("|", 1)[0].strip().strip('"').strip()
                    if not re.fullmatch(r'[^\s@|;,="<>]+@[^\s@|;,="<>]+\.[^\s@|;,="<>]+', name):
                        raise ValueError("Dòng phân cách bằng | phải bắt đầu bằng email hợp lệ.")
                if not name or len(name) > 200 or any(ord(c) < 32 for c in name) or ";" in name or "=" in name:
                    raise ValueError("Tên tài khoản không hợp lệ. Chỉ dùng tên hoặc email.")
                cur = db.execute("INSERT OR IGNORE INTO accounts(id,name,created) VALUES(?,?,?)",
                                 (uuid.uuid4().hex, name, time.time()))
                added += cur.rowcount
                skipped += 1 - cur.rowcount
        return {"added": added, "skipped": skipped}

    def seed(self):
        with self.db() as db:
            for name, status, used, accept, extra in [
                ("studio.demo@example.com", "ready", 28, 1, 20),
                ("video.demo@example.com", "limited", 100, 0, 0),
                ("creative.demo@example.com", "ready", 64, 1, 10),
                ("new.demo@example.com", "unverified", 0, 0, 0),
            ]:
                db.execute("""INSERT OR IGNORE INTO accounts
                    (id,name,status,used,accept,extra,note,created) VALUES(?,?,?,?,?,?,?,?)""",
                    (uuid.uuid4().hex, name, status, used, accept, extra, "Dữ liệu mẫu", time.time()))

    def update(self, account_id, fields):
        allowed = {"note", "status", "accept", "used", "quota", "extra", "image_threads", "video_threads", "login_url"}
        if not isinstance(fields, dict) or not fields or set(fields) - allowed:
            raise ValueError("Thuộc tính không hợp lệ.")
        clean = dict(fields)
        if "status" in clean and clean["status"] not in STATES:
            raise ValueError("Trạng thái không hợp lệ.")
        ranges = {"used": (0, 1000000), "quota": (1, 1000000), "extra": (0, 1000000),
                  "image_threads": (1, 10), "video_threads": (1, 3), "accept": (0, 1)}
        for k, (lo, hi) in ranges.items():
            if k in clean:
                clean[k] = int(clean[k])
                if not lo <= clean[k] <= hi:
                    raise ValueError(f"{k}: cần nằm trong khoảng {lo}–{hi}.")
        for k in ("note", "login_url"):
            if k in clean:
                clean[k] = str(clean[k]).strip()
                if len(clean[k]) > 1000:
                    raise ValueError("Nội dung quá dài.")
        with self.db() as db:
            current = dict(self.require(db, account_id))
            if set(clean) & {"used", "quota", "extra"} and db.execute(
                "SELECT 1 FROM tasks WHERE account_id=? AND state='running'", (account_id,)).fetchone():
                raise ValueError("Chờ tác vụ đang chạy kết thúc trước khi chỉnh quota.")
            current.update(clean)
            if current["used"] > current["quota"] + current["extra"]:
                raise ValueError("Mức đã dùng không thể vượt tổng quota.")
            db.execute("UPDATE accounts SET " + ",".join(k+"=?" for k in clean) + " WHERE id=?",
                       (*clean.values(), account_id))

    def check(self, account_id=None):
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with self.db() as db:
            if account_id:
                self.require(db, account_id)
                db.execute("UPDATE accounts SET checked=? WHERE id=?", (stamp, account_id))
            else:
                db.execute("UPDATE accounts SET checked=?", (stamp,))
        # Deliberately never validates a web login or requests live quota.

    def delete(self, account_id):
        with self.db() as db:
            self.require(db, account_id)
            if db.execute("SELECT 1 FROM tasks WHERE account_id=? AND state IN ('running','queued')", (account_id,)).fetchone():
                raise ValueError("Hủy hoặc hoàn tất tác vụ của tài khoản trước khi xóa.")
            db.execute("DELETE FROM tasks WHERE account_id=?", (account_id,))
            db.execute("DELETE FROM accounts WHERE id=?", (account_id,))

    def enqueue(self, account_id, kind, prompt):
        if kind not in COST:
            raise ValueError("Loại tác vụ không hợp lệ.")
        prompt = str(prompt).strip()
        if not prompt or len(prompt) > 4000:
            raise ValueError("Nhập mô tả từ 1–4000 ký tự.")
        with self.db() as db:
            self.require(db, account_id)
            db.execute("INSERT INTO tasks(id,account_id,kind,prompt,cost,created) VALUES(?,?,?,?,?,?)",
                       (uuid.uuid4().hex, account_id, kind, prompt, COST[kind], time.time()))

    def cancel(self, task_id):
        with self.db() as db:
            changed = db.execute("""UPDATE tasks SET state='cancelled',finished=?,message='Đã hủy; quota đã trừ khi bắt đầu không hoàn lại.'
                WHERE id=? AND state IN ('queued','running')""", (time.time(), task_id)).rowcount
            if not changed:
                raise ValueError("Tác vụ đã kết thúc hoặc không tồn tại.")

    def pause(self, value):
        with self.db() as db:
            db.execute("UPDATE settings SET value=? WHERE key='paused'", ("1" if value else "0",))

    def tick(self, now=None):
        now = time.time() if now is None else now
        with self.db() as db:
            for t in db.execute("SELECT * FROM tasks WHERE state='running'").fetchall():
                if now - t["started"] >= DURATION[t["kind"]]:
                    db.execute("UPDATE tasks SET state='done',finished=?,message='Mô phỏng hoàn tất; không tạo tệp media.' WHERE id=?", (now, t["id"]))
            if db.execute("SELECT value FROM settings WHERE key='paused'").fetchone()[0] == "1":
                return
            for t in db.execute("SELECT * FROM tasks WHERE state='queued' ORDER BY created,id").fetchall():
                a = self.require(db, t["account_id"])
                reason = ""
                if a["status"] != "ready" or not a["accept"]:
                    reason = "Tài khoản chưa sẵn sàng hoặc đã tắt nhận việc."
                elif a["used"] + t["cost"] > a["quota"] + a["extra"]:
                    reason = "Không đủ quota demo; không đổi tài khoản."
                else:
                    is_video = t["kind"] == "video"
                    lim = a["video_threads" if is_video else "image_threads"]
                    group = "kind='video'" if is_video else "kind IN ('image','text')"
                    active = db.execute(f"SELECT COUNT(*) FROM tasks WHERE account_id=? AND state='running' AND {group}", (a["id"],)).fetchone()[0]
                    if active >= lim:
                        reason = "Đang chờ luồng trống."
                if reason:
                    db.execute("UPDATE tasks SET message=? WHERE id=?", (reason, t["id"]))
                    continue
                db.execute("UPDATE accounts SET used=used+? WHERE id=?", (t["cost"], a["id"]))
                db.execute("UPDATE tasks SET state='running',started=?,message='Đang mô phỏng cục bộ' WHERE id=?", (now, t["id"]))

    def snapshot(self):
        with self.db() as db:
            return {
                "accounts": [dict(a) for a in db.execute("SELECT * FROM accounts ORDER BY created,id")],
                "tasks": [dict(t) for t in db.execute("""SELECT tasks.*, accounts.name AS account_name
                    FROM tasks JOIN accounts ON accounts.id=tasks.account_id ORDER BY tasks.created DESC""")],
                "paused": db.execute("SELECT value FROM settings WHERE key='paused'").fetchone()[0] == "1",
                "data_path": str(self.path.parent),
            }
