"""Versioned directing rules shared by the storyboard, video provider and compositor."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Style:
    name: str
    purpose: str
    shots: tuple  # Three (Hebrew label, provider direction) pairs in story order.
    direction: str
    continuity: tuple[str, str]
    rhythm: tuple[str, str]
    light: tuple[str, str]
    tint: str
    camera: str
    caption: str


VERSION = 1
STYLES = {
    "report": Style(
        "תיעוד שטח", "לתעד מה נצפה, מה נעשה ואיזו תוצאה אפשר לאמת.",
        (("מבט התמצאות", "Establish the space and the observable starting condition."),
         ("פרט ראייתי", "Isolate the detail that documents the action, in context."),
         ("הוכחת תוצאה", "Return to the same angle to record the visible outcome.")),
        "צילום תצפיתי בגובה העין. הפריט המתועד נמצא במרכז.",
        ("שומרים על מיקום החפצים והסימנים בין התצפיות.", "Keep object positions, marks and orientation consistent between observations."),
        ("מתעכבים על הראיה בסוף השוט.", "Observe before moving in. Hold the evidence in view at the end."),
        ("אור יום רך וצבע נאמן לחומר.", "Neutral daylight with soft shadows and faithful material colours."),
        "#81949d", "push", "bar"),
    "catalog": Style(
        "סדרת פרקים", "לתת לכל פרק פתיחה מזוהה ותמונה שמסבירה את נושאו.",
        (("פתיחת פרק", "Open on one defining object with generous negative space."),
         ("כניסה לנושא", "Move from the object to a medium view of its use."),
         ("תמונת שער", "Settle on a composed image that reads as a chapter poster.")),
        "פריים רחב עם נושא יחיד ומקום קבוע לשם הפרק.",
        ("גובה המצלמה וכיוון האור קבועים בפתיחת כל פרק.", "Repeat the lens height, side lighting and subject scale at chapter openings."),
        ("נותנים לתמונת הפתיחה להיקלט לפני הפעולה.", "Give the opening image time to register, then reveal a single action."),
        ("אור שפה חם, צללים עמוקים ונגיעות ענבר.", "Warm edge light, deep shadows and restrained amber highlights."),
        "#be8756", "slide", "line"),
    "branch": Style(
        "נקודת החלטה", "להציג דילמה ולהשאיר ללומד זמן לבחור דרך פעולה.",
        (("הצגת המצב", "Establish the situation from the learner's point of view."),
         ("חלופות בפריים", "Frame the relevant alternatives fairly within one neutral view."),
         ("רגע הבחירה", "Hold just before the decision without revealing its outcome.")),
        "מבט מנקודת הלומד. החלופות מקבלות משקל חזותי דומה.",
        ("כיוון ההתרחשות נשמר ושתי האפשרויות נשארות באותו מיקוד.", "Maintain the same screen direction. Never signal a correct choice with colour or focus."),
        ("משתהים לפני ההחלטה ומשאירים אותה פתוחה.", "Approach the decision slowly. Pause on the unresolved situation."),
        ("אור שווה על האפשרויות המוצגות.", "Balanced, neutral key light on all visible alternatives."),
        "#9a8bba", "push", "box"),
    "process": Style(
        "שלב אחר שלב", "להראות במפורש את מצב ההתחלה ואת נקודת הסיום של כל שלב.",
        (("מצב התחלתי", "Frame the tools and starting state from directly above."),
         ("ביצוע השלב", "Show one complete instructed movement with the contact point in view."),
         ("בדיקת סיום", "Hold the result from the original overhead axis for comparison.")),
        "מצלמה עילית יציבה. כל אזור הפעולה נשאר גלוי.",
        ("שומרים על סדר הכלים, כיוון הידיים וקנה המידה.", "Keep tool order, work surface, hand orientation and scale stable."),
        ("מדגימים פעולה רצופה, עם עצירה לפניה ואחריה.", "One uninterrupted action per shot, with a still frame before and after."),
        ("אור עילי מפוזר וחשיפה אחידה.", "Diffuse overhead light, even exposure and clear separation of edges."),
        "#86a9ba", "locked", "bar"),
    "welcome": Style(
        "סיור מודרך", "ליצור היכרות עם המנחה, הסביבה והמשימה הראשונה.",
        (("מפגש עם המנחה", "Begin with a welcoming eye-level medium shot of the guide."),
         ("היכרות עם העמדה", "Follow the guide's gesture to one relevant workspace detail."),
         ("הזמנה להתנסות", "Return to the guide and leave the task area open in the frame.")),
        "מבט בגובה המנחה עם מרווח לכיוון המחווה.",
        ("לבוש המנחה, מסלול התנועה וכיוון האור קבועים.", "Preserve guide appearance, wardrobe, route through the room and light direction."),
        ("נותנים לכל מחווה להסתיים לפני העברת המבט.", "Allow a full beat for each gesture before shifting attention."),
        ("אור חלון רך, גוני עור חמימים ורקע עדין.", "Soft window light with warm skin tones and a low-contrast background."),
        "#dbb28d", "slide", "box"),
    "dialog": Style(
        "שיחה מצולמת", "להבחין בין הדוברים ולהציג את רגע ההקשבה והתגובה.",
        (("ביסוס קו המבט", "Establish the exchange and the participants' eyeline, without lip sync."),
         ("תגובה והקשבה", "Use an over-the-shoulder reaction shot on the listening side."),
         ("השהיה לתגובה", "Hold the listening reaction, leaving room for the learner's response.")),
        "שוט נגדי בגובה העיניים. שומרים על צד קבוע לכל דובר.",
        ("המצלמה נשארת באותו צד של ציר השיחה וגובה המבטים תואם.", "Observe the 180-degree line and match gaze height and wardrobe in reverse angles."),
        ("משאירים רגע להקשבה לפני התגובה.", "One conversational beat, then a silent reaction hold. Avoid visible speech."),
        ("תאורת פנים רכה ועקבית בשני הכיוונים.", "Soft portrait lighting at matching exposure on both sides of the exchange."),
        "#bf8d8a", "reverse", "box"),
    "demo": Style(
        "הדגמת תקריב", "לקרב את הצופה לנקודת המגע כדי שיוכל לחקות את התנועה.",
        (("ידיים וכלי", "Show the hands and tool from a three-quarter view of the work surface."),
         ("תקריב מגע", "Push close to the exact contact point during the approved action."),
         ("בדיקת התוצאה", "Reveal the worked detail and hold it at a comparable scale.")),
        "תקריב אלכסוני של נקודת המגע. אזור הידיים נשאר חד.",
        ("עוקבים אחר אותה יד ובאותו צד של משטח העבודה.", "Track the same working hand and keep tools on the same side of frame."),
        ("מציגים את התנועה בזמן אמת ומתעכבים על השינוי בחומר.", "Show the movement in real time, then hold on the material change."),
        ("אור צדי חושף מרקם ומפחית השתקפויות.", "Side light grazes the surface to reveal texture without specular glare."),
        "#c89f78", "detail", "line"),
    "spot": Style(
        "התבוננות והשוואה", "לאפשר זיהוי הבדל בעזרת נקודת מבט עקבית.",
        (("פריים להשוואה", "Establish a neutral reference frame with the whole area visible."),
         ("בחינת הפרטים", "Repeat the composition for inspection, allowing all details equal weight."),
         ("זמן להתבוננות", "Hold the comparison frame. Do not highlight or invent a mistake.")),
        "שני מבטים באותה זווית ובאותו קנה מידה, ללא סימון התשובה.",
        ("שומרים על מסגור, מיקומים, חשיפה ומיקוד זהים להשוואה.", "Match framing, object positions, exposure and focus across comparison shots."),
        ("משאירים זמן לבדיקה בפריים יציב לפני החיתוך.", "Give the viewer a stable inspection interval before a clean cut."),
        ("אור רחב ואחיד בכל אזורי ההשוואה.", "Broad even light with no spotlight on the answer."),
        "#8ea891", "locked", "line"),
    "micro": Style(
        "רעיון בפריים", "לזקק רעיון אחד לתמונה שניתן לזהות גם במסך קטן.",
        (("מוקד יחיד", "Start on a single recognisable subject against an uncluttered field."),
         ("מחווה אחת", "Illustrate exactly one approved idea with a single isolated gesture."),
         ("תמונת זיכרון", "Finish on a simple silhouette that can be recalled at small size.")),
        "נושא מרכזי אחד ושטח נקי מסביבו. המחווה קצרה וברורה.",
        ("שומרים על גודל הנושא ועל גוון הרקע לאורך הרצף.", "Repeat subject scale and background tone. Remove unrelated visual activity."),
        ("נכנסים מיד לפעולה אחת ומסיימים בתמונת זיכרון ברורה.", "Start immediately, show one beat and leave one clear image."),
        ("הפרדה ברורה מהרקע ואור סביבתי בגוון ירקרק.", "High separation between subject and background, soft teal-tinted ambience."),
        "#77a7a2", "detail", "box"),
    "exam": Style(
        "תצפית להערכה", "להציג את תנאי המשימה באופן שווה ולאפשר הערכה הוגנת.",
        (("תנאי המשימה", "Establish the full assessment area, clearly and impartially."),
         ("תצפית בביצוע", "Record the visible action in one continuous, neutral shot."),
         ("עצירה להערכה", "Hold the end state without revealing an answer or feedback.")),
        "פריים יציב בגובה העין, ללא רמזים חזותיים לפתרון.",
        ("מרחקי הצילום והמסגור נשמרים בין ניסיונות.", "Preserve distances and framing across attempts. Avoid evaluative signals."),
        ("משך תצפית עקבי והפרדה ברורה בין ניסיונות.", "Use measured, consistent timing and clean boundaries between attempts."),
        ("תאורת סטודיו ניטרלית ופרטים גלויים בכל התמונה.", "Neutral studio light with even detail across the frame."),
        "#7f8d9f", "locked", "bar"),
}

CAPTIONS = {"bar": "פס תחתון עם סמן מותג", "box": "כתובית בתוך מסגרת", "line": "שורות כתובית על רקע כהה"}
CAMERAS = {
    "push": ("התקרבות עדינה", "slow optical push-in", .00075),
    "slide": ("תנועה אופקית", "gentle lateral slide at constant height", 0),
    "detail": ("התקרבות לפרט", "deliberate close-in on the point of action", .00125),
    "reverse": ("זווית נגדית", "fixed reverse angle with matched eyelines", 0),
    "locked": ("מצלמה קבועה", "locked-off, stable camera", 0),
}
CONTEXTS = {"maya": "botanical studio", "noam": "design workbench", "tal": "printmaking workshop",
            "upload": "the selected reference environment"}


def default(template, activity=None):
    if template in STYLES:
        return template
    return {"steps": "process", "check": "welcome", "choice": "spot",
            "flip": "micro", "quiz": "exam"}.get(activity, activity if activity in STYLES else "report")


def catalog():
    return [dict(id=key, name=s.name, purpose=s.purpose, shots=[x[0] for x in s.shots],
                 direction=s.direction, camera=CAMERAS[s.camera][0], caption=CAPTIONS[s.caption],
                 continuity=s.continuity[0], rhythm=s.rhythm[0], light=s.light[0], version=VERSION) for key, s in STYLES.items()]


def take_brief(project, scene, variant):
    style_id = project.get("style") or default(project.get("template"), project.get("activity"))
    style = STYLES[style_id]
    rows = [s["id"] for s in project["scenes"] if s.get("selected")]
    position = rows.index(scene["id"])
    # One-scene lessons lead with the action. Longer stories establish and finish separately.
    beat = 1 if len(rows) == 1 else (0 if position == 0 else 2 if position == len(rows)-1 else 1)
    label, instruction = style.shots[beat]
    alternate = variant % 3
    coverage = ("Show the subject in its immediate surroundings.",
                "Tighten the frame on the visible action while preserving its full path.",
                "Use an insert of the relevant detail from the same side of the axis.")[alternate]
    camera_label, camera, speed = CAMERAS[style.camera]
    subject = scene.get("visualPrompt") or scene["script"]
    setup = CONTEXTS.get(project.get("character"), "studio")
    prompt = (f"Approved visual subject: {subject}\nSetting: {setup}.\n"
              f"Shot: {instruction} {coverage}\nCamera: {camera}. Lighting: {style.light[1]}\n"
              f"Timing: {style.rhythm[1]}\nContinuity: {style.continuity[1]}\n"
              "Frame for 16:9. Keep the lower fifth clear for subtitles added in editing. "
              "Use only the approved action. No baked-in text, logos, speech, music or captions.")
    crop = ((.4,.42), (.56,.52), (.5,.62))[beat]
    if style.camera == "reverse":
        crop = ((.29,.38), (.71,.38))[alternate % 2]
    elif style.camera in ("detail", "locked"):
        crop = (crop[0], min(.78, crop[1] + .13))
    return dict(style=style_id, version=VERSION, name=style.name, shot=label,
                camera=camera_label, motion=style.camera, crop=crop, zoom=speed, tint=style.tint,
                caption=style.caption, coverage=alternate,
                prompt=scene.get("promptOverrides", {}).get(str(alternate), prompt),
                defaultPrompt=prompt)
