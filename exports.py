import base64
import html
import io
import json
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from studio import default_lesson_settings, need, selected

ROOT = Path(__file__).resolve().parent


def graph(activity):
    edges = {"watch": ["practice"], "practice": ["done"], "done": []}
    if activity in ("quiz", "branch", "dialog", "choice"):
        edges["practice"].append("retry")
        edges["retry"] = ["practice"]
    return edges


def validate(p, folder):
    need(p["films"] and selected(p), "חסרים סרטונים או סצנות")
    for f in p["films"]:
        need(
            f["output"]
            and "draftClips" not in f
            and all((folder / f["output"][k]).is_file() for k in ("mp4", "mov", "mp3")),
            "יש לייצא את עריכת המדיה האחרונה לפני מסירה",
        )
        need(all(c["end"] > c["start"] for c in f["clips"]), "נמצא מקטע ריק")
    g = graph(p["activity"])

    def reachable(start):
        seen = set()
        stack = [start]
        while stack:
            n = stack.pop()
            if n in seen:
                continue
            need(n in g, "קישור שבור במסלול")
            seen.add(n)
            stack.extend(g[n])
        return seen

    need(
        reachable("watch") == set(g) and all("done" in reachable(n) for n in g),
        "מסלול ללא סיום נגיש",
    )
    return [
        "כל הסרטונים ניתנים לטעינה",
        "כל שלבי הלומד נגישים",
        "יש מסלול לסיום מכל שלב",
    ]


def manifest(p, assets):
    cp = "http://www.imsglobal.org/xsd/imscp_v1p1"
    adl = "http://www.adlnet.org/xsd/adlcp_v1p3"
    xsi = "http://www.w3.org/2001/XMLSchema-instance"
    for prefix, ns in [("", cp), ("adlcp", adl), ("xsi", xsi)]:
        ET.register_namespace(prefix, ns)

    def tag(name):
        return "{" + cp + "}" + name

    def sub(parent, name, **a):
        return ET.SubElement(parent, tag(name), a)

    m = ET.Element(
        tag("manifest"),
        {
            "identifier": "ORON-" + p["id"],
            "version": str(p["version"]),
            "{"
            + xsi
            + "}schemaLocation": cp
            + " schemas/imscp_v1p1.xsd "
            + adl
            + " schemas/adlcp_v1p3.xsd",
        },
    )
    md = sub(m, "metadata")
    sub(md, "schema").text = "ADL SCORM"
    sub(md, "schemaversion").text = "2004 4th Edition"
    org = sub(sub(m, "organizations", default="org"), "organization", identifier="org")
    sub(org, "title").text = p["title"]
    item = sub(org, "item", identifier="lesson", identifierref="sco")
    sub(item, "title").text = p["title"]
    r = sub(
        sub(m, "resources"),
        "resource",
        identifier="sco",
        type="webcontent",
        href="index.html",
        **{"{" + adl + "}scormType": "sco"}
    )
    for asset in ["index.html", *assets]:
        sub(r, "file", href=asset)
    return ET.tostring(m, encoding="utf-8", xml_declaration=True)


def build(p, brand, folder, kind):
    validate(p, folder)
    assets = {}
    videos = []
    for f in p["films"]:
        file = f["output"]["mp4"]
        path = "media/" + file
        if kind == "scorm":
            assets[path] = folder / file
            url = path
        elif kind == "preview":
            url = "/media/" + p["id"] + "/" + file
        else:
            url = (
                "data:video/mp4;base64,"
                + base64.b64encode((folder / file).read_bytes()).decode()
            )
        durations = f["output"].get("durations") or [
            max(0.0, float(c["end"]) - float(c["start"])) for c in f["clips"]
        ]
        elapsed = 0.0
        clip_meta = []
        for idx, c in enumerate(f["clips"]):
            dur = float(durations[idx]) if idx < len(durations) else max(
                0.0, float(c["end"]) - float(c["start"])
            )
            clip_meta.append(
                dict(
                    startOffset=round(elapsed, 2),
                    endOffset=round(elapsed + dur, 2),
                    sceneId=c.get("sourceId", c["id"]),
                    caption=c.get("caption", ""),
                    element=c.get("element", ""),
                )
            )
            elapsed += dur
        videos.append(
            {
                "id": f["id"],
                "kind": f.get("kind", "main"),
                "name": f["name"],
                "url": url,
                "duration": round(elapsed, 2),
                "captions": [c["caption"] for c in f["clips"]],
                "clips": clip_meta,
            }
        )
    posters = [
        "data:image/webp;base64,"
        + base64.b64encode((ROOT / "static/art" / name).read_bytes()).decode()
        for name in ("hero.webp", "tal.webp")
    ]
    data = dict(
        posters=posters,
        title=p["title"],
        brand=brand,
        activity=p["activity"],
        template=p["template"],
        style=p.get("style"),
        videos=videos,
        scenes=[
            dict(id=s["id"], script=s["script"], fact=s["knowledge"])
            for s in selected(p)
        ],
        questions=p.get("questions", []),
        lessonSettings={**default_lesson_settings(), **p.get("lessonSettings", {})},
        graph=graph(p["activity"]),
        scorm=kind == "scorm",
    )
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    text = (
        (ROOT / "static/learner.html")
        .read_text()
        .replace(
            "/*LEARNER_THEME*/", (ROOT / "static/learner-themes.css").read_text(), 1
        )
        .replace("/*LESSON_DATA*/", payload, 1)
    )
    if kind != "scorm":
        return text.encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("imsmanifest.xml", manifest(p, list(assets)))
        z.writestr("index.html", text)
        for name, path in assets.items():
            z.write(path, name)
        for path in (ROOT / "schemas").rglob("*"):
            if path.is_file():
                z.write(path, path.relative_to(ROOT))
    return out.getvalue()
