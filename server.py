#!/usr/bin/env python3
"""Local-only OrOn application server. No hosted services needed for demo mode."""
import argparse
import base64
import contextlib
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import subprocess
import tempfile
import threading
import time
import traceback
from functools import partial
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from PIL import Image, ImageOps
import exports
import media_editor
import production
import providers
import render
from studio import (
    TEMPLATES,
    SAMPLE,
    Rule,
    find,
    mutate,
    need,
    project,
    selected,
    uid,
    clean,
)

ROOT = Path(__file__).resolve().parent
SESSION_SECONDS = 30 * 86400


def mode():
    return "live" if providers.live() else "demo"


def pack(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def connect():
    db = sqlite3.connect(INSTANCE / "studio.db", timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


@contextlib.contextmanager
def database(write=False):
    db = connect()
    try:
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except:
        db.rollback()
        raise
    finally:
        db.close()


def initialize(path):
    global INSTANCE
    INSTANCE = path.resolve()
    INSTANCE.mkdir(parents=True, exist_ok=True, mode=0o700)
    marker = INSTANCE / ".oron-instance"
    expected_marker = "OrOn Studio v2\n"
    if marker.exists():
        previous = marker.read_text()
        if previous not in ("OrOn Studio v1 / demo\n", "OrOn Studio v1 / live\n", expected_marker):
            raise SystemExit("Unknown instance")
    elif any(INSTANCE.iterdir()):
        raise SystemExit("Choose a new, empty instance directory")
    else:
        marker.write_text(expected_marker)
    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(
            """
        CREATE TABLE IF NOT EXISTS orgs(id TEXT PRIMARY KEY, brand TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,login TEXT UNIQUE NOT NULL,salt BLOB NOT NULL,pwd BLOB NOT NULL,org TEXT NOT NULL REFERENCES orgs(id),role TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user TEXT NOT NULL REFERENCES users(id),expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,org TEXT NOT NULL REFERENCES orgs(id),doc TEXT NOT NULL,updated REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS project_org ON projects(org);
        CREATE TABLE IF NOT EXISTS workspace_prefs(user TEXT PRIMARY KEY REFERENCES users(id),
            project TEXT REFERENCES projects(id), film TEXT);
        CREATE TABLE IF NOT EXISTS org_speech(org TEXT PRIMARY KEY REFERENCES orgs(id), settings TEXT NOT NULL);
        """
        )


def pwd(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def account(db, b, org, role):
    login = clean(b["login"], 80).casefold()
    pw = clean(b["password"], 160)
    need(len(pw) >= 10, "נדרשת סיסמה של עשרה תווים לפחות")
    id = uid()
    salt = secrets.token_bytes(16)
    try:
        db.execute(
            "INSERT INTO users VALUES (?,?,?,?,?,?)",
            (id, login, salt, pwd(pw, salt), org, role),
        )
    except sqlite3.IntegrityError:
        raise Rule("שם המשתמש כבר בשימוש")
    return id


def new_session(db, id):
    token = secrets.token_urlsafe(36)
    db.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?)",
        (hashlib.sha256(token.encode()).hexdigest(), id, time.time() + SESSION_SECONDS),
    )
    return token


def image_data(value):
    if not value:
        return ""
    need(
        isinstance(value, str)
        and len(value) < 2700000
        and re.match(r"^data:image/(png|jpeg|webp);base64,", value),
        "פורמט תמונה לא נתמך",
    )
    try:
        raw = base64.b64decode(value.split(",", 1)[1], validate=True)
        im = Image.open(io.BytesIO(raw))
        need(
            im.format in ("JPEG", "PNG", "WEBP") and im.width * im.height <= 16_000_000,
            "תמונה גדולה מדי",
        )
        im = ImageOps.exif_transpose(im).convert("RGBA")
        im.thumbnail((800, 800))
        out = io.BytesIO()
        im.save(out, "PNG")
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()
    except (ValueError, OSError, Image.DecompressionBombError):
        raise Rule("התמונה אינה תקינה")


def brand(b):
    accent = b.get("accent", "")
    need(
        isinstance(accent, str) and re.fullmatch("#[0-9a-fA-F]{6}", accent),
        "נדרש צבע תקין",
    )
    v = [int(accent[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    l = sum(
        k * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)
        for k, x in zip((0.2126, 0.7152, 0.0722), v)
    )
    return dict(
        name=clean(b["name"], 70),
        accent=accent,
        ink="#11141c" if l > 0.21 else "#ffffff",
        logo=image_data(b.get("logo")),
    )


def folder(org, pid):
    result = INSTANCE / "media" / org / pid
    result.mkdir(parents=True, exist_ok=True)
    return result


def getp(db, org, id):
    row = db.execute(
        "SELECT doc FROM projects WHERE org=? AND id=?", (org, id)
    ).fetchone()
    if not row:
        raise LookupError()
    return media_editor.normalize_project(json.loads(row["doc"]))


def save(db, org, p):
    p["rev"] += 1
    db.execute(
        "UPDATE projects SET doc=?,updated=? WHERE id=? AND org=?",
        (pack(p), time.time(), p["id"], org),
    )


def compact(p):
    return {
        **{k: v for k, v in p.items() if k != "approvedEdition"},
        "activeVersion": p.get("approvedEdition", {}).get("version"),
        "history": [
            {k: v[k] for k in ("version", "title", "stage", "sourceName")}
            for v in p["history"]
        ],
    }


def speech_settings(db, org):
    row = db.execute("SELECT settings FROM org_speech WHERE org=?", (org,)).fetchone()
    return json.loads(row[0]) if row else providers.default_speech()


def session_user(db, key):
    return db.execute(
        "SELECT u.*,o.brand,s.expires FROM users u JOIN sessions s ON s.user=u.id "
        "JOIN orgs o ON o.id=u.org WHERE s.token=? AND s.expires>?", (key, time.time())
    ).fetchone()


def project_summary(p):
    summary = {k: p[k] for k in ("id", "title", "stage", "version", "template")}
    summary["style"] = p.get("style")
    summary["activity"] = p.get("activity")
    summary["scenesCount"] = len([s for s in p.get("scenes", []) if s.get("selected")])
    summary["questionsCount"] = len(p.get("questions", []))
    summary["previewVideo"] = next(
        (f["output"]["mp4"] for f in p.get("films", []) if (f.get("output") or {}).get("mp4")),
        None,
    )
    if not summary["previewVideo"]:
        summary["previewVideo"] = next(
            (t["file"] for s in p["scenes"] for t in s["takes"] if t["id"] == s["chosen"]), None)
    if p["template"] == "media":
        assets = {a["id"]: a for a in p.get("assets", [])}
        film = p["films"][0]
        clips = film.get("draftClips", film["clips"])
        source = next((assets[c["sourceId"]] for c in clips
                       if assets.get(c["sourceId"], {}).get("kind") == "video"), None)
        if source:
            if not summary["previewVideo"] or film.get("draftClips"):
                summary["previewVideo"] = source["file"]
        elif clips:
            summary["previewVideo"] = None
            summary["waveform"] = assets.get(clips[0]["sourceId"], {}).get("waveform", [])
    if summary["previewVideo"]:
        filename = Path(summary["previewVideo"]).with_suffix(".jpg").name
        summary["poster"] = f"/media/{p['id']}/{filename}"
    return summary


def state(db, user):
    base = dict(
        templates=TEMPLATES, styles=production.catalog(), sample=SAMPLE, mode=mode(),
        needsSetup=db.execute("SELECT 1 FROM orgs LIMIT 1").fetchone() is None,
    )
    if not user:
        return {**base, "user": None}
    rows = db.execute(
        "SELECT doc FROM projects WHERE org=? ORDER BY updated DESC", (user["org"],)
    )
    last = db.execute(
        "SELECT w.project,w.film FROM workspace_prefs w JOIN projects p ON p.id=w.project "
        "WHERE w.user=? AND p.org=?", (user["id"], user["org"])
    ).fetchone()
    catalog = providers.catalog_snapshot()
    return {
        **base,
        "user": {"login": user["login"], "role": user["role"]},
        "resume": dict(last) if last else dict(project=None, film=None),
        "models": catalog["models"],
        "modelError": catalog.get("error", ""),
        "modelSource": catalog["source"],
        "speech": speech_settings(db, user["org"]),
        "brand": json.loads(user["brand"]),
        "projects": [
            project_summary(p)
            for (raw,) in rows
            for p in [json.loads(raw)]
        ],
    }


def setup_job(db, org, p, action=None):
    job = p["job"]
    job.update(token=uid(), mode=mode())
    if job["type"] == "narration":
        job["speech"] = speech_settings(db, org)
    elif job["type"] == "films":
        if action == "assemble":
            p["speech"] = speech_settings(db, org)
    else:
        count = 1 if job["type"] == "extra" else 2
        job["targets"] = {
            sid: len(find(p["scenes"], sid)["takes"]) + count for sid in job["ids"]
        }


def resume_job(p):
    job = p.get("job", {})
    need(job.get("paused"), "אין משימה מושהית")
    need(job.get("mode") == mode(), "יש לחזור למצב ההפקה המקורי כדי להמשיך")
    need(not job.get("uncertain"), "נדרש בירור של תוצאת הבקשה ב־OpenRouter")
    job.pop("paused", None)
    job.pop("uncertain", None)


def checkpoint(org, p):
    with database(True) as db:
        current = getp(db, org, p["id"])
        p["rev"] = current["rev"]
        save(db, org, p)


def worker(org, pid):
    try:
        with database() as db:
            p = getp(db, org, pid)
            theme = json.loads(
                db.execute("SELECT brand FROM orgs WHERE id=?", (org,)).fetchone()[0]
            )
        job = p["job"]
        files = folder(org, pid)
        while job["ids"]:
            id = job["ids"][0]
            p["progress"] = f'נותרו {len(job["ids"])} רכיבים להפקה'
            checkpoint(org, p)
            if job["type"] == "films":
                f = find(p["films"], id)
                f["output"] = render.output(files, theme, p, f)
            elif job["type"] == "narration":
                render.renarrate(files, theme, p, id, job["speech"], job["token"])
            else:
                s = find(p["scenes"], id)
                while len(s["takes"]) < job["targets"][id]:
                    variant = len(s["takes"])
                    s["takes"].append(render.raw(files, theme, p, s, variant))
                    checkpoint(org, p)
                    if job["mode"] == "live":
                        (files / f"{job['token']}-{id}-{variant}.incoming").unlink(missing_ok=True)
                s.pop("newTake", None)
            job["ids"].pop(0)
            checkpoint(org, p)
        with database(True) as db:
            current = getp(db, org, pid)
            p["rev"] = current["rev"]
            p.update(
                stage="editor" if job["type"] in ("films", "narration") else "takes",
                progress="",
                error="",
            )
            p.pop("job", None)
            save(db, org, p)
    except Exception as e:
        traceback.print_exc()
        with database(True) as db:
            p = getp(db, org, pid)
            if isinstance(e, providers.PendingGeneration):
                p["job"].update(paused=True, uncertain=e.uncertain)
                p["progress"] = ""
            elif (not isinstance(e, providers.ProviderError) and p.get("job", {}).get("mode") == "live"
                  and p["job"]["type"] != "films"):
                # Local decoding can fail after a successful, billed acquisition.
                # Keep its stable take token so the next attempt uses the same receipt.
                p["job"]["paused"] = True
                p["progress"] = ""
            else:
                recover(p)
            p["error"] = (
                str(e)[:300]
                if isinstance(e, providers.ProviderError)
                else "יצירת המדיה נעצרה. בדקו את ההתקנה ונסו שוב."
            )
            save(db, org, p)


def recover(p):
    job = p.pop("job", {})
    p["progress"] = ""
    if job.get("type") == "narration":
        p["stage"] = "editor"
    elif job.get("type") == "films":
        if "previousClips" in job and job.get("ids"):
            find(p["films"], job["ids"][0])["clips"] = job["previousClips"]
        p["stage"] = ("editor" if p.get("template") == "media" or "previousClips" in job
                      or all(f["output"] for f in p["films"]) else "takes")
    else:
        p["stage"] = "takes" if all(s["takes"] for s in selected(p)) else "character"
    p["error"] = "ההפקה נקטעה. ניתן לחזור לשלב ההפקה לאחר בדיקה."


def upload(b):
    raw = base64.b64decode(b["data"], validate=True)
    name = clean(b["name"], 180)
    need(0 < len(raw) <= 4 * 1024 * 1024, "הקובץ מוגבל ל־4 מ״ב")
    if name.lower().endswith(".pdf"):
        need(raw.startswith(b"%PDF"), "PDF לא תקין")
        try:
            data = subprocess.run(
                ["pdftotext", "-enc", "UTF-8", "-nopgbrk", "-", "-"],
                input=raw,
                capture_output=True,
                check=True,
                timeout=12,
            ).stdout.decode()
        except FileNotFoundError:
            try:
                from pypdf import PdfReader
                pages = []
                length = 0
                for page in PdfReader(io.BytesIO(raw)).pages:
                    text = page.extract_text() or ""
                    length += len(text)
                    need(length <= 48000, "הטקסט בקובץ ארוך מדי")
                    pages.append(text)
                data = "\n".join(pages)
            except Rule:
                raise
            except Exception as error:
                raise Rule("חילוץ PDF נכשל. אפשר להדביק טקסט") from error
        except (OSError, subprocess.SubprocessError):
            raise Rule("חילוץ PDF נכשל. אפשר להדביק טקסט")
        data = re.sub("[\u202a-\u202e\u2066-\u2069]", "", data)
    elif name.lower().endswith(".txt"):
        data = raw.decode("utf-8-sig")
    else:
        raise Rule("יש לבחור PDF או TXT")
    need(data.strip(), "לא נמצא טקסט. למסמך סרוק יש להדביק תמליל")
    return dict(text=clean(data, 48000), name=name)


class Handler(BaseHTTPRequestHandler):
    server_version = "OrOn"

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        self.handle_request("GET")

    def do_POST(self):
        self.handle_request("POST")

    def respond(
        self,
        status,
        data,
        mime="application/json; charset=utf-8",
        cookie=None,
        download=None,
        partial=None,
    ):
        if not isinstance(data, bytes):
            data = pack(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        if mime.startswith("text/html"):
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob: data:; connect-src 'self'; object-src 'none'; frame-ancestors 'self'; base-uri 'none'",
            )
        if cookie is not None:
            self.send_header(
                "Set-Cookie",
                "oron_session="
                + cookie
                + "; HttpOnly; SameSite=Strict; Path=/; Max-Age="
                + (str(SESSION_SECONDS) if cookie else "0"),
            )
        if download:
            self.send_header(
                "Content-Disposition", 'attachment; filename="' + download + '"'
            )
        if partial:
            self.send_header("Content-Range", partial)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def handle_request(self, method):
        try:
            self.dispatch(method)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except PermissionError:
            self.respond(403, {"error": "נדרשת הרשאת גישה"})
        except providers.ProviderError as e:
            self.respond(400, {"error": str(e)})
        except LookupError as e:
            self.respond(404, {"error": "הרכיב לא נמצא"})
        except (ValueError, TypeError, OverflowError, UnicodeError) as e:
            self.respond(
                400,
                {"error": str(e) if isinstance(e, Rule) else "פרטי הבקשה אינם תקינים"},
            )
        except Exception:
            traceback.print_exc()
            self.respond(500, {"error": "הפעולה נכשלה"})

    def dispatch(self, method):
        host = self.headers.get("Host", "")
        if host not in self.server.hosts:
            raise PermissionError()
        url = urlsplit(self.path)
        parts = url.path.strip("/").split("/")
        q = parse_qs(url.query)
        editor_request = method == "POST" and parts[:2] == ["api", "editor"]
        editor_args = None
        media_download = None
        cookie = None
        if method == "POST":
            origin = self.headers.get("Origin")
            if (origin and origin != "http://" + host) or self.headers.get(
                "Sec-Fetch-Site"
            ) == "cross-site":
                raise PermissionError()
            n = int(self.headers.get("Content-Length", "0"))
            if editor_request and parts[-1] in ("new", "upload"):
                need(self.headers.get_content_type() == "application/octet-stream", "נדרש קובץ מדיה")
                need(0 < n <= media_editor.MAX_UPLOAD, "קובץ מדיה מוגבל ל־128 מ״ב")
                b = {}
            else:
                need(self.headers.get_content_type() == "application/json", "יש לשלוח JSON")
                need(0 < n <= 6 * 1024 * 1024, "גודל בקשה לא תקין")
                b = json.loads(self.rfile.read(n))
                need(isinstance(b, dict), "בקשה לא תקינה")
        if method == "GET" and parts[0] not in ("api", "media", "lesson"):
            rel = "/".join(parts) or "index.html"
            allowed = {
                "index.html",
                "app.css",
                "app.js",
                "squeeze-carousel.js",
                "editor.js",
                "editor.css",
                "art/hero.webp",
                "art/maya.webp",
                "art/noam.webp",
                "art/tal.webp",
                "art/portrait-maya.webp",
                "art/portrait-noam.webp",
                "art/portrait-tal.webp",
                "art/tpl-report.webp",
                "art/tpl-catalog.webp",
                "art/tpl-branch.webp",
                "art/tpl-process.webp",
                "art/tpl-welcome.webp",
                "art/tpl-dialog.webp",
                "art/tpl-demo.webp",
                "art/tpl-spot.webp",
                "art/tpl-micro.webp",
                "art/tpl-exam.webp",
                "art/tpl-custom.webp",
            }
            if rel not in allowed:
                raise LookupError()
            self.respond(
                200,
                (ROOT / "static" / rel).read_bytes(),
                mimetypes.guess_type(rel)[0] or "text/plain",
            )
            return
        cookies = SimpleCookie()
        cookies.load(self.headers.get("Cookie", ""))
        token = cookies.get("oron_session")
        key = hashlib.sha256((token.value if token else "").encode()).hexdigest()
        read_catalog = method == "GET" and parts == ["api", "models"]
        save_voice = method == "POST" and parts == ["api", "speech"]
        generate = method == "POST" and parts[:2] == ["api", "project"] and b.get("action") == "generate"
        if read_catalog or save_voice or generate:
            # Discovery can need the network. Authenticate first, then release the
            # connection before I/O; the transaction below rechecks writes and revisions.
            with database() as db:
                user = session_user(db, key)
                if not user or (save_voice and user["role"] != "admin"):
                    raise PermissionError()
                if generate:
                    need(len(parts) == 3, "נתיב פרויקט לא תקין")
                    getp(db, user["org"], parts[2])
            if read_catalog:
                result = providers.catalog(q.get("type", ["video"])[0], refresh=q.get("refresh") == ["1"],
                                           model=q.get("model", [None])[0])
                self.respond(200, result)
                return
            if save_voice:
                need(providers.live(), "בחירת קול זמינה במצב חיבור חי")
                choices = providers.catalog("speech", model=clean(b.get("model"), 180))
            else:
                choices = providers.catalog("video")
        start = None
        with database(method == "POST") as db:
            user = session_user(db, key)
            if method == "GET" and parts == ["api", "state"]:
                if user and user["expires"] < time.time() + SESSION_SECONDS - 86400:
                    db.execute("UPDATE sessions SET expires=? WHERE token=?", (time.time() + SESSION_SECONDS, key))
                    db.commit()
                    cookie = token.value
                result = state(db, user)
            elif method == "POST" and parts == ["api", "register"]:
                need(not db.execute("SELECT 1 FROM orgs LIMIT 1").fetchone()
                     or b.get("newWorkspace") is True, "כבר קיימת סביבת עבודה. יש להיכנס לחשבון")
                org = uid()
                db.execute("INSERT INTO orgs VALUES(?,?)", (org, pack(brand(b))))
                id = account(db, b, org, "admin")
                cookie = new_session(db, id)
                result = {"ok": True}
            elif method == "POST" and parts == ["api", "login"]:
                u = db.execute(
                    "SELECT * FROM users WHERE login=?",
                    (clean(b["login"], 80).casefold(),),
                ).fetchone()
                if not u or not hmac.compare_digest(
                    pwd(clean(b["password"], 160), u["salt"]), u["pwd"]
                ):
                    raise PermissionError()
                cookie = new_session(db, u["id"])
                result = {"ok": True}
            else:
                if not user:
                    raise PermissionError()
                org = user["org"]
                if method == "POST" and parts == ["api", "logout"]:
                    db.execute("DELETE FROM sessions WHERE token=?", (key,))
                    cookie = ""
                    result = {"ok": True}
                elif method == "POST" and parts == ["api", "brand"]:
                    if user["role"] != "admin":
                        raise PermissionError()
                    v = brand(b)
                    db.execute("UPDATE orgs SET brand=? WHERE id=?", (pack(v), org))
                    result = v
                elif method == "POST" and parts == ["api", "team"]:
                    if user["role"] != "admin":
                        raise PermissionError()
                    account(db, b, org, "instructor")
                    result = {"ok": True}
                elif method == "POST" and parts == ["api", "speech"]:
                    if user["role"] != "admin":
                        raise PermissionError()
                    model = clean(b.get("model"), 180)
                    voice = clean(b.get("voice"), 180)
                    entry = next((m for m in choices["models"] if m["id"] == model), None)
                    need(entry, choices.get("error") or "מודל הקריינות אינו זמין")
                    need(not entry["voices"] or voice in entry["voices"], "הקול אינו זמין למודל שנבחר")
                    result = dict(model=model, voice=voice)
                    db.execute("INSERT OR REPLACE INTO org_speech VALUES(?,?)", (org, pack(result)))
                elif method == "POST" and parts == ["api", "resume"]:
                    p = getp(db, org, b["project"])
                    film = b.get("film")
                    if film is not None:
                        find(p["films"], film)
                    db.execute("INSERT OR REPLACE INTO workspace_prefs VALUES(?,?,?)",
                               (user["id"], p["id"], film))
                    result = dict(project=p["id"], film=film)
                elif editor_request:
                    # Release the SQLite transaction before decoding or rendering media.
                    if parts == ["api", "editor", "new"]:
                        name = clean(q.get("name", [""])[0], 180)
                        p = media_editor.media_project(Path(name).stem[:120])
                        film = p["films"][0]
                    elif len(parts) == 5 and parts[-1] in ("upload", "preview"):
                        p = getp(db, org, parts[2])
                        film = find(p["films"], parts[3])
                        need(p["stage"] in ("editor", "ready"), "הסרטון עדיין בהפקה")
                        if int(q.get("rev", [-1])[0]) != p["rev"]:
                            self.respond(409, {"error": "הפרויקט עודכן בחלון אחר. רעננו את התצוגה"})
                            return
                    else:
                        raise LookupError()
                    editor_args = (parts[-1], org, json.loads(user["brand"]), p, film, q, n)
                elif method == "POST" and parts == ["api", "import"]:
                    result = upload(b)
                elif method == "POST" and parts == ["api", "projects"]:
                    p = (media_editor.media_project(b["title"]) if b["template"] == "media"
                         else project(b["template"], b["title"], b.get("activity"), b.get("style")))
                    db.execute(
                        "INSERT INTO projects VALUES(?,?,?,?)",
                        (p["id"], org, pack(p), time.time()),
                    )
                    result = compact(p)
                elif parts[:2] == ["api", "project"] and len(parts) == 3:
                    p = getp(db, org, parts[2])
                    if method == "GET":
                        result = compact(p)
                    else:
                        if b.get("rev") != p["rev"]:
                            self.respond(
                                409,
                                {"error": "הפרויקט עודכן בחלון אחר. רעננו את התצוגה"},
                            )
                            return
                        action = b.get("action")
                        if p.get("job") and action not in ("resumeJob", "dismissJob"):
                            raise Rule("פעולת הפקה כבר מתבצעת")
                        if action == "generate":
                            if b.get("reference"):
                                b["reference"] = image_data(b["reference"])
                            models = {m["id"]: m for m in choices["models"]}
                            b["_modelIds"] = set(models)
                            if providers.live():
                                need(models, choices.get("error") or "לא נמצאו מודלים זמינים")
                                need(b.get("consent") is True, "דרוש אישור לשליחת תדריך הצילום והייחוס")
                                if b.get("character") == "upload":
                                    for s in selected(p):
                                        entry = models.get(b.get("models", {}).get(s["id"]), {})
                                        need("first_frame" in entry.get("frameImages", [])
                                             or entry.get("referenceImages"), "המודל הנבחר אינו מקבל תמונת ייחוס")
                        if action == "regenerate" and providers.live():
                            s = find(selected(p), b["id"])
                            need(s.get("liveApproved"), "יש לאשר את התדריך ואת המודל להפקה חיה")
                        if action == "renarrate":
                            need(providers.live() and b.get("consent") is True,
                                 "קריינות חדשה דורשת חיבור חי ואישור עלות")
                            providers.headers()
                        if b.get("action") == "preflight":
                            exports.validate(p, folder(org, p["id"]))
                        previous_version = p["version"]
                        if action == "configure":
                            need(p["stage"] == "takes", "ניתן לעדכן תדריך בשלב בחירת הטייקים")
                            p["stage"] = "character"
                            answer = None
                        elif action == "resumeJob":
                            resume_job(p)
                            answer = None
                        elif action == "dismissJob":
                            job = p.get("job", {})
                            need(job.get("paused") and (job.get("uncertain") or job.get("type") == "narration")
                                 and b.get("confirmed") is True, "יש לאמת את מצב הבקשה ב־OpenRouter")
                            recover(p)
                            answer = None
                        elif b.get("action") == "freeze":
                            need(
                                p["stage"] == "ready",
                                "נדרשות בדיקות מסלול לפני אישור גרסה",
                            )
                            exports.validate(p, folder(org, p["id"]))
                            edition = {
                                k: v
                                for k, v in p.items()
                                if k not in ("history", "approvedEdition")
                            }
                            edition["archivedBrand"] = json.loads(user["brand"])
                            p["approvedEdition"] = edition
                            answer = None
                        else:
                            answer = mutate(p, b)
                            if action == "generate":
                                for s in selected(p):
                                    s["liveApproved"] = providers.live()
                            if "job" in p:
                                setup_job(db, org, p, action)
                        if p["version"] != previous_version:
                            p["history"][-1]["archivedBrand"] = json.loads(
                                user["brand"]
                            )
                        if answer is not None:
                            result = answer
                        else:
                            p["error"] = ""
                            save(db, org, p)
                            result = compact(p)
                            if "job" in p:
                                start = (org, p["id"])
                elif (
                    method == "GET"
                    and parts[0] in ("lesson", "media")
                    and len(parts) == 3
                ):
                    p = getp(db, org, parts[1])
                    v = q.get("version", [""])[0]
                    if v and int(v) != p["version"]:
                        p = find(
                            [{"id": str(x["version"]), "doc": x} for x in p["history"]],
                            v,
                        )["doc"]
                    path = folder(org, p["id"])
                    if parts[0] == "media":
                        file = parts[2]
                        if (
                            not re.fullmatch(r"[a-f0-9]{32}\.(mp4|mov|mp3|jpg)", file)
                            or not ((path / file).with_suffix(".mp4") if file.endswith(".jpg")
                                    else path / file).is_file()
                        ):
                            raise LookupError()
                        media_download = (path / file, "download" in q)
                    else:
                        kind = parts[2]
                        if kind == "active":
                            need(p.get("approvedEdition"), "טרם אושרה מהדורה מקומית")
                            p = p["approvedEdition"]
                            kind = "preview"
                        need(kind in ("preview", "html", "scorm"), "אפשרות לא מוכרת")
                        need(
                            p["stage"] == "ready"
                            or (kind == "preview" and p["stage"] == "editor"),
                            "נדרשת בדיקת מסלול לפני ייצוא",
                        )
                        data = exports.build(
                            p,
                            p.get("archivedBrand") or json.loads(user["brand"]),
                            path,
                            kind,
                        )
                        self.respond(
                            200,
                            data,
                            (
                                "application/zip"
                                if kind == "scorm"
                                else "text/html; charset=utf-8"
                            ),
                            download={
                                "html": "oron-lesson.html",
                                "scorm": "oron-scorm2004-4e.zip",
                            }.get(kind),
                        )
                        return
                else:
                    raise LookupError()
        if media_download:
            return self.serve_media(*media_download)
        if editor_args:
            return self.edit_media(*editor_args)
        if start:
            threading.Thread(target=worker, args=start, daemon=True).start()
        if parts[:2] == ["api", "project"] and result.get("stage") in ("editor", "ready"):
            render.restore_sources(folder(org, result["id"]), result)
        self.respond(200, result, cookie=cookie)

    def serve_media(self, path, download):
        if path.suffix == ".jpg" and not path.exists():
            with media_editor.lock(path.stem):
                if not path.exists():
                    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
                        poster = Path(temp) / "frame.jpg"
                        media_editor.ff("-i", path.with_suffix(".mp4"), "-frames:v", "1",
                                        "-vf", "scale=800:-2", "-q:v", "3", poster)
                        poster.replace(path)
        size = path.stat().st_size
        begin, end = 0, size - 1
        requested = self.headers.get("Range") if not download else None
        if requested:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", requested)
            if not match or not any(match.groups()):
                self.respond(416, b"", partial=f"bytes */{size}")
                return
            left, right = match.groups()
            if left:
                begin = int(left)
                if right:
                    end = min(int(right), end)
            else:
                begin = max(0, size - int(right))
            if begin > end or begin >= size:
                self.respond(416, b"", partial=f"bytes */{size}")
                return
        with path.open("rb") as stream:
            self.send_response(206 if requested else 200)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(end - begin + 1))
            self.send_header("Cache-Control", "private, no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if requested:
                self.send_header("Content-Range", f"bytes {begin}-{end}/{size}")
            if download:
                self.send_header("Content-Disposition", f'attachment; filename="oron-film{path.suffix}"')
            self.end_headers()
            stream.seek(begin)
            remaining = end - begin + 1
            while remaining:
                chunk = stream.read(min(1024 * 1024, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def edit_media(self, operation, org, theme, p, film, query, length):
        if operation == "preview":
            clips = film.get("draftClips", film["clips"])
            need(bool(clips), "יש להוסיף מקטע כדי לצפות בעריכה")
            output = render.preview(folder(org, p["id"]), theme, p, film["id"], clips)
            return self.respond(200, output)

        name = clean(query.get("name", [""])[0], 180)
        with tempfile.TemporaryDirectory(dir=INSTANCE) as temp:
            temp = Path(temp)
            incoming = temp / "upload"
            with incoming.open("wb") as stream:
                remaining = length
                while remaining:
                    chunk = self.rfile.read(min(remaining, 1024 * 1024))
                    need(chunk, "העלאת הקובץ נקטעה")
                    stream.write(chunk)
                    remaining -= len(chunk)
            prepared = temp / "assets"
            prepared.mkdir()
            asset = media_editor.import_asset(prepared, name, incoming)
            with database(True) as db:
                if operation == "upload":
                    current = getp(db, org, p["id"])
                    if current["rev"] != p["rev"]:
                        self.respond(409, {"error": "הפרויקט עודכן בחלון אחר. רעננו את התצוגה"})
                        return
                    p = current
                media_editor.add_asset(p, film["id"], asset, query.get("replaceSound", [None])[0])
                files = folder(org, p["id"])
                for path in prepared.iterdir():
                    path.rename(files / path.name)
                if operation == "new":
                    db.execute("INSERT INTO projects VALUES(?,?,?,?)",
                               (p["id"], org, pack(p), time.time()))
                else:
                    save(db, org, p)
        self.respond(200, compact(p))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int)
    ap.add_argument("--reconcile", metavar="LOCAL_JOB", help="associate a paused uncertain submission with its verified OpenRouter job")
    ap.add_argument("--provider-job", metavar="REMOTE_ID")
    ap.add_argument(
        "--instance",
        type=Path,
        default=default_instance(),
    )
    args = ap.parse_args()
    if args.reconcile or args.provider_job:
        if not (args.reconcile and args.provider_job and (args.instance / ".oron-instance").is_file()):
            ap.error("supply the existing --instance, --reconcile and --provider-job")
        initialize(args.instance)
        reconcile(args.reconcile, args.provider_job)
        return
    process_mode = os.environ.get("ORON_MODE", "demo")
    if process_mode not in ("demo", "live") or (
        process_mode == "live" and os.environ.get("ORON_LIVE_AUTHORIZED") != "yes"
    ):
        raise SystemExit("Invalid or unauthorized provider mode")
    initialize(args.instance)
    # One process per instance. Kernel releases lock after an interrupted run.
    import fcntl

    lock = open(INSTANCE / "server.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.seek(0)
        try:
            running_port = int(json.load(lock)["port"])
        except (ValueError, KeyError, TypeError):
            raise SystemExit("סביבת העבודה כבר פועלת בתהליך אחר")
        print(f"סביבת העבודה כבר פתוחה — http://127.0.0.1:{running_port}", flush=True)
        return
    lock.seek(0)
    try:
        remembered = int(json.load(lock).get("defaultPort", 8765))
    except (ValueError, TypeError):
        remembered = 8765
    port = args.port if args.port is not None else remembered
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    port = srv.server_port
    srv.hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
    lock.seek(0)
    lock.truncate()
    json.dump({"port": port, "defaultPort": remembered if args.port == 0 else port}, lock)
    lock.flush()
    restart = []
    with database(True) as db:
        for row in db.execute("SELECT org,doc FROM projects").fetchall():
            p = json.loads(row["doc"])
            if "job" in p:
                job = p["job"]
                if "token" not in job:
                    # v1 jobs cannot associate each provider receipt with its exact take.
                    recover(p)
                elif job["mode"] != mode() or job["type"] == "films":
                    if job["type"] == "films":
                        recover(p)
                    else:
                        job["paused"] = True
                        p["error"] = "יש לחזור למצב ההפקה המקורי כדי לחדש את המשימה"
                elif not job.get("paused"):
                    restart.append((row["org"], p["id"]))
                save(db, row["org"], p)
    for args in restart:
        threading.Thread(target=worker, args=args, daemon=True).start()
    print(f"OrOn Learning Studio — http://127.0.0.1:{port} ({process_mode})", flush=True)
    srv.serve_forever()


def reconcile(local_id, remote_id):
    if not re.fullmatch("[0-9a-f]{32}", local_id):
        raise SystemExit("Invalid local job identifier")
    with database(True) as db:
        rows = db.execute("SELECT org,doc FROM projects WHERE json_extract(doc,'$.job.token')=?", (local_id,))
        row = rows.fetchone()
        if not row:
            raise SystemExit("Local job not found")
        p = json.loads(row["doc"])
        job = p["job"]
        if not (job.get("type") in ("takes", "extra") and job.get("paused") and job.get("uncertain")):
            raise SystemExit("Only paused uncertain video submissions can be reconciled")
        sid = job["ids"][0]
        variant = len(find(p["scenes"], sid)["takes"])
        receipt = folder(row["org"], p["id"]) / f"{local_id}-{sid}-{variant}.job.json"
        providers.bind_job(receipt, remote_id)
        job["uncertain"] = False
        p["error"] = "משימת OpenRouter זוהתה. אפשר להמשיך את ההפקה"
        save(db, row["org"], p)
    print("OpenRouter job associated. Resume the existing generation in the studio.")


def default_instance():
    common = ROOT / ".instance"
    legacy = ROOT / ".instance-live"
    return legacy if not common.exists() and (legacy / ".oron-instance").is_file() else common


if __name__ == "__main__":
    main()
