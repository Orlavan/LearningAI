"""The project-owned source library and non-destructive film edit lists."""

import array
import contextlib
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from studio import Rule, clean, default_lesson_settings, find, need, stage, uid

MAX_UPLOAD = 128 * 1024 * 1024
FPS = 24
PEAKS = 120
_INPUT_FORMATS = "mov,mp3,wav,aac,flac,ogg,matroska,webm,aiff,avi"
_LOCKS = [threading.Lock() for _ in range(23)]


def digest(*values):
    data = json.dumps(values, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()[:32]


def lock(key):
    return _LOCKS[int(key[:8], 16) % len(_LOCKS)]


def ff(*args):
    return subprocess.run(
        [os.environ.get("ORON_FFMPEG", "ffmpeg"), "-hide_banner", "-loglevel", "error",
         "-nostdin", "-y", "-filter_threads", "1", "-filter_complex_threads", "1",
         *map(str, args)],
        capture_output=True, check=True, timeout=1200,
    ).stdout


def input_limits():
    return ["-protocol_whitelist", "file,pipe", "-format_whitelist", _INPUT_FORMATS]


def probe(path, *, dimensions=False):
    executable = os.environ.get("ORON_FFPROBE") or shutil.which("ffprobe")
    if executable:
        raw = subprocess.check_output(
            [executable, "-v", "error", *input_limits(), "-show_format", "-show_streams",
             "-of", "json", str(path)], stderr=subprocess.PIPE, timeout=30,
        )
        info = json.loads(raw)
        streams = [s for s in info["streams"] if not s.get("disposition", {}).get("attached_pic")]
        if dimensions:
            video = next(s for s in streams if s["codec_type"] == "video")
            return video["width"], video["height"]
        return (float(info["format"]["duration"]), any(s["codec_type"] == "video" for s in streams),
                any(s["codec_type"] == "audio" for s in streams))
    # Packaged FFmpeg distributions can omit the separate ffprobe binary.
    result = subprocess.run(
        [os.environ.get("ORON_FFMPEG", "ffmpeg"), "-hide_banner", "-nostdin", *input_limits(),
         "-i", str(path)], capture_output=True, timeout=30,
    )
    header = result.stderr.decode(errors="replace")
    timing = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", header)
    need(timing, "לא נמצא משך תקין בקובץ המדיה")
    hours, minutes, seconds = map(float, timing.groups())
    tracks = [line for line in header.splitlines() if re.search(r"Stream #\d+:\d+", line)]
    if dimensions:
        for line in tracks:
            wh = re.search(r"(?<![a-zA-Z\d])([1-9]\d*)x([1-9]\d*)(?=[,\s])", line)
            if "Video:" in line and "attached pic" not in line and wh:
                return tuple(map(int, wh.groups()))
        raise Rule("ממדי התמונה אינם זמינים")
    return (hours * 3600 + minutes * 60 + seconds,
            any("Video:" in line and "attached pic" not in line for line in tracks),
            any("Audio:" in line for line in tracks))


def waveform(path):
    pcm = ff("-i", path, "-vn", "-ac", 1, "-ar", 2000, "-f", "s16le", "pipe:1")
    samples = array.array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    return [round(max(map(abs, samples[i * len(samples) // PEAKS:
                                       (i + 1) * len(samples) // PEAKS]), default=0) / 32768, 3)
            for i in range(PEAKS)]


def frame_length(seconds):
    return max(1, math.floor(seconds * FPS + 0.5)) / FPS


def media_project(title):
    return dict(id=uid(), template="media", title=clean(title, 120), activity="media",
                stage="editor", scenes=[], source="", sourceName="", version=1,
                character=None, assets=[], history=[], progress="", error="", rev=0,
                films=[dict(id=uid(), kind="media", name="עריכת המדיה", clips=[],
                            comments=[], output=None)])


def import_asset(folder, filename, stream):
    name = clean(filename, 180)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        work = Path(temp)
        src = work / "upload"
        if isinstance(stream, (bytes, bytearray)):
            context = io.BytesIO(stream)
        elif isinstance(stream, Path):
            context = stream.open("rb")
        else:
            context = contextlib.nullcontext(stream)
        with context as incoming, src.open("wb") as out:
            size = 0
            while chunk := incoming.read(1024 * 1024):
                size += len(chunk)
                need(size <= MAX_UPLOAD, "קובץ מדיה מוגבל ל־128 מ״ב")
                out.write(chunk)
        need(size > 0, "קובץ המדיה ריק")
        try:
            seconds, video, audio = probe(src)
            need(math.isfinite(seconds) and seconds >= 1 / FPS and (video or audio),
                 "נדרש קובץ וידאו או שמע באורך תקין")
            args = [*input_limits(), "-i", src]
            if video:
                picture = "0:V:0"
            else:
                args += ["-f", "lavfi", "-i", "color=c=0x15212c:s=640x360:r=24"]
                picture = "1:v"
            if audio:
                sound = "0:a:0"
            else:
                args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
                sound = "1:a"
            video_filter = ("scale=w='min(960,iw)':h='min(960,ih)':"
                            "force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1,fps=24,"
                            "tpad=stop_mode=clone:stop_duration=" + str(seconds))
            normalized = work / "normalized.mp4"
            ff(*args, "-map", picture, "-map", sound, "-vf", video_filter, "-af", "apad",
               "-t", frame_length(seconds), "-c:v", "libx264", "-preset", "veryfast",
               "-threads", 2, "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", 48000, "-ac", 2,
               "-movflags", "+faststart", normalized)
            width, height = probe(normalized, dimensions=True)
            peaks = waveform(normalized) if audio else [0] * PEAKS
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            if isinstance(error, Rule):
                raise
            raise Rule("הקובץ לא נקרא. ניתן לייבא MP4, MOV, WebM, MP3, M4A או WAV") from error
        asset_id = uid()
        file = asset_id + ".mp4"
        original = asset_id + ".source"
        normalized.replace(folder / file)
        src.replace(folder / original)
        return dict(id=asset_id, name=name, kind="video" if video else "audio",
                    duration=frame_length(seconds), file=file, originalFile=original, width=width,
                    height=height, hasAudio=audio, waveform=peaks)


def new_clip(source_id, duration, caption=""):
    duration = round(duration, 6)
    return dict(id=uid(), sourceId=source_id, start=0.0, end=duration,
                audioStart=0.0, audioEnd=duration, gain=1.0, muted=False,
                linked=True, caption=caption, element="")


def scene_duration(scene):
    if scene.get("editorSource"):
        return scene["editorSource"]["duration"]
    take = next((t for t in scene["takes"] if t["id"] == scene["chosen"]), {})
    return max(take.get("duration", 4.0), scene.get("legacyAudio", {}).get("sourceDuration", 0))


def normalize_project(p):
    """Lazily translate v1 cuts, retaining a pointer to the paid, already-used sound."""
    p.setdefault("questions", [])
    if "lessonSettings" not in p:
        p["lessonSettings"] = default_lesson_settings()
    else:
        p["lessonSettings"] = {**default_lesson_settings(), **p["lessonSettings"]}
    for film in p.get("films", []):
        output = film.get("output") or {}
        durations = output.get("durations", [])
        legacy_track = None
        if output.get("mp4") and any("sourceId" not in c for c in film["clips"]):
            track_id = digest("v1-audio", film["id"], output["mp4"])
            legacy_track = next((a for a in p.get("assets", []) if a["id"] == track_id), None)
            if legacy_track is None:
                length = sum(durations or [c["end"] - c["start"] for c in film["clips"]])
                legacy_track = dict(id=track_id, file=output["mp4"], name="קריינות · " + film["name"],
                                    kind="audio", duration=length, hasAudio=True, waveform=[],
                                    legacyTrack=True, filmId=film["id"], sceneOffsets={})
                p.setdefault("assets", []).append(legacy_track)
        offset = 0.0
        for index, c in enumerate(film["clips"]):
            length = durations[index] if index < len(durations) else c["end"] - c["start"]
            if "sourceId" not in c:
                sid = c["id"]
                scene = next((s for s in p["scenes"] if s["id"] == sid), None)
                if scene is not None and output.get("mp4"):
                    previous = scene.get("legacyAudio", {})
                    if length >= previous.get("length", 0):
                        scene["legacyAudio"] = dict(file=output["mp4"], offset=offset, length=length,
                            sourceDuration=max(c["start"] + length, previous.get("sourceDuration", 0)),
                            script=scene["script"], voice=output.get("voice", ""))
                old_end = c["end"]
                c.update(sourceId=sid, end=round(c["start"] + length, 6), audioStart=0.0,
                         audioEnd=length, gain=1.0, muted=False, linked=c["start"] == 0)
                if legacy_track:
                    # Two v1 films could have distinct paid performances of the same sentence.
                    legacy_track.setdefault("sceneOffsets", {})[sid] = [offset, length]
                    c.update(audioSourceId=legacy_track["id"], linked=False, audioStart=round(offset, 6),
                             audioEnd=round(offset + length, 6))
                if c["end"] > old_end + 0.001:
                    c["holdAt"] = old_end
            offset += length
        if "sceneIds" not in film:
            film["sceneIds"] = list(dict.fromkeys(c["sourceId"] for c in film["clips"]))
    return p


def validate_clips(p, clips, *, allow_empty=False):
    need(isinstance(clips, list) and (clips or allow_empty) and len(clips) <= 1000,
         "ציר הזמן צריך להכיל בין מקטע אחד ל־1,000 מקטעים")
    lengths = {s["id"]: scene_duration(s) for s in p["scenes"] if s.get("selected") and s.get("chosen")}
    lengths.update({a["id"]: a["duration"] for a in p.get("assets", [])})
    result, seen = [], set()
    for raw in clips:
        need(isinstance(raw, dict), "מקטע לא תקין")
        cid = raw.get("id")
        src = raw.get("sourceId", cid)
        audio = raw.get("audioSourceId") or src
        need(isinstance(cid, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", cid)
             and cid not in seen and isinstance(src, str) and src in lengths
             and isinstance(audio, str) and audio in lengths, "מקור מדיה או מזהה מקטע לא תקין")
        seen.add(cid)
        def number(key, default=None):
            value = raw.get(key, default)
            need(isinstance(value, (int, float)) and not isinstance(value, bool)
                 and math.isfinite(value), "זמן או עוצמת שמע לא תקינים")
            return round(value, 6)
        start, end = number("start"), number("end")
        ain, aout = number("audioStart", start), number("audioEnd", end)
        gain = number("gain", 1)
        need(0 <= start < end <= lengths[src] + 0.001 and end - start >= 1 / FPS - 0.00001,
             "נקודות החיתוך מחוץ למשך המקור")
        need(0 <= ain <= aout <= lengths[audio] + 0.001 and 0 <= gain <= 2,
             "טווח השמע או העוצמה אינם תקינים")
        caption, element = raw.get("caption", ""), raw.get("element", "")
        need(isinstance(caption, str) and len(caption) <= 2000
             and isinstance(element, str) and len(element) <= 80, "טקסט ארוך מדי")
        muted, linked = raw.get("muted", False), raw.get("linked", True)
        need(isinstance(muted, bool) and isinstance(linked, bool), "בחירת ערוצי מדיה לא תקינה")
        c = dict(id=cid, sourceId=src, start=start, end=end, audioStart=ain, audioEnd=aout,
                 gain=gain, linked=linked, muted=muted, caption=caption, element=element)
        if audio != src:
            c["audioSourceId"] = audio
        if "holdAt" in raw:
            hold = number("holdAt")
            need(0 < hold <= lengths[src] + 0.001, "נקודת העצירה אינה תקינה")
            c["holdAt"] = hold
        result.append(c)
    return result


def add_asset(p, film_id, asset, replace_sound=None):
    stage(p, "editor", "ready")
    f = find(p["films"], film_id)
    clips = [dict(c) for c in f.get("draftClips", f["clips"])]
    if replace_sound:
        need(asset["hasAudio"], "בקובץ שנבחר לא נמצא ערוץ שמע")
        clip = find(clips, replace_sound)
        clip.update(audioSourceId=asset["id"], audioStart=0, linked=False, muted=False,
                    audioEnd=min(asset["duration"], clip["end"] - clip["start"]))
    else:
        clips.append(new_clip(asset["id"], asset["duration"]))
    p.setdefault("assets", []).append(asset)
    save_draft(p, film_id, clips)


def save_draft(p, film_id, clips):
    stage(p, "editor", "ready")
    f = find(p["films"], film_id)
    clips = validate_clips(p, clips, allow_empty=True)
    if clips == f["clips"]:
        f.pop("draftClips", None)
    else:
        f["draftClips"] = clips
        p["stage"] = "editor"
    return f


def apply_film(p, b):
    stage(p, "editor", "ready")
    f = find(p["films"], b["id"])
    clips = validate_clips(p, b.get("clips", f.get("draftClips", f["clips"])))
    length = sum(frame_length(c["end"] - c["start"]) for c in clips)
    need(all(n["time"] <= length for n in f["comments"]), "יש להסיר הערת בדיקה שמחוץ למשך החדש")
    previous = f["clips"]
    f["clips"] = clips
    f["draftClips"] = clips
    p.update(stage="assembling", job=dict(type="films", ids=[f["id"]], previousClips=previous))
