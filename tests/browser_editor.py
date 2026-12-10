"""Exercise file-first editing, the browser player and return-to-work using a fresh instance."""
import argparse
import contextlib
import math
import os
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@contextlib.contextmanager
def studio(directory, port=0):
    process = subprocess.Popen(
        [sys.executable, "-u", str(ROOT / "server.py"), "--instance", str(directory), "--port", str(port)],
        stdout=subprocess.PIPE, text=True, env={**os.environ, "ORON_MODE": "demo"})
    try:
        address = process.stdout.readline().split(" — ")[1].split(" (")[0]
        yield address
    finally:
        process.terminate()
        process.wait(timeout=10)


def tones(path):
    rate = 24000
    with wave.open(str(path), "wb") as track:
        track.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        for hz in (330, 600, 900):
            track.writeframes(b"".join(struct.pack("<h", round(12000 * math.sin(2 * math.pi * hz * i / rate))) for i in range(rate)))


def dominant(path, at):
    data = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-vn",
                                    "-f", "s16le", "-ac", "1", "-ar", "12000", "pipe:1"])
    begin = int(at * 12000) * 2
    window = data[begin:begin+6000]
    samples = struct.unpack("<" + "h" * (len(window)//2), window)
    assert samples and max(map(abs, samples)) > 1000, "unexpected silence"
    crossings = sum(a < 0 <= b for a, b in zip(samples, samples[1:]))
    return round(crossings * 12000 / len(samples))


def seek(page, seconds):
    page.locator("#editSeek").evaluate("(e,t)=>{e.value=t;e.dispatchEvent(new Event('input',{bubbles:true}))}", str(seconds))


def run(browser, temp, screenshots=None):
    original = temp / "הקלטת בדיקה.wav"
    tones(original)
    context = browser.new_context(viewport={"width": 1280, "height": 850}, accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    with studio(temp / "instance") as base:
        duplicate = subprocess.check_output(
            [sys.executable, str(ROOT / "server.py"), "--instance", str(temp / "instance")],
            text=True, timeout=5, env={**os.environ, "ORON_MODE": "demo"})
        assert base in duplicate
        page.goto(base)
        page.locator('[data-do="newEdit"]').first.click()
        page.locator("#orgName").fill("סדנת קול")
        page.locator("#loginName").fill("studio-author")
        page.locator("#pw").fill("local-studio-pass")
        page.locator("#branding button[type=submit]").click()
        page.locator("#editOpen").set_input_files(original)
        expect(page.locator(".picture .edit-segment")).to_have_count(1)
        expect(page.locator("audio#monitor")).to_be_visible()
        seek(page, 1)
        page.locator('[data-edit="split"]').click()
        expect(page.locator(".picture .edit-segment")).to_have_count(2)
        seek(page, 2)
        page.locator('[data-edit="split"]').click()
        expect(page.locator(".picture .edit-segment")).to_have_count(3)
        page.locator(".picture [data-segment]").nth(1).click()
        page.locator('[data-edit="remove"]').click()
        expect(page.locator(".picture .edit-segment")).to_have_count(2)
        page.locator('[data-edit="undo"]').click()
        expect(page.locator(".picture .edit-segment")).to_have_count(3)
        page.locator('[data-edit="redo"]').click()
        expect(page.locator(".picture .edit-segment")).to_have_count(2)
        expect(page.locator("#editStatus")).to_contain_text("נשמר")
        project = page.url.split("#p/")[1]
        page.goto(base)
        expect(page.locator(".picture .edit-segment")).to_have_count(2)
        assert page.url.endswith(project)
        page.locator('[data-edit="preview"]').click()
        expect(page.locator("audio#monitor")).to_have_js_property("paused", False)
        preview = page.locator("#monitor").get_attribute("src")
        page.locator("#monitor").evaluate("e=>e.pause()")
        page.locator('[data-do="saveFilm"]').click()
        expect(page.locator('#editDownloads a[href*=".mp3"]')).to_be_visible(timeout=45000)
        with page.expect_download() as result:
            page.locator('#editDownloads a[href*=".mp3"]').click()
        output = temp / "edited.mp3"
        result.value.save_as(output)
        frequencies = [dominant(output, at) for at in (0.15, 1.25)]
        assert abs(frequencies[0]-330) < 10 and abs(frequencies[1]-900) < 10, (frequencies, page.request.get(base+"/api/project/"+project).json()["films"][0]["clips"])
        assert abs(page.locator("#monitor").evaluate("e=>e.duration")-2)<.1
        preview_file = temp / "preview.mp4"
        preview_file.write_bytes(page.request.get(base+preview).body())
        assert abs(dominant(preview_file,1.25)-900)<10
        page.set_viewport_size({"width": 375, "height": 812})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        if screenshots:
            screenshots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(screenshots / "editor-phone.png"), full_page=True)
            page.set_viewport_size({"width": 1440, "height": 900})
            page.screenshot(path=str(screenshots / "editor-desktop.png"), full_page=True)
            page.locator('[data-do="projects"]').first.click()
            expect(page.locator('[data-do="openProject"]').first).to_be_visible()
            page.screenshot(path=str(screenshots / "projects.png"), full_page=True)
        page.goto(base + "/#projects")
        page.locator('[data-do="newEdit"]').first.click()
        page.locator("#editOpen").set_input_files(ROOT / "examples/studio-sample.mov")
        expect(page.locator(".picture .edit-segment")).to_have_count(1)
        page.locator('[data-edit="replaceSound"]').click()
        page.locator("#editSound").set_input_files(original)
        expect(page.locator("#modal")).not_to_be_visible()
        expect(page.locator(".picture .edit-segment")).to_have_count(1)
        expect(page.locator('[data-field="linked"]')).not_to_be_checked()
        page.locator('[data-edit="preview"]').click()
        expect(page.locator("video#monitor")).to_have_js_property("paused", False, timeout=45000)
        video_preview = temp / "voiceover.mp4"
        video_preview.write_bytes(page.request.get(base+page.locator("#monitor").get_attribute("src")).body())
        assert abs(dominant(video_preview, 1.25)-600) < 10
        with page.expect_response(lambda res: res.url.endswith("/api/resume") and res.ok):
            page.goto(base + "/#p/" + project)
        expect(page.locator(".picture .edit-segment")).to_have_count(2)
        state = context.storage_state()
        address_port = int(base.rsplit(":",1)[1])
    context.close()
    with studio(temp/"instance", address_port) as base:
        returning = browser.new_context(storage_state=state)
        p = returning.new_page()
        p.goto(base)
        expect(p.locator(".picture .edit-segment")).to_have_count(2)
        assert p.url.endswith(project)
        p.locator('[data-do="account"]').click()
        p.locator('[data-do="logout"]').click()
        expect(p.locator("#account")).to_contain_text("כניסה")
        p.goto(base)
        expect(p.locator("#signin")).to_be_visible()
        p.locator("#loginName").fill("studio-author")
        p.locator("#pw").fill("local-studio-pass")
        p.locator("#signin button").first.click()
        expect(p.locator(".picture .edit-segment")).to_have_count(2)
        assert p.url.endswith(project)
        returning.close()
    assert not errors, errors
    print("PASS browser file import, waveform, split/remove/undo/redo, autosave, preview and MP3 audio content, MOV voice-over replacement, mobile layout, restart and sign-in")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--screenshots", type=Path)
    options = args.parse_args()
    with tempfile.TemporaryDirectory(prefix="oron-editor-") as directory, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("ORON_CHROMIUM") or None, args=["--disable-dev-shm-usage"])
        try:
            run(browser, Path(directory), options.screenshots)
        finally:
            browser.close()
