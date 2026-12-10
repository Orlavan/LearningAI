"""OrOn studio domain. All mutations are applied transactionally by server.py."""

import copy
import difflib
import re
import uuid
import production


def uid():
    return uuid.uuid4().hex


class Rule(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Rule(message)


def clean(value, limit=4000):
    need(
        isinstance(value, str) and 0 < len(value.strip()) <= limit,
        "נדרש טקסט באורך מתאים",
    )
    return value.strip()


# id, display name, learner interaction, short explanation
TEMPLATES = [
    ("report", "דוח פעולה", "report", "צפייה, תיעוד ומשוב על תיאור האירוע"),
    ("catalog", "קטלוג וידאו", "catalog", "ספריית פרקים לבחירה ולצפייה"),
    ("branch", "תרחיש מסתעף", "branch", "החלטה עם מסלול המשך או חזרה לתרגול"),
    ("process", "הדרכת נוהל", "steps", "מעבר מודרך בין שלבי העבודה"),
    ("welcome", "קליטת עובד", "check", "רשימת משימות ליום הראשון"),
    ("dialog", "סימולציית שיחה", "dialog", "בחירת תגובה בשיחה עם מנחה"),
    ("demo", "הדגמת תהליך", "steps", "הדגמה חזותית ומעקב אחר שלבי ביצוע"),
    ("spot", "מצאו את הטעות", "choice", "זיהוי התיאור שאינו תואם למקור"),
    ("micro", "מיקרו־למידה", "flip", "כרטיסי ידע קצרים עם חשיפה עצמית"),
    ("exam", "מבחן הסמכה", "quiz", "בדיקת ידע עם ציון ותיקון"),
    ("custom", "יצירה מאפס", "custom", "בחירת מבנה הלומדה והפעילות באופן עצמאי"),
]
MODELS = ("heygen", "seedance", "mini")
LESSON_THEMES = ("cinematic", "editorial", "corporate")
SAMPLE = "בפתיחת סדנת ההדפס מניחים גיליון ניסיון על שולחן העבודה.\nלפני ההדפסה בוחרים צבע אחד ומתעדים אותו בכרטיס העבודה.\nבסיום הסדנה מחזירים את הגלופה למדף המסומן."


def default_lesson_settings():
    return dict(
        theme="cinematic",
        passScore=70,
        instantFeedback=True,
        allowRewatch=True,
        requireCheckpoints=False,
    )


def sections(source):
    source = clean(source, 48000)
    rows = [x.strip() for x in re.split(r"\n\s*\n|\n", source) if x.strip()]
    if len(rows) == 1:
        rows = re.split(r"(?<=[.!?])\s+", rows[0])
    need(
        0 < len(rows) <= 40 and all(len(x) <= 2000 for x in rows),
        "יש לחלק את המקור לעד 40 פסקאות, ועד 2,000 תווים בפסקה",
    )
    return rows


def scene(line):
    return dict(
        id=uid(),
        source=line,
        script=line,
        caption=line,
        knowledge=line,
        selected=True,
        approved=False,
        override=False,
        takes=[],
        chosen=None,
        model="seedance",
    )


def project(template, title, activity=None, style=None):
    if template == "media":
        from media_editor import media_project
        return media_project(title)
    templates = {t[0]: t for t in TEMPLATES}
    need(template in templates, "תבנית לא מוכרת")
    activity = templates[template][2] if template != "custom" else activity
    need(
        activity in {x[2] for x in TEMPLATES if x[0] != "custom"},
        "יש לבחור פעילות ללומדה",
    )
    style = style or production.default(template, activity)
    need(style in production.STYLES, "סגנון הצילום אינו מוכר")
    return dict(
        id=uid(),
        title=clean(title, 120),
        template=template,
        activity=activity,
        style=style,
        styleVersion=production.VERSION,
        stage="source",
        scenes=[],
        source="",
        sourceName="",
        version=1,
        character=None,
        films=[],
        questions=[],
        lessonSettings=default_lesson_settings(),
        history=[],
        progress="",
        error="",
        rev=0,
    )


def selected(p):
    return [s for s in p["scenes"] if s["selected"]]


def find(rows, sid):
    item = next((s for s in rows if s["id"] == sid), None)
    need(item is not None, "הרכיב אינו קיים")
    return item


def warning(script, source):
    normalize = lambda x: " ".join(re.findall(r"[\w]+", x.casefold()))
    return normalize(script) != normalize(source)


def stage(p, *allowed):
    need(p["stage"] in allowed, "יש להשלים את השלב הקודם")


def synchronize_films(p):
    from media_editor import new_clip, normalize_project, scene_duration
    normalize_project(p)
    rows = selected(p)
    if not p["films"]:
        p["films"] = [
            dict(id=uid(), name=name, kind=kind, clips=[], comments=[], output=None)
            for name, kind in [("סרטון ההדרכה", "main"), ("סרטון הסיכום", "summary")]
        ]
    assets = {asset["id"] for asset in p.get("assets", [])}
    for film in p["films"]:
        mapping = {s["id"]: s for s in (rows if film["kind"] == "main" else rows[-1:])}
        known = set(film.get("sceneIds", []))
        pending = []
        for key in ("clips", "draftClips"):
            if key not in film:
                continue
            clips = [c for c in film[key] if c["sourceId"] in mapping or c["sourceId"] in assets]
            for c in clips:
                source = mapping.get(c["sourceId"], {})
                prior = source.get("editorSource", {})
                if (prior and (prior["takeId"] != source["chosen"] or prior["script"] != source["script"])
                        and c["linked"] and c["start"] == c["audioStart"] == 0
                        and abs(c["end"] - prior.get("naturalDuration", prior["duration"])) < 0.001
                        and abs(c["audioEnd"] - prior.get("naturalDuration", prior["duration"])) < 0.001):
                    pending.append(c["id"])
                if c.get("audioSourceId") and c["audioSourceId"] not in mapping and c["audioSourceId"] not in assets:
                    c.pop("audioSourceId")
                    c.update(audioStart=c["start"], audioEnd=c["end"], linked=True)
            for sid, scene in mapping.items():
                if sid not in known:
                    c = new_clip(sid, scene_duration(scene), scene["caption"])
                    clips.append(c)
                    pending.append(c["id"])
            film[key] = clips
        film["autoDurationIds"] = pending
        film["sceneIds"] = list(mapping)


def changes(p, text):
    old = p["scenes"]
    new = sections(text)
    # Align exact lines first, including moved lines. Pair only residual replacements.
    unused = list(range(len(old)))
    pairs = {}
    for j, line in enumerate(new):
        i = next((i for i in unused if old[i]["source"] == line), None)
        if i is not None:
            pairs[j] = i
            unused.remove(i)
    missing = [j for j in range(len(new)) if j not in pairs]
    for j in missing:
        if unused:
            i = max(
                unused,
                key=lambda i: (
                    difflib.SequenceMatcher(None, old[i]["source"], new[j]).ratio(),
                    -abs(i - j),
                ),
            )
            pairs[j] = i
            unused.remove(i)
    out = []
    for j, line in enumerate(new):
        i = pairs.get(j)
        s = old[i] if i is not None else None
        if not s or line != s["source"] or i != j:
            kind = "add" if not s else ("move" if line == s["source"] else "edit")
            out.append(
                dict(
                    key="n" + str(j),
                    kind=kind,
                    idx=j,
                    id=s["id"] if s else None,
                    before=s["source"] if s else "",
                    after=line,
                )
            )
    for i in unused:
        out.append(
            dict(
                key="d" + str(i),
                kind="remove",
                idx=i,
                id=old[i]["id"],
                before=old[i]["source"],
                after="",
            )
        )
    return out


def version(p, b):
    stage(p, "editor", "ready")
    text = clean(b["source"], 48000)
    diff = changes(p, text)
    if b["action"] == "compare":
        return {"diff": diff}
    picks = b["picks"]
    need(
        isinstance(picks, dict) and set(picks) <= set(d["key"] for d in diff),
        "בחירת שינויים לא תקינה",
    )
    if not picks:
        return None
    snapshot = copy.deepcopy(
        {k: v for k, v in p.items() if k not in ("history", "approvedEdition")}
    )
    p["history"].append(snapshot)
    for d in diff:
        if d["key"] not in picks:
            continue
        fields = picks[d["key"]]
        need(
            isinstance(fields, list)
            and len(fields) > 0
            and set(fields) <= {"script", "caption", "knowledge", "visual"},
            "יש לבחור רכיבים לעדכון",
        )
        if d["kind"] == "add":
            p["scenes"].insert(d["idx"], scene(d["after"]))
            continue
        s = find(p["scenes"], d["id"])
        if d["kind"] == "remove":
            p["scenes"].remove(s)
            continue
        if d["kind"] == "move":
            p["scenes"].remove(s)
            p["scenes"].insert(d["idx"], s)
            continue
        s["source"] = d["after"]
        s["approved"] = False
        s["override"] = False
        for field in set(fields) & {"script", "caption", "knowledge"}:
            s[field] = d["after"]
        legacy_tracks = {a["id"] for a in p.get("assets", []) if a.get("legacyTrack")}
        for f in p["films"]:
            for c in [*f["clips"], *f.get("draftClips", [])]:
                if c.get("sourceId", c["id"]) != s["id"]:
                    continue
                if "caption" in fields:
                    c["caption"] = d["after"]
                if "script" in fields and c.get("audioSourceId") in legacy_tracks:
                    c.pop("audioSourceId")
                    c.update(audioStart=c["start"], audioEnd=c["end"], linked=True)
        if "visual" in fields:
            s["chosen"] = None
            s["newTake"] = True
    need(len(p["scenes"]) > 0, "הגרסה צריכה להכיל לפחות סצנה אחת")
    p["source"] = "\n".join(s["source"] for s in p["scenes"])
    p["submittedSource"] = text
    p["sourceName"] = clean(b.get("name", "גרסת מקור"), 180)
    p["version"] += 1
    p["stage"] = "script"
    for f in p["films"]:
        f["output"] = None
    return None


def configure_shots(p, b):
    old_style = p.get("style") or production.default(p["template"], p["activity"])
    style = b.get("style", old_style)
    need(isinstance(style, str) and style in production.STYLES, "סגנון הצילום אינו מוכר")
    choice = b["character"]
    need(choice in production.CONTEXTS, "יש לבחור דמות")
    prompts = b.get("prompts", {})
    overrides = b.get("promptOverrides", {})
    need(isinstance(prompts, dict) and isinstance(overrides, dict), "תדריך צילום לא תקין")
    p.update(style=style, styleVersion=production.VERSION)
    for s in selected(p):
        sid = s["id"]
        subject = prompts.get(sid, s.get("visualPrompt", ""))
        need(isinstance(subject, str) and len(subject) <= 1800, "התיאור החזותי ארוך מדי")
        changed = old_style != style or choice != p.get("character") or subject.strip() != s.get("visualPrompt", "")
        previous = s.get("promptOverrides", {})
        custom = overrides.get(sid, {} if changed else previous)
        need(isinstance(custom, dict) and set(custom) <= {"0", "1", "2"}, "בחירת טייק לתדריך אינה תקינה")
        custom = {key: clean(value, 5000) for key, value in custom.items()}
        if (changed or custom != previous) and s["takes"]:
            s.update(newTake=True, chosen=None)
        s.update(visualPrompt=subject.strip(), promptOverrides=custom)


def validate_lesson_settings(raw, current=None):
    base = {**default_lesson_settings(), **(current or {})}
    need(isinstance(raw, dict), "הגדרות הלומדה אינן תקינות")
    theme = raw.get("theme", base["theme"])
    need(theme in LESSON_THEMES, "ערכת העיצוב אינה מוכרת")
    pass_score = raw.get("passScore", base["passScore"])
    need(
        isinstance(pass_score, (int, float))
        and not isinstance(pass_score, bool)
        and 0 <= pass_score <= 100,
        "ציון המעבר צריך להיות בין 0 ל־100",
    )
    out = dict(
        theme=theme,
        passScore=int(round(pass_score)),
        instantFeedback=bool(raw.get("instantFeedback", base["instantFeedback"])),
        allowRewatch=bool(raw.get("allowRewatch", base["allowRewatch"])),
        requireCheckpoints=bool(
            raw.get("requireCheckpoints", base["requireCheckpoints"])
        ),
    )
    return out


def validate_questions(p, items):
    need(
        isinstance(items, list) and len(items) <= 60,
        "ניתן לשמור עד 60 שאלות בלומדה",
    )
    film_ids = [f["id"] for f in p.get("films", [])]
    scene_ids = {s["id"] for s in p.get("scenes", [])}
    seen = set()
    result = []
    for raw in items:
        need(isinstance(raw, dict), "מבנה שאלה לא תקין")
        qid = raw.get("id") or uid()
        need(
            isinstance(qid, str)
            and re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", qid)
            and qid not in seen,
            "מזהה שאלה לא תקין",
        )
        seen.add(qid)
        placement = raw.get("placement", "practice")
        need(placement in ("video", "practice"), "מיקום השאלה אינו תקין")
        kind = raw.get("kind", "mcq")
        need(kind in ("mcq", "boolean", "open"), "סוג השאלה אינו מוכר")
        prompt = clean(raw.get("prompt", ""), 500)
        explanation = raw.get("explanation", "")
        hint = raw.get("hint", "")
        need(
            isinstance(explanation, str) and len(explanation.strip()) <= 800,
            "הסבר המשוב ארוך מדי",
        )
        need(
            isinstance(hint, str) and len(hint.strip()) <= 400,
            "הרמז ארוך מדי",
        )
        scene_id = raw.get("sceneId") or None
        if scene_id not in scene_ids:
            scene_id = None
        film_id = None
        timestamp = None
        if placement == "video":
            film_id = raw.get("filmId") or (film_ids[0] if film_ids else None)
            if film_ids:
                need(film_id in film_ids, "הסרטון המשויך לשאלה אינו קיים")
            t_val = raw.get("time", 0)
            need(
                isinstance(t_val, (int, float))
                and not isinstance(t_val, bool)
                and 0 <= t_val <= 7200,
                "זמן עצירת ההבנה אינו תקין",
            )
            timestamp = round(float(t_val), 2)
        if kind == "open":
            options = []
            correct_index = 0
        elif kind == "boolean":
            raw_opts = raw.get("options") or ["נכון", "לא נכון"]
            need(isinstance(raw_opts, list) and len(raw_opts) == 2, "נדרשות שתי אפשרויות לשאלת נכון/לא נכון")
            options = [clean(x, 240) for x in raw_opts]
            correct_index = raw.get("correctIndex", 0)
            need(
                isinstance(correct_index, int)
                and not isinstance(correct_index, bool)
                and 0 <= correct_index < 2,
                "בחירת התשובה הנכונה אינה תקינה",
            )
        else:
            raw_opts = raw.get("options", [])
            need(
                isinstance(raw_opts, list) and 2 <= len(raw_opts) <= 4,
                "בשאלת בחירה מרובה נדרשות 2 עד 4 אפשרויות",
            )
            options = [clean(x, 240) for x in raw_opts]
            correct_index = raw.get("correctIndex", 0)
            need(
                isinstance(correct_index, int)
                and not isinstance(correct_index, bool)
                and 0 <= correct_index < len(options),
                "בחירת התשובה הנכונה אינה תקינה",
            )
        result.append(
            dict(
                id=qid,
                placement=placement,
                kind=kind,
                filmId=film_id,
                time=timestamp,
                sceneId=scene_id,
                prompt=prompt,
                options=options,
                correctIndex=correct_index,
                explanation=explanation.strip(),
                hint=hint.strip(),
            )
        )
    return result


def _scene_cue_times(p, film):
    """Map sceneId -> end timestamp (slightly before cut) on the given film."""
    cues = {}
    if not film:
        return cues
    clips = film.get("draftClips", film.get("clips", []))
    elapsed = 0.0
    for c in clips:
        dur = max(0.2, float(c.get("end", 0)) - float(c.get("start", 0)))
        end_t = elapsed + dur
        sid = c.get("sourceId", c.get("id"))
        if sid not in cues:
            cues[sid] = round(max(0.4, end_t - min(0.35, dur * 0.15)), 2)
        elapsed = end_t
    return cues


def generate_questions(p, placement="both", film_id=None, replace=False):
    rows = selected(p)
    need(rows, "יש לבחור לפחות סצנה אחת לפני יצירת שאלות")
    films = p.get("films", [])
    target_film = next((f for f in films if f["id"] == film_id), None) or (
        films[0] if films else None
    )
    cues = _scene_cue_times(p, target_film)
    existing = [] if replace else list(p.get("questions", []))
    if not replace:
        existing_keys = {(q["placement"], q.get("sceneId")) for q in existing}
    else:
        existing_keys = set()

    template = p.get("template", "report")
    activity = p.get("activity", "report")

    def distractors_for(index, fact):
        others = [r["knowledge"] for j, r in enumerate(rows) if j != index]
        pool = []
        if others:
            pool.append("מבצעים במקום זאת בשלב זה: " + others[0])
        pool.append("אפשר לדלג על שלב זה ולהמשיך ישר לסיום ללא תיעוד.")
        pool.append("מבצעים את הפעולה רק אם נשאר זמן בסוף התהליך.")
        return pool[:2]

    def build_mcq(index, fact, prompt_text, is_spot=False):
        if is_spot:
            wrong_fact = "מדלגים על ההנחיה הבאה ללא בדיקה: " + fact
            others = [r["knowledge"] for j, r in enumerate(rows) if j != index]
            opts = [wrong_fact, fact]
            opts.append(
                others[0]
                if others
                else "פועלים בהתאם להנחיות המאושרות שמופיעות בלומדה."
            )
            correct_text = wrong_fact
        else:
            d1, d2 = distractors_for(index, fact)
            opts = [fact, d1, d2]
            correct_text = fact
        shift = index % len(opts)
        opts = opts[shift:] + opts[:shift]
        return opts, opts.index(correct_text)

    created = []
    if placement in ("both", "video") and target_film:
        for i, s in enumerate(rows):
            if ("video", s["id"]) in existing_keys:
                continue
            fact = s["knowledge"]
            t_sec = cues.get(s["id"], round((i + 1) * 3.6, 2))
            if i % 2 == 1 and len(rows) > 1:
                # Crisp True/False comprehension check for rhythm variety
                q = dict(
                    id=uid(),
                    placement="video",
                    kind="boolean",
                    filmId=target_film["id"],
                    time=t_sec,
                    sceneId=s["id"],
                    prompt=f"בדיקת הבנה (סצנה {i + 1}): האם ההנחיה המדויקת בשלב זה היא — \"{fact}\"?",
                    options=["נכון, זו בדיוק ההנחיה בשלב זה", "לא נכון, יש לפעול אחרת"],
                    correctIndex=0,
                    explanation=f"נכון מאוד! בסצנה {i + 1} למדנו: {fact}",
                    hint="אפשר לצפות שוב בקטע הקודם כדי לוודא.",
                )
            else:
                opts, ci = build_mcq(
                    i,
                    fact,
                    "",
                    is_spot=False,
                )
                q = dict(
                    id=uid(),
                    placement="video",
                    kind="mcq",
                    filmId=target_film["id"],
                    time=t_sec,
                    sceneId=s["id"],
                    prompt=f"עצירת הבנה · לפי מה שראיתם בקטע {i + 1}, מהי הפעולה הנדרשת?",
                    options=opts,
                    correctIndex=ci,
                    explanation=f"מדויק! לפי סצנה {i + 1}: {fact}",
                    hint=f"התמקדו בפעולה המרכזית שהוצגה בסצנה {i + 1}.",
                )
            created.append(q)

    if placement in ("both", "practice"):
        prompt_map = {
            "branch": "בנקודת ההחלטה של שלב {n}, איזו דרך פעולה תואמת להנחיות?",
            "dialog": "עמית שואל אותך מה עושים בשלב {n}. איזו תשובה מדויקת?",
            "choice": "מצאו את הטעות: איזה מהמשפטים הבאים חורג מההנחיה בשלב {n}?",
            "quiz": "שאלת הסמכה {n}: מה קובעת ההנחיה המאושרת?",
            "report": "אימות פרטים לדוח ({n}): איזו עובדה תואמת למקור?",
        }
        tpl = prompt_map.get(
            activity,
            "בדיקת הבנה ({n}): איזו פעולה נדרשת בהתאם לחומר ההדרכה?",
        )
        for i, s in enumerate(rows[:8]):
            if ("practice", s["id"]) in existing_keys:
                continue
            fact = s["knowledge"]
            is_spot = activity == "choice" or template == "spot"
            opts, ci = build_mcq(i, fact, tpl, is_spot=is_spot)
            created.append(
                dict(
                    id=uid(),
                    placement="practice",
                    kind="mcq",
                    filmId=None,
                    time=None,
                    sceneId=s["id"],
                    prompt=tpl.format(n=i + 1),
                    options=opts,
                    correctIndex=ci,
                    explanation=f"המקור המאושר קובע: {fact}",
                    hint="ניתן לחזור לקטע הרלוונטי בווידאו כדי לרענן את הפרטים.",
                )
            )

    p["questions"] = validate_questions(p, [*existing, *created])
    return p["questions"]


def mutate(p, b):
    op = b.get("action")
    if op == "briefs":
        stage(p, "character")
        draft = copy.deepcopy(p)
        configure_shots(draft, b)
        draft["character"] = b["character"]
        return {"briefs": [
            {"id": s["id"], "takes": [production.take_brief(draft, s, n) for n in range(3)]}
            for s in selected(draft)
        ]}
    if op in ("compare", "version"):
        return version(p, b)
    if op == "source":
        stage(p, "source")
        rows = sections(b["text"])
        p.update(
            source=b["text"],
            sourceName=clean(b["name"], 180),
            scenes=[scene(s) for s in rows],
            stage="script",
        )
    elif op == "scene":
        stage(p, "script")
        s = find(p["scenes"], b["id"])
        script = clean(b["script"], 2000)
        approved = b.get("approved") is True
        override = b.get("override") is True
        need(
            not (approved and warning(script, s["source"]) and not override),
            "הנוסח שונה מן המקור. נדרש אישור מפורש של המדריך",
        )
        if s["caption"] == s["script"]:
            s["caption"] = script
        s.update(
            script=script,
            selected=b["selected"] is True,
            approved=approved,
            override=override,
        )
    elif op == "approve":
        stage(p, "script")
        need(
            selected(p) and all(s["approved"] for s in selected(p)),
            "נדרש אישור לכל סצנה שנבחרה",
        )
        p["stage"] = "character"
    elif op == "approveAll":
        stage(p, "script")
        need(selected(p), "יש לבחור לפחות סצנה אחת")
        for s in selected(p):
            if not warning(s["script"], s["source"]) or s.get("override"):
                s["approved"] = True
    elif op == "addScene":
        stage(p, "script")
        need(len(p["scenes"]) < 40, "ניתן להוסיף עד 40 סצנות")
        text = clean(b.get("text", ""), 2000)
        p["scenes"].append(scene(text))
        p["source"] = "\n".join(s["source"] for s in p["scenes"])
    elif op == "deleteScene":
        stage(p, "script")
        need(len(p["scenes"]) > 1, "הלומדה חייבת להכיל לפחות סצנה אחת")
        s = find(p["scenes"], b["id"])
        p["scenes"].remove(s)
        p["source"] = "\n".join(x["source"] for x in p["scenes"])
    elif op == "moveScene":
        stage(p, "script")
        s = find(p["scenes"], b["id"])
        idx = p["scenes"].index(s)
        delta_idx = -1 if b.get("direction") == "up" else 1
        target_idx = idx + delta_idx
        need(0 <= target_idx < len(p["scenes"]), "לא ניתן להזיז את הסצנה בכיוון זה")
        p["scenes"].insert(target_idx, p["scenes"].pop(idx))
        p["source"] = "\n".join(x["source"] for x in p["scenes"])
    elif op == "generate":
        stage(p, "character")
        slist = selected(p)
        configure_shots(p, b)
        choice = b["character"]
        need(choice in ("maya", "noam", "tal", "upload"), "יש לבחור דמות")
        ref = b.get("reference") if choice == "upload" else None
        need(choice != "upload" or ref, "נדרשת תמונת ייחוס")
        for s in slist:
            model = b["models"].get(s["id"])
            need(model in b.get("_modelIds", MODELS), "מודל לא מוכר")
            if (
                p["character"]
                and (p["character"] != choice or p.get("reference") != ref)
            ) or s["model"] != model:
                s["newTake"] = True
                s["chosen"] = None
            s["model"] = model
        p.update(
            character=choice,
            reference=ref,
            stage="rendering",
            job=dict(
                type="takes",
                ids=[s["id"] for s in slist if not s["takes"] or s.get("newTake")],
            ),
        )
    elif op == "regenerate":
        stage(p, "takes")
        s = find(selected(p), b["id"])
        p.update(stage="rendering", job=dict(type="extra", ids=[s["id"]]))
    elif op == "choose":
        stage(p, "takes")
        s = find(selected(p), b["id"])
        find(s["takes"], b["take"])
        s["chosen"] = b["take"]
    elif op == "chooseDefaults":
        stage(p, "takes")
        for s in selected(p):
            if not s["chosen"] and s["takes"]:
                s["chosen"] = s["takes"][0]["id"]
    elif op == "assemble":
        stage(p, "takes")
        need(all(s["chosen"] for s in selected(p)), "יש לחבר טייק לכל סצנה")
        synchronize_films(p)
        p.update(
            stage="assembling",
            job=dict(type="films", ids=[f["id"] for f in p["films"]]),
        )
    elif op == "renarrate":
        stage(p, "editor", "ready")
        s = find(selected(p), b.get("id"))
        used = any(s["id"] in (c["sourceId"], c.get("audioSourceId"))
                   for f in p["films"] for c in [*f["clips"], *f.get("draftClips", [])])
        need(p["template"] != "media" and s["chosen"] and used and b.get("consent") is True,
             "נדרש אישור להפקת קריינות חדשה לסצנה שנכללה בעריכה")
        p.update(stage="assembling", job=dict(type="narration", ids=[s["id"]]))
    elif op == "film":
        from media_editor import apply_film
        apply_film(p, b)
    elif op == "draft":
        from media_editor import save_draft
        save_draft(p, b["id"], b["clips"])
    elif op == "comment":
        stage(p, "editor", "ready")
        f = find(p["films"], b["id"])
        time = float(b["time"])
        clips = f.get("draftClips", f["clips"])
        lengths = (f.get("output") or {}).get("durations") if "draftClips" not in f else None
        duration = sum(lengths or [c["end"] - c["start"] for c in clips])
        need(0 <= time <= duration + 0.001, "זמן ההערה מחוץ לסרטון")
        f["comments"].append(dict(id=uid(), time=time, text=clean(b["text"], 500)))
    elif op == "uncomment":
        stage(p, "editor", "ready")
        f = find(p["films"], b["id"])
        f["comments"].remove(find(f["comments"], b["note"]))
    elif op == "questions":
        stage(p, "script", "character", "takes", "editor", "ready")
        need(p.get("template") != "media", "שאלות הבנה זמינות בפרויקטי לומדה")
        p["questions"] = validate_questions(p, b.get("questions", []))
    elif op == "autoQuestions":
        stage(p, "script", "character", "takes", "editor", "ready")
        need(p.get("template") != "media", "שאלות הבנה זמינות בפרויקטי לומדה")
        placement = b.get("placement", "both")
        need(placement in ("both", "video", "practice"), "בחירת סוג השאלות אינה תקינה")
        generate_questions(
            p,
            placement=placement,
            film_id=b.get("filmId"),
            replace=b.get("replace") is True,
        )
    elif op == "lessonSettings":
        stage(p, "script", "character", "takes", "editor", "ready")
        need(p.get("template") != "media", "הגדרות תבנית זמינות בפרויקטי לומדה")
        if "settings" in b:
            p["lessonSettings"] = validate_lesson_settings(
                b["settings"], p.get("lessonSettings")
            )
        if "template" in b:
            templates = {t[0]: t for t in TEMPLATES}
            tpl = b["template"]
            need(tpl in templates, "תבנית לא מוכרת")
            act = templates[tpl][2] if tpl != "custom" else b.get("activity", p["activity"])
            need(
                act in {x[2] for x in TEMPLATES if x[0] != "custom"},
                "יש לבחור פעילות ללומדה",
            )
            p["template"] = tpl
            p["activity"] = act
        elif "activity" in b:
            act = b["activity"]
            need(
                act in {x[2] for x in TEMPLATES if x[0] != "custom"},
                "יש לבחור פעילות ללומדה",
            )
            p["activity"] = act
    elif op == "preflight":
        stage(p, "editor", "ready")
        need(
            all(f["output"] and "draftClips" not in f for f in p["films"])
            and selected(p)
            and all(s["chosen"] and s["approved"] for s in selected(p)),
            "יש להשלים הפקה ואישור לפני הבדיקה",
        )
        p["stage"] = "ready"
    else:
        raise Rule("פעולה לא מוכרת")
    return None
