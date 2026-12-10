"""Entry-point acceptance suite. Only loopback demo. No external API requests."""

import argparse
import contextlib
import functools
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from PIL import Image
from lxml import etree
from playwright.sync_api import sync_playwright, expect
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]


def check(name, condition, details=""):
    if not condition:
        raise AssertionError(name + " " + str(details))
    RESULTS.append({"check": name, "result": "pass", "evidence": details})
    print("PASS", name, flush=True)


def btn(page, action):
    return page.locator('[data-do="' + action + '"]')


def click(page, action):
    btn(page, action).first.click()


def shot(page, name):
    if SHOTS:
        page.screenshot(path=str(SHOTS / (name + ".png")), full_page=True)


def no_overflow(page):
    return page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")


def logo(color):
    stream = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(stream, "PNG")
    return {
        "name": "fictional.png",
        "mimeType": "image/png",
        "buffer": stream.getvalue(),
    }


def register(page, name, user, color, template):
    page.goto(BASE + "/#gallery")
    page.locator('.template[data-id="' + template + '"]').click()
    if page.locator("#signin").is_visible():
        click(page, "register")
    page.locator("#orgName").fill(name)
    page.locator("#logo").set_input_files(logo(color))
    expect(page.locator("#paletteHelp")).to_contain_text("חולץ")
    check(
        "Palette proposed from logo: " + user,
        page.locator("#accent").input_value() != "#b9a8ff",
    )
    page.locator("#accent").fill(color)
    expect(page.locator("#brandpreview")).to_contain_text(name)
    page.locator("#loginName").fill(user)
    page.locator("#pw").fill("fictional-demo-test")
    page.locator("#branding button[type=submit]").click()
    expect(page.locator("#newproject")).to_be_visible()
    page.locator("#title").fill(
        "סדנת ההדפס" if template == "report" else "ספריית גוונים"
    )
    page.locator("#newproject button.primary").click()
    expect(page.locator("#src")).to_be_visible()
    check(
        "Workspace branding: " + user,
        page.evaluate(
            "getComputedStyle(document.body).getPropertyValue('--accent').trim()"
        )
        == color
        and page.locator("#account img").count() == 1,
    )


def doc(page):
    return page.request.get(BASE + "/api/project/" + page.url.split("#p/")[1]).json()


def render_stage(page, target):
    expect(page.locator("h1")).to_have_text(target, timeout=100000)


def approve_all(page):
    expect(page.locator("[data-scene]").first).to_be_visible()
    for card in page.locator("[data-scene]").all():
        card.locator('[data-do="sceneApprove"]').click()
        expect(card.locator(".status")).to_have_text("אושרה ✓")
    click(page, "scriptDone")
    render_stage(page, "דמות וייחוס חזותי")


def generate(page):
    click(page, "generate")
    render_stage(page, "גלריית הטייקים")


def choose_all(page):
    for card in page.locator("[data-scene]").all():
        card.locator('[data-do="choose"]').first.click()
        expect(card.locator(".take.selected")).to_have_count(1)


def finish(page):
    click(page, "assemble")
    render_stage(page, "סטודיו עריכה")
    click(page, "check")
    expect(page.locator('a[href$="/scorm"]')).to_be_visible()


def play(page, selector="video"):
    loc = page.locator(selector).first
    loc.evaluate("async v=>{v.muted=true; await v.play()}")
    expect(loc).to_have_js_property("paused", False)
    loc.evaluate(
        "v=>new Promise((ok,fail)=>{if(v.currentTime>.08)return ok();const timer=setTimeout(()=>fail(Error('Playback stalled')),5000);v.addEventListener('timeupdate',()=>{clearTimeout(timer);ok()},{once:true})})"
    )
    loc.evaluate("v=>v.pause()")


def download(page, suffix, dest):
    with page.expect_download() as info:
        page.locator(suffix).first.click()
    info.value.save_as(dest)
    assert dest.stat().st_size > 100


def probe(file):
    decoded = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(file), "-f", "null", "-"],
        check=True, capture_output=True, text=True,
    )
    executable = os.environ.get("ORON_FFPROBE") or shutil.which("ffprobe")
    if executable:
        out = subprocess.check_output([executable, "-v", "error", "-show_format", "-show_streams",
                                       "-of", "json", str(file)])
        obj = json.loads(out)
        return {
            "codec": [s["codec_name"] for s in obj["streams"]],
            "seconds": round(float(obj["format"]["duration"]), 2),
            "container": obj["format"]["format_name"],
            "brand": obj["format"].get("tags", {}).get("major_brand"),
            "bytes": file.stat().st_size,
        }
    header = decoded.stderr.partition("Stream mapping:")[0]
    timing = re.search(r"Duration: (\d+):(\d+):([\d.]+)", header)
    hours, minutes, seconds = map(float, timing.groups())
    brand = re.search(r"major_brand\s*:\s*(\S+)", header)
    return {
        "codec": re.findall(r"Stream #.*?(?:Video|Audio): (\w+)", header),
        "seconds": seconds + minutes * 60 + hours * 3600,
        "container": re.search(r"Input #0, (.+?), from", header).group(1),
        "brand": brand.group(1) if brand else None,
        "bytes": file.stat().st_size,
    }


class Silent(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def scorm_test(browser, td, export):
    host = td / "lms"
    host.mkdir()
    with zipfile.ZipFile(export) as z:
        z.extractall(host)
    parser = etree.XMLParser(no_network=True)
    schema = etree.XMLSchema(etree.parse(str(host / "schemas/scorm2004.xsd"), parser))
    manifest = etree.parse(str(host / "imsmanifest.xml"), parser)
    schema.assertValid(manifest)
    href = manifest.xpath("string(//*[local-name()='resource']/@href)")
    check(
        "SCORM manifest and all launch resources validate",
        all(
            (host / ref).is_file()
            for ref in manifest.xpath("//*[local-name()='file']/@href")
        )
        and href == "index.html",
    )
    shutil.copyfile(
        ROOT / "node_modules/scorm-again/dist/scorm2004.min.js", host / "runtime.js"
    )
    (host / "qa.html").write_text(
        """<!doctype html><script src="runtime.js"></script><script>
    window.API_1484_11=new Scorm2004API({autocommit:false,logLevel:5,lmsCommitUrl:false});window.events=[];
    for(const method of ['Initialize','SetValue','Commit','Terminate']){const fn=API_1484_11[method].bind(API_1484_11);API_1484_11[method]=(...args)=>{const result=fn(...args);events.push([method,...args,result]);return result}}
    </script><iframe style="width:95vw;height:85vh" src="index.html"></iframe>"""
    )
    serv = ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Silent, directory=host)
    )
    threading.Thread(target=serv.serve_forever, daemon=True).start()
    try:
        p = browser.new_page()
        p.goto(f"http://127.0.0.1:{serv.server_port}/qa.html")
        fr = p.frame_locator("iframe")
        fr.locator("video").evaluate("async v=>{v.muted=true;await v.play();v.pause()}")
        fr.locator('[data-act="practice"]').click()
        fr.locator("#report").fill("תיעדנו את הגוון בכרטיס והחזרנו את הגלופה למדף.")
        fr.locator('[data-act="submitreport"]').click()
        check(
            "SCORM 2004 4th Edition SCO reports completion and score to scorm-again 3.5.0",
            p.evaluate(
                "API_1484_11.GetValue('cmi.completion_status')==='completed' && API_1484_11.GetValue('cmi.success_status')==='passed' && API_1484_11.GetValue('cmi.score.scaled')==='1'"
            ),
        )
        p.evaluate("document.querySelector('iframe').src='about:blank'")
        p.wait_for_function("events.some(x=>x[0]==='Terminate')")
        events = p.evaluate("events")
        check(
            "SCORM Initialize, SetValue, Commit, Terminate accepted",
            all(e[-1] == "true" for e in events)
            and {"Initialize", "SetValue", "Commit", "Terminate"}
            == {e[0] for e in events},
            len(events),
        )
        p.close()
    finally:
        serv.shutdown()
        serv.server_close()


def check_live_model_selection(page):
    """Exercise the live chooser against a recorded catalog without sending a provider request."""
    state = page.request.get(BASE + "/api/state").json()
    project = doc(page)
    for scene, previous in zip(project["scenes"], ("seedance", "mini", "heygen")):
        scene["model"] = previous
    state.update(mode="live", models=[])
    full, mini = "bytedance/seedance-2.5", "bytedance/seedance-2.0-mini"
    catalog = [{"id": mini, "name": "Mini"}, {"id": full, "name": "Seedance", "frameImages": ["first_frame"]}]
    view = page.context.new_page()
    try:
        view.route("**/api/state", lambda r: r.fulfill(json=state))
        view.route("**/api/models**", lambda r: r.fulfill(json={"models": catalog}))
        def project_route(route):
            if route.request.method == "GET":
                route.fulfill(json=project)
            else:
                route.continue_()
        view.route("**/api/project/" + project["id"], project_route)
        view.goto(page.url)
        choices = view.locator("[data-model]")
        expect(choices.nth(0)).to_have_value(full)
        expect(choices.nth(1)).to_have_value(mini)
        expect(choices.nth(2)).to_have_value("")
        generate_button = view.locator('[data-do="generate"]')
        expect(generate_button).to_be_disabled()
        choices.nth(2).select_option(full)
        expect(generate_button).to_be_enabled()
        view.locator("#reference").set_input_files(logo("#7295a5"))
        expect(choices.nth(1)).to_have_value("")
        expect(generate_button).to_be_disabled()
        choices.nth(1).select_option(full)
        expect(generate_button).to_be_enabled()
        check("Legacy model IDs map explicitly; unavailable models and references require a choice", True)
    finally:
        view.close()


def run(browser, td, out):
    ctx = browser.new_context(
        viewport={"width": 1440, "height": 950}, accept_downloads=True
    )
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(BASE)
    expect(page.locator(".template")).to_have_count(11)
    check(
        "Desktop RTL catalog with 10 graphical templates and blank route",
        page.locator("html").get_attribute("dir") == "rtl" and no_overflow(page),
    )
    shot(page, "gallery")
    page.set_viewport_size({"width": 375, "height": 812})
    check("375px gallery fits viewport", no_overflow(page))
    shot(page, "mobile")
    register(page, "סדנת שקד", "studio-alpha", "#80bda9", "report")
    pdf = io.BytesIO()
    c = Canvas(pdf)
    c.drawString(30, 700, "Fictional studio worksheet")
    c.showPage()
    c.save()
    page.locator("#srcfile").set_input_files(
        {"name": "studio.pdf", "mimeType": "application/pdf", "buffer": pdf.getvalue()}
    )
    expect(page.locator("#src")).to_have_value("Fictional studio worksheet")
    check("Text PDF imported through file picker", True)
    click(page, "sample")
    source = page.locator("#src").input_value()
    click(page, "source")
    render_stage(page, "אישור התסריט")
    check("375px script editing fits viewport", no_overflow(page))
    click(page, "scriptDone")
    expect(page.locator("#toast")).to_contain_text("אישור")
    first = page.locator("[data-scene]").first
    first.locator("textarea").fill("אין להניח גיליון ניסיון על שולחן העבודה.")
    expect(first.locator(".mismatch")).to_be_visible()
    first.locator('[data-do="sceneApprove"]').click()
    expect(page.locator("#toast")).to_contain_text("מפורש")
    first.locator(".override").check()
    first.locator('[data-do="sceneApprove"]').click()
    expect(first.locator(".status")).to_have_text("אושרה ✓")
    first.locator("textarea").fill(source.splitlines()[0])
    approve_all(page)
    check("Script gate, source conflict, explicit override and correction", True)
    check_live_model_selection(page)
    page.locator("[data-model]").nth(0).select_option("heygen")
    page.locator("[data-model]").nth(2).select_option("mini")
    check(
        "Fictional instructor portraits and credited setting photos load",
        page.locator(".photoChoice .portrait").count() == 3
        and page.locator(".photoChoice img").evaluate_all(
            "imgs=>imgs.every(i=>i.complete&&i.naturalWidth>0)"
        ),
    )
    shot(page, "character")
    generate(page)
    choose_all(page)
    old = doc(page)
    assert all(len(s["takes"]) == 2 for s in old["scenes"])
    mid = page.locator("[data-scene]").nth(1)
    mid.locator('[data-do="regen"]').click()
    render_stage(page, "גלריית הטייקים")
    expect(mid.locator("video")).to_have_count(3)
    after = doc(page)
    check(
        "Regenerating one take retains all existing approved selections",
        [s["chosen"] for s in old["scenes"]] == [s["chosen"] for s in after["scenes"]],
    )
    mid.locator('[data-do="choose"]').last.click()
    expect(mid.locator(".take.selected b")).to_have_text("טייק 3")
    finish(page)
    check("375px editor fits viewport", no_overflow(page))
    page.set_viewport_size({"width": 1440, "height": 900})
    shot(page, "editor")
    play(page, "#monitor")
    check("Assembled video plays in browser", True)
    page.locator("[data-clip]").first.locator(".start").fill("0.5")
    page.locator(".element").first.fill("בדיקת צבע")
    page.locator(".caption").first.fill("מניחים גיליון ניסיון")
    click(page, "saveFilm")
    render_stage(page, "סטודיו עריכה")
    page.locator("summary").filter(has_text="הערות בדיקה").click()
    page.locator("#noteTime").fill("1.2")
    page.locator("#note").fill("בדיקת הכיתוב")
    click(page, "comment")
    expect(page.locator("summary").filter(has_text="הערות בדיקה")).to_contain_text(
        "(1)"
    )
    btn(page, "filmTab").nth(1).click()
    expect(page.locator("summary").filter(has_text="הערות בדיקה")).to_contain_text(
        "(0)"
    )
    btn(page, "filmTab").first.click()
    check(
        "Trim, overlay, caption, timestamp note, independent second editor",
        doc(page)["films"][0]["clips"][0]["start"] == 0.5
        and len(doc(page)["films"][0]["comments"]) == 1,
    )
    click(page, "check")
    expect(page.locator('a[href$="/scorm"]')).to_be_visible()
    click(page, "freeze")
    expect(page.locator('a[href$="/active"]')).to_be_visible()
    for ext in ("mp3", "mp4", "mov"):
        dest = out / ("studio-sample." + ext)
        download(page, f'a[href*=".{ext}?download"]', dest)
        meta = probe(dest)
        check(
            "Playable " + ext.upper() + " download",
            meta["seconds"] > 11
            and (
                "mp3" in meta["codec"]
                if ext == "mp3"
                else "h264" in meta["codec"] and "aac" in meta["codec"]
            ),
            meta,
        )
    download(page, 'a[href$="/html"]', out / "studio-sample.html")
    download(page, 'a[href$="/scorm"]', out / "studio-scorm2004-4e.zip")
    local = browser.new_context(offline=True, viewport={"width": 375, "height": 812})
    learner = local.new_page()
    learner.goto((out / "studio-sample.html").as_uri())
    play(learner)
    learner.locator('[data-act="practice"]').click()
    learner.locator("#report").fill("סיימנו את העבודה והחזרנו את הציוד למקום.")
    learner.locator('[data-act="submitreport"]').click()
    check(
        "Standalone HTML plays offline, branded learner completes on mobile",
        no_overflow(learner)
        and "הושלמה" in learner.locator("#screen").inner_text()
        and "סדנת שקד" in learner.locator("#brand").inner_text(),
    )
    local.close()
    scorm_test(browser, td, out / "studio-scorm2004-4e.zip")
    current = doc(page)
    stale = page.request.post(
        BASE + "/api/project/" + current["id"],
        data={"rev": current["rev"] - 1, "action": "preflight"},
    )
    check("Stale concurrent edit receives 409", stale.status == 409)
    p1 = doc(page)
    oldfiles = [s["chosen"] for s in p1["scenes"]]
    pid = p1["id"]
    media = p1["films"][0]["output"]["mp4"]
    click(page, "revision")
    newsource = source.replace("צבע אחד", "שני צבעים")
    page.locator("#src").fill(newsource)
    click(page, "compare")
    expect(page.locator("[data-change]")).to_have_count(1)
    click(page, "close")
    check("Declining update preserves version", doc(page)["version"] == 1)
    click(page, "revision")
    page.locator("#src").fill(newsource)
    click(page, "compare")
    page.locator('#modal [data-field="caption"]').uncheck()
    click(page, "apply")
    render_stage(page, "אישור התסריט")
    v = doc(page)
    check(
        "Partial update changes only selected components and preserves other scenes and takes",
        v["version"] == 2
        and v["scenes"][1]["caption"] == p1["scenes"][1]["caption"]
        and v["scenes"][0] == p1["scenes"][0]
        and v["scenes"][2] == p1["scenes"][2]
        and oldfiles == [s["chosen"] for s in v["scenes"]],
    )
    arch = page.request.get(BASE + "/lesson/" + pid + "/preview?version=1")
    check(
        "Frozen previous approved version can still play",
        arch.status == 200 and media in arch.text() and "שני צבעים" not in arch.text(),
    )
    frozen = page.request.get(BASE + "/lesson/" + pid + "/active")
    check(
        "Approved local edition remains active during revision",
        frozen.status == 200
        and media in frozen.text()
        and "שני צבעים" not in frozen.text(),
    )
    approve_all(page)
    generate(page)
    choose_all(page)
    finish(page)
    # A full revision keeps the approved edition and all historical takes.
    v2 = doc(page)
    click(page, "revision")
    page.locator("#src").fill(newsource.replace("שני צבעים", "שלושה צבעים"))
    click(page, "compare")
    click(page, "applyAll")
    render_stage(page, "אישור התסריט")
    full = doc(page)
    check(
        "Update all invalidates the affected choice and preserves earlier takes",
        full["version"] == 3
        and full["scenes"][1]["chosen"] is None
        and full["scenes"][1]["takes"] == v2["scenes"][1]["takes"]
        and full["scenes"][0] == v2["scenes"][0],
    )
    click(page, "account")
    click(page, "team")
    page.locator("#member").fill("studio-editor")
    page.locator("#memberPw").fill("fictional-editor-test")
    page.locator("#team button").click()
    expect(page.locator("#modal")).not_to_be_visible()
    other = browser.new_context(viewport={"width": 375, "height": 812})
    p2 = other.new_page()
    register(p2, "בית הצבע", "studio-beta", "#f2ae82", "catalog")
    check(
        "Wrong tenant cannot list, read, mutate, stream or export first tenant",
        pid not in p2.request.get(BASE + "/api/state").text()
        and all(
            p2.request.get(BASE + url).status == 404
            for url in [
                "/api/project/" + pid,
                "/media/" + pid + "/" + media,
                "/lesson/" + pid + "/scorm",
            ]
        )
        and p2.request.post(
            BASE + "/api/project/" + pid, data={"rev": 0, "action": "approve"}
        ).status
        == 404,
    )
    text = "מכינים שתי דוגמיות צבע."
    p2.locator("#srcfile").set_input_files(
        {"name": "palette.txt", "mimeType": "text/plain", "buffer": text.encode()}
    )
    expect(p2.locator("#src")).to_have_value(text)
    click(p2, "source")
    approve_all(p2)
    generate(p2)
    choose_all(p2)
    finish(p2)
    view = other.new_page()
    view.goto(BASE + "/lesson/" + doc(p2)["id"] + "/preview")
    expect(view.locator("#brand")).to_have_text("בית הצבע")
    view.locator('[data-act="practice"]').click()
    view.locator('[data-act="view0"]').click()
    view.locator('[data-act="view1"]').click()
    view.locator('[data-act="catalogdone"]').click()
    check(
        "Second tenant tiled catalog branded learner and ending",
        view.locator("#screen h2").inner_text() == "הלומדה הושלמה ✓"
        and no_overflow(view),
    )
    col = browser.new_context()
    u = col.new_page()
    u.goto(BASE)
    expect(u.locator("#signin")).to_be_visible()
    u.locator("#loginName").fill("studio-editor")
    u.locator("#pw").fill("fictional-editor-test")
    u.locator("#signin button").first.click()
    expect(u.locator("#account")).to_contain_text("סדנת שקד")
    check(
        "Second instructor within first tenant can open course without admin role",
        u.request.get(BASE + "/api/project/" + pid).status == 200
        and u.request.post(
            BASE + "/api/team", data={"login": "test", "password": "1234567890"}
        ).status
        == 403,
    )
    # Start each remaining template from the public gallery and complete its actual learner UI.
    for tid in (
        "branch",
        "process",
        "welcome",
        "dialog",
        "demo",
        "spot",
        "micro",
        "exam",
        "custom",
    ):
        page.goto(BASE + "/#gallery")
        page.locator('.template[data-id="' + tid + '"]').click()
        page.locator("#title").fill("תבנית בדיקה " + tid)
        if tid == "custom":
            page.locator("#activity").select_option("flip")
        page.locator("#newproject button.primary").click()
        page.locator("#src").fill("בוחרים נייר בדיקה לסדנה.")
        click(page, "source")
        approve_all(page)
        generate(page)
        choose_all(page)
        finish(page)
        prv = ctx.new_page()
        prv.goto(BASE + "/lesson/" + doc(page)["id"] + "/preview")
        prv.locator('[data-act="practice"]').click()
        if tid in ("branch", "dialog", "spot", "exam"):
            prv.locator('[data-act="wrong"]').click()
            expect(prv.locator("#screen")).to_contain_text("נחזור למקור")
            prv.locator('[data-act="practice"]').click()
            prv.locator('[data-act="correct"]').click()
        elif tid == "welcome":
            prv.locator("[data-check]").check()
            prv.locator('[data-act="check"]').click()
        else:
            if tid in ("micro", "custom"):
                prv.locator('[data-act="flip"]').click()
            prv.locator('[data-act="next"]').click()
        check(
            "Gallery-to-learner path and ending: " + tid,
            prv.locator("#screen h2").inner_text() == "הלומדה הושלמה ✓",
        )
        prv.close()
    check("No page JavaScript exceptions", not errors, errors)
    ctx.close()
    other.close()
    col.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--examples", type=Path)
    ap.add_argument("--results", type=Path)
    ap.add_argument("--screenshots", type=Path)
    args = ap.parse_args()
    RESULTS = []
    SHOTS = args.screenshots
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="oron-qa-") as temp:
        td = Path(temp)
        out = (args.examples or td / "exports").resolve()
        out.mkdir(parents=True, exist_ok=True)
        with subprocess.Popen(
            [
                "sh",
                str(ROOT / "start.sh"),
                "--port",
                "0",
                "--instance",
                str(td / "instance"),
            ],
            stdout=subprocess.PIPE,
            text=True,
            env={**os.environ, "ORON_MODE": "demo"},
        ) as proc:
            try:
                BASE = proc.stdout.readline().split(" — ")[1].split(" (")[0]
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(
                        executable_path=os.environ.get("ORON_CHROMIUM") or None,
                        args=["--no-sandbox", "--disable-dev-shm-usage"],
                    )
                    run(browser, td, out)
                    browser.close()
            finally:
                proc.terminate()
    if args.results:
        args.results.write_text(
            json.dumps(RESULTS, ensure_ascii=False, indent=2) + "\n"
        )
