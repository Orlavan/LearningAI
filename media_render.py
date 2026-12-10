"""Compose the same edit list for the draft preview and every delivery format."""
import copy
import json
import tempfile
from pathlib import Path

import providers
from media_editor import (
    FPS, digest, ff, find, frame_length, lock, need, normalize_project, probe,
    validate_clips, waveform,
)


def voice_file(folder, scene, speech, allow_generation):
    # The key covers an immutable utterance. Re-using its take in two films costs once.
    legacy = scene.get("legacyAudio") or {}
    existing_voice = legacy.get("script") == scene["script"] and (folder / legacy.get("file", "")).is_file()
    mode = "recording" if existing_voice else ("speech" if providers.live() else "chime")
    key = digest("voice-2", mode, scene["id"], scene["script"], speech,
                 legacy if existing_voice else None)
    target = folder / (key + ".wav")
    with lock(key):
        if target.is_file():
            return target
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            work = Path(tmp)
            if existing_voice:
                args = ["-ss", legacy["offset"], "-i", folder / legacy["file"], "-t", legacy["length"]]
            elif mode == "speech":
                need(allow_generation, "יש להשלים הפקת קריינות לסצנה לפני העריכה")
                speech_path = folder / (key + ".speech")
                if not speech_path.exists():
                    received = work / "narration.mp3"
                    providers.narrate(scene["script"], received, **speech)
                    received.replace(speech_path)
                args = ["-i", speech_path]
            else:
                tone = 330 + 55 * (int(digest(scene["id"])[:2], 16) % 4)
                args = ["-f", "lavfi", "-i", f"sine=frequency={tone}:sample_rate=48000",
                        "-af", "volume=0.08,afade=t=out:st=0.08:d=0.35", "-t", 0.5]
            ff(*args, "-map", "0:a:0", "-ac", 2, "-ar", 48000, "-c:a", "pcm_s16le",
               work / "audio.wav")
            (work / "audio.wav").replace(target)
    return target


def generated_source(folder, project, scene, allow_generation):
    take = find(scene["takes"], scene["chosen"])
    previous = scene.get("editorSource") or {}
    recording = scene.get("narration") or {}
    if recording.get("script") != scene["script"]:
        recording = {}
    same_voice = (previous.get("script") == scene["script"]
                  and previous.get("recordingId") == recording.get("id"))
    speech = (recording.get("speech") or (previous.get("speech") if same_voice else None)
              or project.get("speech") or {})
    # A changed organization preference applies to the next new recording.
    if (previous.get("takeId") == take["id"] and same_voice
            and (folder / previous.get("file", "")).is_file()):
        return previous
    if recording:
        voice = folder / recording["file"]
        need(voice.is_file(), "הקלטת הקריינות של הסצנה חסרה")
    elif same_voice and (folder / previous.get("voiceFile", "")).is_file():
        voice = folder / previous["voiceFile"]
    elif same_voice and (folder / previous.get("file", "")).is_file():
        # Earlier edit lists retained their mixed source without a discrete voice reference.
        stored = dict(file=previous["file"], offset=0, length=previous["duration"], script=scene["script"])
        voice = voice_file(folder, {**scene, "legacyAudio": stored}, speech, False)
    else:
        voice = voice_file(folder, scene, speech, allow_generation)
    # Retain the timing of a hand-edited cut when a revision selects a shorter take.
    # A full, untouched scene instead follows its replacement's natural duration.
    minimum = 0
    for film in project["films"]:
        for key in ("clips", "draftClips"):
            automatic = film.get("autoDurationIds", [])
            if key == "draftClips":
                automatic = film.get("draftAutoDurationIds", automatic)
            for c in film.get(key, []):
                if c["id"] in automatic:
                    continue
                if c["sourceId"] == scene["id"]:
                    minimum = max(minimum, c["end"])
                if c.get("audioSourceId", c["sourceId"]) == scene["id"]:
                    minimum = max(minimum, c["audioEnd"])
    key = digest("scene-source-2", take["file"], voice.name, minimum)
    file = folder / (key + ".mp4")
    meta = folder / (key + ".json")
    with lock(key):
        if not (file.exists() and meta.exists()):
            natural = frame_length(max(float(take.get("duration", 4)), probe(voice)[0]))
            seconds = frame_length(max(natural, minimum, scene.get("legacyAudio", {}).get("sourceDuration", 0)))
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                work = Path(tmp)
                src = work / "scene.mp4"
                ff("-i", folder / take["file"], "-i", voice, "-map", "0:v:0", "-map", "1:a:0",
                   "-vf", f"fps=24,setsar=1,tpad=stop_mode=clone:stop_duration={seconds}",
                   "-af", "apad", "-t", seconds, "-pix_fmt", "yuv420p", "-c:v", "libx264",
                   "-preset", "veryfast", "-threads", 2, "-c:a", "aac", "-ar", 48000, "-ac", 2,
                   "-movflags", "+faststart", src)
                value = dict(id=scene["id"], name=scene["script"][:65], kind="video",
                             duration=seconds, naturalDuration=natural, file=file.name, hasAudio=True,
                             waveform=waveform(src), script=scene["script"], takeId=take["id"],
                             speech=speech, voiceFile=voice.name, recordingId=recording.get("id"),
                             brief=take.get("brief", {}))
                (work / "meta.json").write_text(json.dumps(value, ensure_ascii=False))
                src.replace(file)
                (work / "meta.json").replace(meta)
        result = json.loads(meta.read_text())
    scene["editorSource"] = result
    return result


def sources_for(folder, p, clips, allow_generation):
    needed = {key for c in clips for key in (c["sourceId"], c.get("audioSourceId", c["sourceId"]))}
    result = {a["id"]: a for a in p.get("assets", []) if a["id"] in needed}
    for scene in p["scenes"]:
        if scene["id"] in needed:
            result[scene["id"]] = generated_source(folder, p, scene, allow_generation)
    need(result.keys() == needed, "אחד ממקורות המדיה אינו זמין")
    return result


def write_segment(folder, work, index, c, source, sound, brand, canvas):
    from render import overlay
    duration = frame_length(c["end"] - c["start"])
    # Old live timelines sometimes deliberately held the last frame of a user trim.
    hold = c.get("holdAt", c["end"])
    pos = max(0, min(c["start"], hold - 1 / FPS, source["duration"] - 1 / FPS))
    original = max(1 / FPS, min(c["end"], hold) - pos)
    width, height = canvas
    picture = (f"[0:v:0]trim=duration={original},setpts=PTS-STARTPTS,"
               f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
               f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
               f"tpad=stop_mode=clone:stop_duration={duration},trim=duration={duration}")
    inputs = ["-ss", pos, "-i", folder / source["file"]]
    gain = 0 if c["muted"] else c["gain"]
    span = min(c["audioEnd"] - c["audioStart"], duration)
    if gain > 0 and span > 0:
        inputs += ["-ss", c["audioStart"], "-i", folder / sound["file"]]
        audio = (f"[1:a:0]atrim=duration={span},asetpts=PTS-STARTPTS,"
                 f"volume={gain},apad,atrim=duration={duration}[a]")
    else:
        inputs += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        audio = f"[1:a]atrim=duration={duration}[a]"
    if c["caption"] or c["element"]:
        art = work / f"overlay{index}.png"
        overlay(c, brand["accent"], art, source.get("brief", {}), canvas)
        inputs += ["-i", art]
        picture += "[pic];[pic][2:v]overlay=0:0"
    ff(*inputs, "-filter_complex", picture + "[v];" + audio, "-map", "[v]", "-map", "[a]",
       "-t", duration, "-c:v", "libx264", "-preset", "veryfast", "-threads", 2,
       "-pix_fmt", "yuv420p", "-ar", 48000, "-ac", 2, "-c:a", "pcm_s16le", work / f"p{index}.mkv")
    return duration


def composition(folder, brand, clips, sources, standalone):
    canvas = (960, 540)
    if standalone:
        first = next((sources[c["sourceId"]] for c in clips
                      if sources[c["sourceId"]].get("kind") == "video"), None)
        if first and first.get("width") and first.get("height"):
            canvas = (first["width"], first["height"])
    key = digest("cut-6", canvas, clips, [(k, v["file"], v.get("brief")) for k, v in sorted(sources.items())],
                 brand["accent"])
    dest = folder / (key + ".mp4")
    durations = [round(frame_length(c["end"] - c["start"]), 6) for c in clips]
    with lock(key):
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                work = Path(tmp)
                for i, c in enumerate(clips):
                    src = sources[c["sourceId"]]
                    snd = sources[c.get("audioSourceId", c["sourceId"])]
                    write_segment(folder, work, i, c, src, snd, brand, canvas)
                parts = work / "parts.txt"
                parts.write_text("".join(f"file 'p{i}.mkv'\nduration {d:.9f}\n"
                                         for i, d in enumerate(durations)))
                combined = work / "film.mp4"
                ff("-f", "concat", "-safe", "1", "-i", parts, "-map", "0:v", "-map", "0:a",
                   "-c:v", "copy", "-c:a", "aac", "-ar", 48000, "-ac", 2,
                   "-movflags", "+faststart", combined)
                combined.replace(dest)
    return dict(mp4=dest.name, durations=durations)


def preview(folder, brand, p, film_id, clips):
    p = normalize_project(copy.deepcopy(p))
    find(p["films"], film_id)
    clips = validate_clips(p, clips)
    sources = sources_for(folder, p, clips, allow_generation=False)
    return composition(folder, brand, clips, sources, p["template"] == "media")


def output(folder, brand, p, film):
    normalize_project(p)
    clips = film["clips"]
    need(clips, "יש להוסיף לפחות מקטע אחד לציר הזמן")
    job = p.get("job", {})
    sources = sources_for(folder, p, clips,
                          allow_generation=job.get("type") == "films" and "previousClips" not in job)
    for key in ("clips", "draftClips"):
        pending = film.get("autoDurationIds", [])
        if key == "draftClips":
            pending = film.get("draftAutoDurationIds", pending)
        for c in film.get(key, []):
            if c["id"] in pending:
                source = sources[c["sourceId"]]
                c["end"] = c["audioEnd"] = round(source.get("naturalDuration", source["duration"]), 6)
    clips = validate_clips(p, clips)
    result = composition(folder, brand, clips, sources, p["template"] == "media")
    key = result["mp4"][:-4]
    with lock(key):
        mp3, mov = folder / (key + ".mp3"), folder / (key + ".mov")
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            work = Path(tmp)
            if not mov.exists():
                ff("-i", folder / result["mp4"], "-c", "copy", "-f", "mov", work / "delivery.mov")
                (work / "delivery.mov").replace(mov)
            if not mp3.exists():
                ff("-i", folder / result["mp4"], "-vn", "-map_metadata", "-1", "-c:a", "libmp3lame",
                   "-b:a", "128k", work / "delivery.mp3")
                (work / "delivery.mp3").replace(mp3)
    film.pop("autoDurationIds", None)
    film.pop("draftAutoDurationIds", None)
    if "previousClips" in p.get("job", {}):
        film.pop("draftClips", None)
    return {**result, "mp3": mp3.name, "mov": mov.name,
            "voice": "mixed" if p.get("assets") else "narration" if providers.live() else "demo-chime"}


def requested_recording(folder, scene, speech, token):
    key = digest("explicit-narration-1", scene["id"], token)
    audio = folder / (key + ".speech")
    receipt = folder / (key + ".request.json")
    uncertain = "לא התקבל אישור לקריינות. יש לבדוק את החיוב ב־OpenRouter לפני שליחה נוספת."
    with lock(key):
        if not audio.exists():
            if receipt.exists():
                raise providers.PendingGeneration(uncertain, uncertain=True)
            providers.write_receipt(receipt, {"state": "submitting", "scene": scene["id"]})
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                incoming = Path(tmp) / "voice.mp3"
                try:
                    providers.narrate(scene["script"], incoming, **speech)
                    incoming.replace(audio)
                except providers.HTTPFailure as error:
                    if 400 <= error.code < 500 and error.code != 408:
                        receipt.unlink(missing_ok=True)
                        raise
                    raise providers.PendingGeneration(uncertain, uncertain=True) from error
                except (OSError, providers.ProviderError) as error:
                    raise providers.PendingGeneration(uncertain, uncertain=True) from error
        receipt.unlink(missing_ok=True)
    return dict(id=key, file=audio.name, script=scene["script"], speech=speech)


def renarrate(folder, brand, project, scene_id, speech, token):
    """Swap a scene's performance and publish affected films together after success."""
    staged = normalize_project(copy.deepcopy(project))
    scene = find(staged["scenes"], scene_id)
    prior = scene.get("editorSource") or {}
    previous_duration = prior.get("naturalDuration", prior.get("duration"))
    scene["narration"] = requested_recording(folder, scene, speech, token)
    take = find(scene["takes"], scene["chosen"])
    affected = set()
    for film in staged["films"]:
        # V1 audio cuts reference the original film mix. Translate only slices of
        # this scene's own performance; an explicitly substituted track stays in place.
        tracks = {a["id"]: a for a in staged.get("assets", []) if a.get("legacyTrack")
                  and a["id"] == digest("v1-audio", film["id"], a["file"])}
        for key in ("clips", "draftClips"):
            automatic = []
            for c in film.get(key, []):
                audio_id = c.get("audioSourceId", c["sourceId"])
                track = tracks.get(audio_id)
                legacy = False
                if track and c["sourceId"] == scene_id:
                    origin = track.get("sceneOffsets", {}).get(scene_id)
                    if not origin and scene.get("legacyAudio", {}).get("file") == track["file"]:
                        old = scene["legacyAudio"]
                        origin = [old["offset"], old["length"]]
                    if origin and (c["audioStart"] >= origin[0] - .001 and
                                   c["audioEnd"] <= sum(origin) + .001):
                        c["audioStart"] = max(0, round(c["audioStart"] - origin[0], 6))
                        c["audioEnd"] = round(c["audioEnd"] - origin[0], 6)
                        c.pop("audioSourceId")
                        audio_id = scene_id
                        legacy = True
                if audio_id != scene_id:
                    continue
                if key == "clips":
                    affected.add(film["id"])
                natural = origin[1] if legacy else previous_duration
                if (c["sourceId"] == scene_id and (legacy or c["linked"]) and natural
                        and c.get("holdAt", take.get("duration", 4)) >= take.get("duration", 4) - .001
                        and c["start"] == c["audioStart"] == 0
                        and abs(c["end"] - natural) < .001 and abs(c["audioEnd"] - natural) < .001):
                    automatic.append(c["id"])
            film["autoDurationIds" if key == "clips" else "draftAutoDurationIds"] = automatic
    source = generated_source(folder, staged, scene, allow_generation=False)
    for film in staged["films"]:
        # Drafts can contain this scene even when the published cut excludes it.
        ids = set(film.get("draftAutoDurationIds", []))
        for c in film.get("draftClips", []):
            if c["id"] in ids:
                c["end"] = c["audioEnd"] = round(source["naturalDuration"], 6)
        if film["id"] in affected:
            film["output"] = output(folder, brand, staged, film)
        else:
            film.pop("autoDurationIds", None)
            film.pop("draftAutoDurationIds", None)
    project.update(scenes=staged["scenes"], films=staged["films"], assets=staged.get("assets", []))
