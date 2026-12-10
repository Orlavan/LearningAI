"""Immutable local media, composited at 960×540, 24 fps."""

import base64
import io
import math
import os
import subprocess
import tempfile
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, features
import providers
import production
from studio import uid, find

STATIC = Path(__file__).parent / "static"
W, H = 960, 540
PRESENTER_LABELS = {
    "maya": "מאיה · מנחת ההדרכה",
    "noam": "נועם · מומחה תהליך",
    "tal": "טל · מדריך מקצועי",
}

# Pillow wheels without RAQM draw glyphs in input order. Resolve mixed Hebrew,
# numbers and Latin runs before passing a line to that basic layout engine.
if features.check_feature("raqm"):
    def display_line(text):
        return text
else:
    from bidi import get_display as display_line


def run(*args):
    subprocess.run(
        [
            os.environ.get("ORON_FFMPEG", "ffmpeg"),
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-filter_threads",
            "1",
            "-filter_complex_threads",
            "1",
            *map(str, args),
        ],
        check=True,
        timeout=180,
        capture_output=True,
    )


def font(size, bold=False):
    candidates = (
        (
            os.environ.get("ORON_FONT", ""),
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "DejaVuSans-Bold.ttf",
            "DejaVuSans.ttf",
            "Arial Bold.ttf",
            "Arial.ttf",
        )
        if bold
        else (
            os.environ.get("ORON_FONT", ""),
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "DejaVuSans.ttf",
            "Arial.ttf",
        )
    )
    for path in candidates:
        if not path:
            continue
        try:
            return ImageFont.truetype(path, max(10, int(round(size))))
        except OSError:
            pass
    raise RuntimeError("נדרש גופן התומך בעברית. ראו README")


def _hex_rgb(value, fallback=(185, 168, 255)):
    try:
        value = value.lstrip("#")
        return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return fallback


def _vertical_gradient(width, height, top_alpha, bottom_alpha, color=(8, 12, 22)):
    grad = Image.new("RGBA", (1, height))
    px = grad.load()
    for y in range(height):
        t = y / max(1, height - 1)
        a = int(top_alpha + (bottom_alpha - top_alpha) * t)
        px[0, y] = (*color, max(0, min(255, a)))
    return grad.resize((width, height))


def photo(reference):
    if reference.startswith("data:image/"):
        return Image.open(
            io.BytesIO(base64.b64decode(reference.split(",", 1)[1]))
        ).convert("RGB")
    return Image.open(STATIC / "art" / (reference + ".webp")).convert("RGB")


def frame(brand, p, s, variant, brief=None):
    brief = brief or production.take_brief(p, s, variant)
    img = photo(p.get("reference") or p["character"])
    pos = brief["crop"]
    width, height = img.size
    scale = (1, 0.84, 0.68)[brief["coverage"]]
    if brief["motion"] == "detail":
        scale *= 0.82
    left, top = width * (1 - scale) * pos[0], height * (1 - scale) * pos[1]
    img = img.crop((left, top, left + width * scale, top + height * scale))
    FW, FH = 1280, 720
    img = ImageOps.fit(img, (FW, FH), centering=pos)
    img = Image.blend(img, Image.new("RGB", img.size, brief["tint"]), 0.11).convert("RGBA")

    # Subtle top & bottom cinematic scrims so overlays and pills stay razor-legible.
    top_scrim = _vertical_gradient(FW, 180, 165, 0, (10, 13, 22))
    bot_scrim = _vertical_gradient(FW, 230, 0, 195, (10, 13, 22))
    img.alpha_composite(top_scrim, (0, 0))
    img.alpha_composite(bot_scrim, (0, FH - 230))

    accent_hex = brand.get("accent") or "#b9a8ff"
    accent_rgb = _hex_rgb(accent_hex)
    d = ImageDraw.Draw(img, "RGBA")

    # Style-specific framing accent along edges for crisp visual differentiation.
    style_id = brief.get("style", "report")
    if style_id in ("process", "exam", "spot"):
        d.rounded_rectangle(
            (22, 22, FW - 22, FH - 22),
            radius=18,
            outline=(*accent_rgb, 65),
            width=2,
        )
    elif style_id in ("catalog", "demo"):
        d.rectangle((0, 0, 10, FH), fill=(*accent_rgb, 185))

    # Polished presenter portrait card with glow ring & name pill.
    if (
        s["model"] == "heygen" or brief["style"] in ("dialog", "welcome")
    ) and p["character"] in ("maya", "noam", "tal"):
        p_size = 320
        portrait = photo("portrait-" + p["character"]).resize(
            (p_size, p_size), Image.Resampling.LANCZOS
        )
        mask = Image.new("L", (p_size, p_size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, p_size - 1, p_size - 1), fill=255)
        px = 96 if variant % 2 == 0 else FW - p_size - 96
        py = 175
        # Soft ambient shadow behind portrait
        shadow = Image.new("RGBA", (p_size + 44, p_size + 44), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).ellipse(
            (14, 18, p_size + 30, p_size + 34), fill=(6, 9, 18, 150)
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(12))
        img.alpha_composite(shadow, (px - 22, py - 22))
        d = ImageDraw.Draw(img, "RGBA")
        # Outer brand-accent ring + crisp inner highlight
        d.ellipse(
            (px - 6, py - 6, px + p_size + 6, py + p_size + 6),
            fill=(*accent_rgb, 230),
        )
        d.ellipse(
            (px - 2, py - 2, px + p_size + 2, py + p_size + 2),
            fill=(245, 248, 255, 235),
        )
        img.paste(portrait, (px, py), mask)
        d = ImageDraw.Draw(img, "RGBA")
        pname = display_line(PRESENTER_LABELS.get(p["character"], ""))
        if pname:
            pf = font(21, bold=True)
            pw = d.textlength(pname, font=pf) + 36
            cx = px + p_size / 2
            pill_y = py + p_size - 12
            d.rounded_rectangle(
                (cx - pw / 2, pill_y, cx + pw / 2, pill_y + 42),
                radius=21,
                fill=(15, 19, 32, 232),
                outline=(*accent_rgb, 190),
                width=2,
            )
            d.text((cx, pill_y + 21), pname, font=pf, anchor="mm", fill="white")

    # Top progress strip reflecting scene progress.
    selected_scenes = [sc for sc in p["scenes"] if sc.get("selected")]
    total_scenes = max(1, len(selected_scenes))
    scene_num = (
        selected_scenes.index(s) + 1
        if s in selected_scenes
        else (p["scenes"].index(s) + 1 if s in p["scenes"] else 1)
    )
    d.rectangle((0, 0, FW, 5), fill=(255, 255, 255, 28))
    d.rectangle((0, 0, int(FW * scene_num / total_scenes), 5), fill=(*accent_rgb, 235))

    # Floating frosted glass header pills (brand right, lesson/chapter left).
    bf = font(22, bold=True)
    bname = display_line((brand.get("name") or "OrOn Studio")[:36])
    logo_img = None
    if brand.get("logo"):
        logo_img = Image.open(
            io.BytesIO(base64.b64decode(brand["logo"].split(",", 1)[1]))
        ).convert("RGBA")
        logo_img.thumbnail((36, 36))
    bw = d.textlength(bname, font=bf) + (56 if logo_img else 38) + 18
    bx1, by1, bx2, by2 = FW - bw - 34, 26, FW - 34, 80
    d.rounded_rectangle(
        (bx1, by1, bx2, by2),
        radius=14,
        fill=(14, 18, 30, 198),
        outline=(255, 255, 255, 42),
        width=1,
    )
    d.rounded_rectangle(
        (bx2 - 14, by1 + 12, bx2 - 6, by2 - 12), radius=4, fill=(*accent_rgb, 255)
    )
    if logo_img:
        img.paste(logo_img, (int(bx1 + 12), int(by1 + (54 - logo_img.height) / 2)), logo_img)
        d = ImageDraw.Draw(img, "RGBA")
    d.text((bx2 - 24, (by1 + by2) / 2), bname, font=bf, anchor="rm", fill="white")

    # Left chapter + shot pill
    lf = font(20, bold=True)
    sf = font(17, bold=False)
    title_txt = display_line(f'{p["title"][:34]}  ·  {scene_num:02d}/{total_scenes:02d}')
    shot_txt = display_line(brief.get("shot", ""))
    lw = max(d.textlength(title_txt, font=lf), d.textlength(shot_txt, font=sf)) + 44
    lx1, ly1, lx2, ly2 = 34, 24, min(bx1 - 20, 34 + lw), 86
    if lx2 > lx1 + 80:
        d.rounded_rectangle(
            (lx1, ly1, lx2, ly2),
            radius=14,
            fill=(14, 18, 30, 198),
            outline=(255, 255, 255, 42),
            width=1,
        )
        shot_tint = tuple(min(255, int(c * 0.65 + 255 * 0.35)) for c in accent_rgb)
        d.text((lx2 - 20, ly1 + 21), title_txt, font=lf, anchor="rm", fill="white")
        if shot_txt:
            d.text((lx2 - 20, ly1 + 46), shot_txt, font=sf, anchor="rm", fill=(*shot_tint, 255))

    return img.convert("RGB")


def raw(folder, brand, p, s, variant):
    id = uid()
    dest = folder / (id + ".mp4")
    brief = production.take_brief(p, s, variant)
    duration = 4
    with tempfile.TemporaryDirectory(dir=folder) as t:
        t = Path(t)
        if providers.live():
            acquired = folder / (p["job"]["token"] + "-" + s["id"] + "-" + str(variant) + ".incoming")
            provider_scene = {**s, "productionPrompt": brief["prompt"]}
            if p["character"] == "upload":
                provider_scene["_reference"] = p["reference"]
            providers.raw(s["model"], p["character"], provider_scene, variant, acquired)
            run(
                "-i",
                acquired,
                "-map",
                "0:v:0",
                "-an",
                "-vf",
                f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=24",
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                dest,
            )
            from media_editor import probe
            duration = probe(dest)[0]
        else:
            still = t / "frame.jpg"
            frame(brand, p, s, variant, brief).save(still)
            pan = ".15+.7*on/95" if brief["motion"] == "slide" else str(brief["crop"][0])
            initial_zoom = 1.12 if brief["motion"] == "slide" else 1.02
            zoom = (f"zoompan=z='{initial_zoom}+on*{brief['zoom']}':x='(iw-iw/zoom)*({pan})'"
                    f":y='(ih-ih/zoom)*{brief['crop'][1]}':d=96:s={W}x{H}:fps=24")
            run(
                "-i",
                still,
                "-vf",
                zoom,
                "-frames:v",
                "96",
                "-an",
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                dest,
            )
    return dict(
        id=id,
        file=dest.name,
        number=variant + 1,
        model=s["model"],
        duration=duration,
        mode="live" if providers.live() else "demo",
        brief={key: value for key, value in brief.items() if key != "defaultPrompt"},
        version=p["version"],
    )


def overlay(c, accent, path, brief=None, size=(W, H)):
    W, H = size
    scale = max(0.55, min(1.35, W / 960.0))
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    accent_rgb = _hex_rgb(accent)
    if c["caption"]:
        fsize = max(13, int(round(25 * scale)))
        sub_font = font(fsize, bold=False)
        line_h = int(round(fsize * 1.38))
        pad_x = int(round(26 * scale))
        pad_y = int(round(16 * scale))
        margin_b = int(round(20 * scale))
        wrap_chars = max(14, int(round((W - pad_x * 4) / max(1, fsize * 0.56))))
        lines = textwrap.wrap(c["caption"], width=wrap_chars) or [""]
        lines = lines[:3]
        treatment = (brief or {}).get("caption", "box")
        block_h = len(lines) * line_h + pad_y * 2
        top = H - block_h - (0 if treatment == "bar" else margin_b)
        if treatment == "bar":
            d.rectangle((0, top, W, H), fill=(12, 16, 26, 224))
            d.rectangle((0, top, W, top + max(1, int(round(2 * scale)))), fill=(255, 255, 255, 36))
            d.rectangle((W - max(6, int(round(10 * scale))), top, W, H), fill=(*accent_rgb, 255))
        elif treatment == "box":
            max_line_w = max(d.textlength(display_line(t), font=sub_font) for t in lines)
            box_w = min(W - int(round(36 * scale)), max_line_w + pad_x * 2.4)
            bx1 = (W - box_w) / 2
            bx2 = (W + box_w) / 2
            d.rounded_rectangle(
                (bx1, top, bx2, H - margin_b),
                radius=int(round(14 * scale)),
                fill=(12, 16, 28, 222),
                outline=(255, 255, 255, 42),
                width=1,
            )
            bar_w = max(4, int(round(6 * scale)))
            d.rounded_rectangle(
                (bx2 - bar_w - int(round(8 * scale)), top + int(round(10 * scale)),
                 bx2 - int(round(8 * scale)), H - margin_b - int(round(10 * scale))),
                radius=3,
                fill=(*accent_rgb, 235),
            )
        for i, txt in enumerate(lines):
            txt = display_line(txt)
            y = top + pad_y + i * line_h + int(round(line_h * 0.72))
            if treatment == "line":
                width = min(W - int(round(20 * scale)), d.textlength(txt, font=sub_font) + int(round(34 * scale)))
                d.rounded_rectangle(
                    ((W - width) / 2, y - int(round(fsize * 0.96)), (W + width) / 2, y + int(round(fsize * 0.34))),
                    radius=int(round(8 * scale)),
                    fill=(12, 15, 22, 232),
                )
            d.text((W / 2, y + 1), txt, font=sub_font, anchor="ms", fill=(0, 0, 0, 140))
            d.text((W / 2, y), txt, font=sub_font, anchor="ms", fill="white")
    if c["element"]:
        txt = display_line(c["element"][:50])
        efsize = max(13, int(round(22 * scale)))
        ft = font(efsize, bold=True)
        pad = int(round(20 * scale))
        dot_r = max(4, int(round(5 * scale)))
        w = min(W - int(round(48 * scale)), d.textlength(txt, font=ft) + pad * 2 + dot_r * 3)
        bh = int(round(efsize * 1.95))
        bx2 = W - int(round(26 * scale))
        bx1 = bx2 - w
        by1 = int(round(92 * scale))
        by2 = by1 + bh
        d.rounded_rectangle(
            (bx1, by1, bx2, by2),
            radius=int(round(12 * scale)),
            fill=(15, 20, 34, 235),
            outline=(*accent_rgb, 230),
            width=max(1, int(round(2 * scale))),
        )
        dot_x = bx2 - pad
        dot_y = (by1 + by2) / 2
        d.ellipse(
            (dot_x - dot_r, dot_y - dot_r, dot_x + dot_r, dot_y + dot_r),
            fill=(*accent_rgb, 255),
        )
        d.text((dot_x - dot_r * 2.2, dot_y), txt, font=ft, anchor="rm", fill="white")
    im.save(path)


def output(folder, brand, p, film):
    import media_render
    return media_render.output(folder, brand, p, film)


def preview(folder, brand, p, film_id, clips):
    import media_render
    return media_render.preview(folder, brand, p, film_id, clips)


def restore_sources(folder, p):
    """Make v1 narration and waveforms available to the editor, entirely locally."""
    import json
    from media_editor import digest, lock, normalize_project, waveform
    from media_render import generated_source
    normalize_project(p)
    for asset in p.get("assets", []):
        if asset.get("legacyTrack") and not asset["waveform"] and (folder / asset["file"]).is_file():
            key = digest("legacy-waveform", asset["file"])
            cache = folder / (key + ".json")
            with lock(key):
                if not cache.exists():
                    samples = waveform(folder / asset["file"])
                    with tempfile.TemporaryDirectory(dir=folder) as tmp:
                        temp = Path(tmp) / "peaks.json"
                        temp.write_text(json.dumps(samples))
                        temp.replace(cache)
                asset["waveform"] = json.loads(cache.read_text())
    for scene in p["scenes"]:
        legacy = scene.get("legacyAudio")
        if legacy and scene.get("chosen") and (folder / legacy["file"]).is_file():
            generated_source(folder, p, scene, allow_generation=False)
    return p


def renarrate(folder, brand, project, scene_id, speech, token):
    from media_render import renarrate as replace_narration
    replace_narration(folder, brand, project, scene_id, speech, token)
