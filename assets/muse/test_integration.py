"""Run from project root: python -m unittest assets.muse.test_integration -v."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
import urllib.error

from .service import MuseService

ROOT = Path(__file__).resolve().parents[2]


class ServiceTest(unittest.TestCase):
    def test_csv_and_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            s = MuseService(d)
            self.assertEqual(s.import_file("accounts.csv", "\ufeffemail\nA@example.com\na@example.com\nB@example.com"),
                             {"added":2,"skipped":1})
            self.assertEqual(len(MuseService(d).snapshot()["accounts"]),2)
            with self.assertRaises(ValueError):
                s.dispatch("unknown",[])

    def test_packed_accounts_strip_sensitive_fields(self):
        with tempfile.TemporaryDirectory() as d:
            s = MuseService(d)
            payload = ['"sample@example.com|fake-secret|FAKE-OTP|session=FAKE-' + 'x'*3000 + '"',
                       'SAMPLE@example.com|fake-other', 'other@example.com']
            self.assertEqual(s.manager.add(payload), {"added":2,"skipped":1})
            self.assertEqual([a["name"] for a in s.snapshot()["accounts"]], ["sample@example.com","other@example.com"])
            self.assertNotIn(b"fake-secret",(Path(d)/"accounts.db").read_bytes())
            self.assertEqual(s.import_file("accounts.txt", "third@example.com|dummy|dummy|session=dummy"),{"added":1,"skipped":0})
            with self.assertRaises(ValueError):
                s.manager.add(["not-email|dummy|dummy"])

    def test_live_prepares_and_exports_only_existing_media(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            s=MuseService(root/"private",root/"outputs")
            job=s.dispatch("live_create",["video","Cảnh vườn hoa"])
            self.assertIn("result.mp4",job["prompt"])
            self.assertEqual(s.dispatch("live_jobs",[])[0]["files"],[])
            folder=Path(job["folder"])
            (folder/"result.mp4").write_bytes(b"test-media-placeholder")
            (folder/"private.txt").write_text("private")
            self.assertEqual([x["name"] for x in s.dispatch("live_jobs",[])[0]["files"]],["result.mp4"])
            result=s.dispatch("live_export",[job["id"],"result.mp4"])
            self.assertEqual((root/result["path"]).read_bytes(),b"test-media-placeholder")
            for filename in ("../private.txt","private.txt","not-existing.mp4"):
                with self.assertRaises(ValueError):
                    s.dispatch("live_export",[job["id"],filename])
            with self.assertRaises(ValueError):
                s.dispatch("live_folder",["../outside"])

    def test_legacy_account_label_sanitized(self):
        with tempfile.TemporaryDirectory() as d:
            s=MuseService(d)
            with s.manager.db() as db:
                db.execute("INSERT INTO accounts(id,name,created) VALUES(?,?,?)",
                    ("legacy-test","test@example.com|fake-old-secret|cookie=fake",time.time()))
            rows=MuseService(d).snapshot()["accounts"]
            self.assertEqual(rows[0]["name"],"test@example.com")
            self.assertEqual(rows[0]["status"],"unverified")

    def test_no_switch_and_quota(self):
        with tempfile.TemporaryDirectory() as d:
            s=MuseService(d)
            m=s.manager
            m.add(["A","B"])
            a,b=[v["id"] for v in m.snapshot()["accounts"]]
            m.update(a,{"status":"ready","accept":1,"quota":3,"image_threads":1})
            m.update(b,{"status":"ready","accept":1})
            for kind in ("image","image"):
                m.enqueue(a,kind,"demo")
            m.pause(False)
            m.tick(100)
            m.tick(110)
            data=m.snapshot()
            self.assertEqual([v["used"] for v in data["accounts"]],[3,0])
            self.assertEqual({t["state"] for t in data["tasks"]},{"queued","done"})
            self.assertTrue(all(t["account_id"]==a for t in data["tasks"]))


class HTTPTest(unittest.TestCase):
    def test_real_server_routes(self):
        with tempfile.TemporaryDirectory() as d:
            with socket.socket() as s:
                s.bind(("127.0.0.1",0))
                port=s.getsockname()[1]
            env=dict(os.environ,PORT=str(port),LOCALAPPDATA=d)
            proc=subprocess.Popen([sys.executable,str(ROOT/"server.py"),"--no-browser"],
                                  cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            base=f"http://127.0.0.1:{port}"
            def request(path, action=None, args=None, headers=None):
                headers={"X-Muse-Local":"1"} if headers is None else headers
                data=None
                if action is not None:
                    data=json.dumps({"action":action,"args":args or []}).encode()
                    headers={**headers,"Content-Type":"application/json"}
                try:
                    with urllib.request.urlopen(urllib.request.Request(base+path,data=data,headers=headers),timeout=3) as r:
                        return r.status,r.read()
                except urllib.error.HTTPError as e:
                    return e.code,e.read()
            def get(path):
                code,body=request(path)
                self.assertEqual(code,200)
                return body
            def snapshot():
                return json.loads(get("/api/muse/snapshot"))["data"]
            def act(name,*args):
                code,body=request("/api/muse/action",name,list(args))
                self.assertEqual(code,200,body)
                return json.loads(body)["data"]
            try:
                for _ in range(60):
                    try:
                        if request("/api/health")[0]==200: break
                    except OSError:
                        time.sleep(.1)
                self.assertEqual(json.loads(get("/api/health"))["version"],json.loads((ROOT/"version.json").read_text())["version"])
                self.assertIn(b'id="openMuse"',get("/"))
                self.assertIn(b'id="accountForm"',get("/assets/muse/index.html"))
                self.assertIn(b'id="modalError"',get("/assets/muse/index.html"))
                self.assertIn(b'id="liveForm"',get("/assets/muse/index.html"))
                self.assertIn(b"/api/muse/snapshot",get("/assets/muse/app.js"))
                self.assertIn("jobs",json.loads(get("/api/jobs")))
                self.assertEqual(request("/api/muse/snapshot",headers={})[0],403)
                self.assertEqual(request("/api/muse/action","seed",headers={"X-Muse-Local":"1","Origin":"https://other.example"})[0],403)
                self.assertEqual(request("/api/muse/snapshot",headers={"X-Muse-Local":"1","Host":"other.example"})[0],403)
                self.assertEqual(request("/api/muse/action","seed",headers={"X-Muse-Local":"1","Sec-Fetch-Site":"cross-site"})[0],403)
                self.assertEqual(act("add",["Test","test"]),{"added":1,"skipped":1})
                a=snapshot()["accounts"][0]["id"]
                act("update",a,{"status":"ready","accept":1,"quota":1})
                act("enqueue",a,"text","demo")
                act("pause",False)
                for _ in range(30):
                    time.sleep(.2)
                    if snapshot()["tasks"][0]["state"]=="done":break
                self.assertEqual(snapshot()["tasks"][0]["state"],"done")
                self.assertEqual(snapshot()["accounts"][0]["used"],1)
                self.assertTrue((Path(d)/"MotionControlStudio"/"MuseAccountManager"/"accounts.db").exists())
                self.assertEqual(request("/api/muse/action","unknown")[0],400)
            finally:
                proc.terminate()
                proc.wait(timeout=5)


if __name__=="__main__":
    unittest.main()
