# ממשק היישום

כתובת ברירת המחדל היא `http://127.0.0.1:8765`. בקשות POST משתמשות ב־JSON באותו origin, פרט לייבוא קובצי מדיה שנשלחים כגוף בינארי. בהצלחה מתקבל 200. שגיאת קלט, שלב או אישור מחזירה 400, חוסר הרשאה 403, משאב שאינו גלוי בארגון 404, ותחרות על גרסה 409. תשובת שגיאה היא אובייקט עם שדה `error` בעברית. אין מסלול לפרסום חיצוני.

| פעולה | נתיב | נתונים או תוצאה |
|---|---|---|
| קריאת סביבת עבודה | GET /api/state | קטלוג תבניות וסגנונות, needsSetup, משתמש וארגון, פרויקטים, resume, מודלים וקול קריינות |
| רישום ארגון ומנהל | POST /api/register | name, login, password, accent כ־hex, logo מסוג data URI אופציונלי; מתקבל cookie |
| התחברות / יציאה | POST /api/login או /api/logout | login ו־password בכניסה; אובייקט ריק ביציאה |
| עדכון מיתוג | POST /api/brand | מנהל בלבד; name, logo, accent. הגוון לטקסט נגזר מניגודיות |
| צירוף מדריך | POST /api/team | מנהל בלבד; login, password. הארגון נקבע מה־session |
| חילוץ טקסט | POST /api/import | name ו־data ב־Base64. PDF עם טקסט או TXT, עד 4 MiB; החזרה text ו־name |
| יצירת לומדה | POST /api/projects | template, title, style אופציונלי, ובמסלול custom גם activity |
| קריאה | GET /api/project/{id} | מסמך עבודה, מונה rev, טייקים, סרטונים ומטא־נתוני גרסאות קודמות |
| עריכה | POST /api/project/{id} | action, rev ושדות הפעולה; מחזיר מסמך מעודכן או תוצאת השוואה |
| מדיה | GET /media/{id}/{file} | MP4/MOV/MP3 ותמונות כרזה מאומתים לפי ארגון ופרויקט. טווחי bytes בווידאו; ‎?download=1 להורדה |
| לומד | GET /lesson/{id}/preview | תצוגה מקדימה. ‎?version=N פותח גרסה שמורה |
| מהדורה מקומית מאושרת | GET /lesson/{id}/active | העותק שקיבל אישור מהדורה מפורש |
| ייצוא | GET /lesson/{id}/html או /scorm | אחרי preflight; קובץ HTML מלא או ZIP במהדורת SCORM 2004 4th Edition |

## פעולות בפרויקט

- `source` מקבלת text ו־name ומייצרת הצעת סצנות. עד 40 סצנות, 2,000 תווים לסצנה ו־48,000 תווים למקור.
- `scene` מקבלת id, script, selected, approved, override. אישור נוסח שאינו תואם למקור דורש override. ‏`approve` מאפשר מעבר רק כשיש סצנות נבחרות וכולן מאושרות.
- `generate` מקבלת character, תמונת reference מקומית לפי צורך ו־models לפי מזהי הסצנות. ההפקה משתמשת בתדריך הטייק שאושר. במצב חי נדרשים אישור שליחה מפורש ובחירת מודל תואם לייחוס. החזרה מיידית במצב rendering. יש לקרוא את הפרויקט עד שהמצב מתקדם. ‏`regenerate` מקבלת id של סצנה יחידה. ‏`choose` מקבלת id ו־take.
- `briefs` מחזירה את תדריכי הטייקים לבחינה לפני הפקה. הסגנון שנבחר לפרויקט וההתאמות נשמרים לצד הטייקים.
- `assemble` דורשת טייק נבחר בכל הסצנות המשתתפות. `draft` ו־`film` מקבלות מזהה סרטון ומערך מקטעים. כל מקטע כולל id, sourceId, start/end, audioStart/audioEnd, gain, muted, linked, caption ו־element. אפשר לבחור מקור שמע חלופי באמצעות audioSourceId. draft שומרת טיוטה. film מפיקה אותה לקובצי הפצה.
- `renarrate` מקבלת מזהה סצנה ו־consent במצב חי ומפיקה קריינות חדשה עם בחירת הקול של הארגון.
- `comment` מקבלת id של סרטון, time בשניות ו־text. ‏`uncomment` מקבלת id ו־note. ‏`preflight` בודקת קיום מדיה, חיבור סצנות, נגישות שלבי הפעילות ומסלול לסיום. ‏`freeze` מאשרת מקומית את המהדורה שבדיקתה עברה.
- `compare` מקבלת source ומחזירה diff עם מפתח מקומי לשינוי, סוג, מזהה סצנה וטקסט קודם וחדש. ‏`version` מקבלת source, name ו־picks. כל מפתח מצביע לרכיבים מבין script, caption, knowledge ו־visual. בחירה ריקה משאירה את הגרסה הנוכחית. בחירה מפורשת פותחת טיוטה נוספת להמשך הזרימה.

## סביבת עבודה, ספקים וייבוא מדיה

| פעולה | נתיב | נתונים |
|---|---|---|
| מיקום אחרון למשתמש | POST /api/resume | project ו־film אופציונלי השייכים לארגון המחובר |
| קטלוג הפקה | GET /api/models?type=video או type=speech | models ו־source. לפרטי קול אפשר להוסיף model |
| בחירת קריינות | POST /api/speech | model ו־voice למנהל הארגון |
| פתיחת קובץ עצמאי | POST /api/editor/new?name=… | גוף בינארי מסוג application/octet-stream. נוצר פרויקט לאחר קליטה תקינה |
| הוספת קובץ לסרטון | POST /api/editor/{project}/{film}/upload?rev=…&name=… | גוף בינארי עד 128 מ״ב. נדרש שם מקודד לכתובת. replaceSound עם מזהה מקטע מחליף את ערוץ השמע שלו |
| צפייה בטיוטה | POST /api/editor/{project}/{film}/preview?rev=… | גוף JSON ריק. התוצאה כוללת שם MP4 מקומי ומשכי מקטעים |

## ייצוא ונגן

MP4 משתמש ב־H.264 ו־AAC, MOV נכתב במכל QuickTime עם אותם ערוצים ו־MP3 הוא קובץ שמע מקודד נפרד. אין תלות בסיומת לשם המרת קובץ. דוגמת SCORM כוללת imsmanifest.xml בשורש, סכימות מקומיות, שני סרטונים ונקודת כניסה index.html עם SCO יחיד. הנגן פונה ל־API_1484_11, מאתחל session, שומר מיקום ו־suspend_data, משלים עם completed/passed ו־score, מבצע Commit וסוגר ב־Terminate. התרגילים מבוססי תיקון עד השלמה. ציון 100 מעיד שהלומד הגיע לסיום לאחר עמידה בתנאי הפעילות.

