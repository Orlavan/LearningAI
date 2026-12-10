import hashlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from http.cookies import SimpleCookie
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import providers
import server
import studio


class RequestSocket:
    def __init__(self, wire):
        self.wire = wire
        self.reply = bytearray()

    def makefile(self, *args):
        return io.BytesIO(self.wire)

    def sendall(self, data):
        self.reply.extend(data)


class Workspace(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"ORON_MODE": "demo"})
        env.start()
        self.addCleanup(env.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        server.initialize(self.path)

    def call(self, path, data=None, token=None):
        body = json.dumps(data).encode() if data is not None else b""
        head = [("POST" if body else "GET") + " /api/" + path + " HTTP/1.0",
                "Host: localhost:8765", "Content-Type: application/json", "Content-Length: " + str(len(body))]
        if token:
            head.append("Cookie: oron_session=" + token)
        sock = RequestSocket(("\r\n".join(head) + "\r\n\r\n").encode() + body)
        server.Handler(sock, ("127.0.0.1", 12400), SimpleNamespace(hosts={"localhost:8765"}))
        hdrs, raw = bytes(sock.reply).split(b"\r\n\r\n", 1)
        headers = hdrs.decode("latin-1").splitlines()
        code = int(headers[0].split()[1])
        cookie = next((h.split(": ",1)[1] for h in headers[1:] if h.lower().startswith("set-cookie:")), "")
        return code, json.loads(raw), cookie

    def register(self, login, extra=False):
        code, _, header = self.call("register", dict(name=login, accent="#aabbcc", login=login, password="test account password", newWorkspace=extra))
        self.assertEqual(code, 200)
        cookie = SimpleCookie(header)["oron_session"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(int(cookie["max-age"]), server.SESSION_SECONDS)
        return cookie.value

    def test_returning_workspace_per_user_expiry_logout_and_isolation(self):
        self.assertTrue(self.call("state")[1]["needsSetup"])
        token = self.register("alice")
        self.assertFalse(self.call("state")[1]["needsSetup"])
        self.assertEqual(self.call("register", dict(name="accidental", accent="#cccccc", login="x", password="long enough password"))[0], 400)
        p = self.call("projects", dict(title="movie", template="media"), token)[1]
        film = p["films"][0]["id"]
        self.assertEqual(self.call("resume", dict(project=p["id"], film=film), token)[0], 200)
        with patch.dict(os.environ, {"ORON_MODE":"live"}), patch.object(providers, "catalog", return_value={"models":[]}):
            server.initialize(self.path)
            state = self.call("state", token=token)[1]
            self.assertEqual(state["resume"], {"project": p["id"], "film":film})
            self.assertEqual(state["projects"][0]["id"], p["id"])
        other = self.register("separate", extra=True)
        self.assertEqual(self.call("state", token=other)[1]["resume"]["project"], None)
        self.assertEqual(self.call("resume", dict(project=p["id"], film=film), other)[0], 404)
        key = hashlib.sha256(token.encode()).hexdigest()
        with server.database(True) as db:
            db.execute("UPDATE sessions SET expires=? WHERE token=?", (time.time()+3600, key))
        self.assertIn("Max-Age=2592000", self.call("state", token=token)[2])
        self.call("logout", {}, token)
        self.assertIsNone(self.call("state",token=token)[1]["user"])
        _, _, hdr = self.call("login", {"login":"alice","password":"test account password"})
        again = SimpleCookie(hdr)["oron_session"].value
        self.assertEqual(self.call("state", token=again)[1]["resume"]["film"], film)
        with server.database(True) as db:
            db.execute("UPDATE sessions SET expires=0")
        self.assertIsNone(self.call("state",token=again)[1]["user"])
        self.assertFalse(self.call("state",token=again)[1]["needsSetup"])

    def test_worker_checkpoints_completed_takes_before_next_receipt(self):
        token = self.register("editor")
        p = self.call("projects", dict(template="report",title="example"), token)[1]
        with server.database(True) as db:
            org = db.execute("SELECT id FROM orgs").fetchone()[0]
            p = server.getp(db, org, p["id"])
            s = studio.scene("test scene")
            p.update(scenes=[s],stage="rendering",job={"type":"takes","ids":[s["id"]]})
            server.setup_job(db, org, p)
            server.save(db, org, p)
        calls = []
        def render_take(folder, brand, doc, scene, variant):
            calls.append(variant)
            if len(calls) == 2:
                raise providers.PendingGeneration("resume me")
            return dict(id=studio.uid(), file=studio.uid()+".mp4", duration=4)
        with patch.object(server.render, "raw", render_take), patch.object(server.traceback, "print_exc"):
            server.worker(org, p["id"])
            with server.database(True) as db:
                paused = server.getp(db, org, p["id"])
                self.assertTrue(paused["job"]["paused"])
                self.assertEqual(len(paused["scenes"][0]["takes"]), 1)
                server.resume_job(paused)
                server.save(db, org, paused)
            server.worker(org, p["id"])
        with server.database() as db:
            done = server.getp(db, org, p["id"])
            self.assertEqual(done["stage"], "takes")
            self.assertNotIn("job", done)
        self.assertEqual(calls,[0,1,1])

    def test_workspace_opens_offline_and_discovery_releases_database(self):
        token = self.register("producer")
        sound = {"model":"example/tts","voice":"fixture"}
        def discover(*args, **kwargs):
            db = server.connect()
            try:
                db.execute("PRAGMA busy_timeout=0")
                db.execute("BEGIN IMMEDIATE")
            finally:
                db.close()
            return {"models":[{"id": sound["model"], "voices":[sound["voice"]]}], "source":"openrouter"}
        with patch.dict(os.environ, {"ORON_MODE":"live"}), patch.object(providers, "catalog", side_effect=discover) as calls:
            self.assertEqual(self.call("state", token=token)[0], 200)
            self.assertEqual(self.call("models?type=video")[0], 403)
            calls.assert_not_called()
            self.assertEqual(self.call("models?type=speech", token=token)[0], 200)
            self.assertEqual(self.call("speech", sound, token=token)[0], 200)
            self.assertEqual(self.call("state", token=token)[1]["speech"], sound)

    def test_unknown_provider_id_reconciles_via_local_operator(self):
        token = self.register("operator")
        result = self.call("projects", dict(template="report",title="recovery"), token)[1]
        with server.database(True) as db:
            org = db.execute("SELECT id FROM orgs").fetchone()[0]
            doc = server.getp(db, org, result["id"])
            scene = studio.scene("approved take")
            local = studio.uid()
            doc.update(scenes=[scene], stage="rendering", job=dict(type="takes", mode="live", token=local,
                targets={scene["id"]:2}, ids=[scene["id"]], paused=True, uncertain=True))
            server.save(db, org, doc)
        receipt = server.folder(org, doc["id"]) / f"{local}-{scene['id']}-0.job.json"
        providers.write_receipt(receipt, {"state":"submitting"})
        with patch.dict(os.environ, {"ORON_MODE":"live"}):
            body = {"rev":doc["rev"], "action":"resumeJob", "providerJobId":"untrusted"}
            self.assertEqual(self.call("project/"+doc["id"], body, token)[0], 400)
        with patch("builtins.print"):
            server.reconcile(local,"verified-id")
        self.assertEqual(json.loads(receipt.read_text())["id"], "verified-id")
        with server.database() as db:
            job = server.getp(db, org, doc["id"])["job"]
        self.assertTrue(job["paused"])
        self.assertFalse(job["uncertain"])

    def test_new_narration_snapshots_voice_and_recovers_previous_cut(self):
        token = self.register("director")
        result = self.call("projects", dict(template="report", title="narration"), token)[1]
        original = dict(model="example/speech", voice="old")
        replacement = dict(model="example/speech", voice="new")
        with patch.dict(os.environ, {"ORON_MODE":"live"}), server.database(True) as db:
            org = db.execute("SELECT id FROM orgs").fetchone()[0]
            db.execute("INSERT INTO org_speech VALUES(?,?)", (org, json.dumps(replacement)))
            doc = server.getp(db, org, result["id"])
            doc.update(speech=original, job=dict(type="films", ids=[]))
            server.setup_job(db, org, doc, "film")
            self.assertEqual(doc["speech"], original)
            scene = studio.scene("already approved")
            doc.update(scenes=[scene], stage="assembling", job=dict(type="narration", ids=[scene["id"]]))
            server.setup_job(db, org, doc, "renarrate")
            local_id = doc["job"]["token"]
            self.assertEqual(doc["job"]["speech"], replacement)
            server.save(db, org, doc)
        def fail(folder, theme, working, sid, speech, generation):
            self.assertEqual((sid, speech, generation), (scene["id"], replacement, local_id))
            working["speech"] = {"voice":"partially modified"}
            raise providers.HTTPFailure(402)
        with patch.object(server.render, "renarrate", fail, create=True), patch.object(server.traceback, "print_exc"):
            server.worker(org, doc["id"])
        with server.database() as db:
            saved = server.getp(db, org, doc["id"])
        self.assertEqual(saved["stage"], "editor")
        self.assertNotIn("job", saved)
        self.assertEqual(saved["speech"], original)
        self.assertEqual(saved["films"], doc["films"])
