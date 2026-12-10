"""OpenRouter video and narration transport. Demo mode never calls the network."""

import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


class ProviderError(RuntimeError):
    pass


class PendingGeneration(ProviderError):
    """The original job must be polled or reconciled, never submitted again."""

    def __init__(self, message, *, uncertain=False):
        super().__init__(message)
        self.uncertain = uncertain


class HTTPFailure(ProviderError):
    def __init__(self, code):
        super().__init__(f"OpenRouter החזיר שגיאה {code}")
        self.code = code


BASE = "https://openrouter.ai/api/v1"
DEMO_MODELS = [
    dict(id="seedance", name="Seedance 2.5"),
    dict(id="mini", name="Seedance 2.0 Mini"),
    dict(id="heygen", name="HeyGen · אווטאר בהדגמה"),
]
_cache = {}
_catalog_lock = threading.Lock()


def live():
    return os.environ.get("ORON_MODE", "demo") == "live"


def headers():
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise ProviderError("יש להגדיר OPENROUTER_API_KEY בשרת")
    return {"Authorization": "Bearer " + key}


def default_speech():
    return {
        "model": os.environ.get("OPENROUTER_SPEECH_MODEL") or "elevenlabs/eleven-v3",
        "voice": os.environ.get("OPENROUTER_VOICE") or "sarah",
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        return None


def request(url, headers=None, body=None, binary=False):
    if not live() or os.environ.get("ORON_LIVE_AUTHORIZED") != "yes":
        raise ProviderError("החיבור החי דורש הרשאת מפעיל מפורשת")
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        url, data=data, headers={**(headers or {}), "Content-Type": "application/json"}
    )
    timeout = 10 if "/models" in urllib.parse.urlsplit(url).path else 90
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as resp:
            data = resp.read(100 * 1024 * 1024 + 1)
            if len(data) > 100 * 1024 * 1024:
                raise ProviderError("תוצר הספק גדול מהמותר")
            return data if binary else json.loads(data)
    except urllib.error.HTTPError as e:
        raise HTTPFailure(e.code) from e
    except (OSError, ValueError) as e:
        raise ProviderError("לא התקבלה תשובה תקינה מ־OpenRouter") from e


def model_info(row, kind):
    model_id = row["id"]
    entry = dict(id=model_id, name=row.get("name") or model_id,
                 description=row.get("description") or "")
    outputs = row.get("output_modalities") or []
    out = next((o for o in outputs if isinstance(o, dict) and o.get("type") == kind), {})
    params = out.get("supported_parameters") or {}
    if kind == "speech":
        formats = params.get("response_format", {}).get("values", [])
        languages = out.get("languages") or []
        if formats and "mp3" not in formats:
            return None
        if languages and not any(tag.lower().split("-")[0] in ("he", "iw") for tag in languages):
            return None
        return dict(**entry, voices=params.get("voice", {}).get("values", []),
                    languages=languages, formats=formats)
    inputs = row.get("input_modalities") or []
    if inputs and not any(i == "text" or isinstance(i, dict) and i.get("type") == "text" for i in inputs):
        return None
    # These model families require footage or an audio/photo pair for every request.
    if row.get("upscale_factor") or re.search(r"(avatar|upscal|video-edit|/aleph-|motion-control|lip-?sync)", model_id, re.I):
        return None
    image_input = next((i for i in inputs if isinstance(i, dict) and i.get("type") == "image"), {})
    roles = (image_input.get("supported_inputs") or {}).get("role", {}).get("values", [])
    shapes = row.get("supported_aspect_ratios") or params.get("aspect_ratio", {}).get("values", [])
    if shapes and "16:9" not in shapes:
        return None
    return dict(
        **entry,
        durations=row.get("supported_durations") or params.get("duration", {}).get("values", []),
        resolutions=row.get("supported_resolutions") or params.get("resolution", {}).get("values", []),
        aspectRatios=shapes, frameImages=row.get("supported_frame_images") or
        [r for r in roles if r in ("first_frame", "last_frame")],
        referenceImages="reference" in roles or "reference_image" in roles,
        generateAudio=row.get("generate_audio") is True or "generate_audio" in params,
    )


def catalog_snapshot(kind="video"):
    """Read an immutable, published result without waiting for concurrent remote discovery."""
    if not live():
        models = DEMO_MODELS if kind == "video" else [dict(id="demo-chime", name="צליל הדגמה", voices=[])]
        return dict(models=models, source="demo")
    return _cache.get((kind, None), {}).get("value", {"models": [], "source": "unloaded"})


def catalog(kind="video", refresh=False, model=None):
    if kind not in ("video", "speech"):
        raise ProviderError("סוג קטלוג לא מוכר")
    if model is not None and (kind != "speech" or not re.fullmatch(r"[\w.-]+/[\w.:-]+", model)):
        raise ProviderError("מזהה מודל אינו תקין")
    if not live():
        return catalog_snapshot(kind)
    with _catalog_lock:
        now = time.monotonic()
        key = (kind, model)
        old = _cache.get(key, {})
        if not refresh and now < old.get("until", 0):
            return old["value"]
        path = "/videos/models" if kind == "video" else "/audio/speech/models"
        if model is not None:
            path += "/" + model
        try:
            data = request(BASE + path, headers())
            rows = data.get("data", data)
            if model is not None and isinstance(rows, dict):
                rows = [rows]
            if not isinstance(rows, list):
                raise ValueError()
            models = [m for row in rows if (m := model_info(row, kind))]
            if not models:
                raise ProviderError("לא נמצאו מודלים מתאימים בקטלוג OpenRouter")
            value = dict(models=models, source="openrouter")
            ttl = 600
        except (ProviderError, KeyError, TypeError, ValueError) as exc:
            models = old.get("value", {}).get("models", [])
            value = dict(models=models, source="cache" if models else "unavailable",
                         error=str(exc) if isinstance(exc, ProviderError) else "קטלוג המודלים לא תקין")
            ttl = 20
        _cache[key] = {"value": value, "until": now + ttl}
        return value


def video_options(model, reference=None):
    index = catalog("video")
    choice = next((r for r in index["models"] if r["id"] == model), None)
    if not choice:
        raise ProviderError(index.get("error") or "מודל הווידאו אינו זמין ב־OpenRouter")
    options = {}
    if reference:
        if not isinstance(reference, str) or not reference.startswith("data:image/png;base64,"):
            raise ProviderError("תמונת הייחוס אינה תקינה")
        image = {"type": "image_url", "image_url": {"url": reference}}
        if "first_frame" in choice.get("frameImages", []):
            options["frame_images"] = [{**image, "frame_type": "first_frame"}]
        elif choice.get("referenceImages"):
            options["input_references"] = [image]
        else:
            raise ProviderError("המודל אינו תומך בתמונת ייחוס")
    if choice.get("generateAudio"):
        options["generate_audio"] = False
    if choice.get("aspectRatios"):
        options["aspect_ratio"] = "16:9"
    if choice.get("durations"):
        options["duration"] = min(choice["durations"], key=lambda d: abs(float(d) - 5))
    if choice.get("resolutions"):
        options["resolution"] = next(
            (r for r in ("720p", "768p", "1080p", "480p") if r in choice["resolutions"]),
            choice["resolutions"][0],
        )
    return options


def video_link(value, job_id, *, content=False):
    """Preserve the returned regional host and output index, within the documented origins."""
    try:
        link = urllib.parse.urlsplit(value)
        path = "/api/v1/videos/" + urllib.parse.quote(job_id, safe="") + ("/content" if content else "")
        if (link.scheme == "https" and link.netloc in {"openrouter.ai", "eu.openrouter.ai", "us.openrouter.ai"}
                and link.path == path and not link.fragment):
            return value
    except (ValueError, TypeError):
        pass
    raise ProviderError("כתובת משימת OpenRouter אינה תקינה")


def write_receipt(path, value):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w") as f:
        json.dump(value, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def bind_job(receipt, job_id):
    if not isinstance(job_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,160}", job_id):
        raise ProviderError("מזהה משימת OpenRouter אינו תקין")
    data = json.loads(receipt.read_text())
    if data.get("state") == "submitted" and data.get("id") == job_id:
        return
    if data.get("state") != "submitting":
        raise ProviderError("למשימה כבר משויך מזהה")
    write_receipt(receipt, dict(state="submitted", id=job_id, polling_url=BASE + "/videos/" + job_id))


def job_get(url, auth, *, binary=False):
    for attempt in range(3):
        try:
            return request(url, auth, binary=binary)
        except HTTPFailure as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                raise
        except ProviderError:
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def raw(model, character, scene, variant, dest):
    prompt = scene.get("productionPrompt") or scene.get("visualPrompt")
    if not prompt:
        raise ProviderError("חסר תיאור חזותי מאושר")
    auth = headers()
    receipt = dest.with_suffix(".job.json")
    if receipt.exists():
        info = json.loads(receipt.read_text())
    else:
        options = video_options(model, scene.get("_reference"))
        write_receipt(receipt, {"state": "submitting"})
        try:
            reply = request(BASE + "/videos", auth, dict(model=model, prompt=prompt, **options))
            job_id = reply["id"]
            info = dict(state="submitted", id=job_id, polling_url=video_link(reply["polling_url"], job_id))
            write_receipt(receipt, info)
        except HTTPFailure as exc:
            if 400 <= exc.code < 500 and exc.code != 408:
                receipt.unlink()
                raise
            raise PendingGeneration("סטטוס השליחה אינו ידוע. יש לבדוק את מזהה המשימה ב־OpenRouter", uncertain=True) from exc
        except (ProviderError, TypeError, KeyError, OSError) as exc:
            raise PendingGeneration("סטטוס השליחה אינו ידוע. יש לבדוק את מזהה המשימה ב־OpenRouter", uncertain=True) from exc
    if info.get("state") == "submitting":
        raise PendingGeneration("יש להשלים את מזהה המשימה שהתקבל ב־OpenRouter", uncertain=True)
    if dest.is_file() and dest.stat().st_size:
        return
    url = video_link(info.get("polling_url"), info["id"])
    for _ in range(120):
        try:
            data = job_get(url, auth)
            status = data["status"]
            if status == "completed":
                link = video_link(data["unsigned_urls"][0], info["id"], content=True)
                media = job_get(link, auth, binary=True)
                if not media:
                    raise ProviderError("קובץ הווידאו ריק")
                partial = dest.with_suffix(".part")
                partial.write_bytes(media)
                partial.replace(dest)
                return
        except (ProviderError, KeyError, IndexError, TypeError) as exc:
            raise PendingGeneration("המשימה שמורה. אפשר לחדש את בדיקת הסטטוס ב־OpenRouter") from exc
        if status in ("failed", "cancelled", "expired"):
            raise ProviderError("משימת הווידאו הסתיימה ב־OpenRouter במצב " + status)
        time.sleep(5)
    raise PendingGeneration("המשימה עדיין בעיבוד. אפשר לחדש את בדיקת הסטטוס")


def narrate(text, dest, model=None, voice=None):
    prefs = default_speech()
    model = model or prefs["model"]
    voice = voice or prefs["voice"]
    body = dict(model=model, input=text, voice=voice, response_format="mp3")
    if model in ("elevenlabs/eleven-v3", "elevenlabs/eleven-v4"):
        body["provider"] = {"options": {"elevenlabs": {"language_code": "he"}}}
    result = request(BASE + "/audio/speech", headers(), body, binary=True)
    if not result:
        raise ProviderError("קובץ הקריינות שהתקבל ריק")
    dest.write_bytes(result)
