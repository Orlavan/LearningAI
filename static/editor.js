"use strict";

// A film owns its edit list. Media files are immutable and all times are source seconds.
const cutRoom = (() => {
  let state = null;
  const copy = (value) => structuredClone(value);
  const round = (value) => Math.round(value * 1000) / 1000;
  const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
  const length = (clip) => Math.max(1, Math.floor((clip.end - clip.start) * 24 + 0.5)) / 24;
  const minClip = 0.1;
  const total = () => round(state.clips.reduce((sum, clip) => sum + length(clip), 0));
  const current = () => state.clips.find((clip) => clip.id === state.selected);
  const accepted = ".mp4,.mov,.webm,.mp3,.m4a,.wav";
  const icon = (name) => (window.OrOnIcons && window.OrOnIcons[name]) || "";
  const LETTERS = ["א", "ב", "ג", "ד"];
  const KIND_LABELS = { mcq: "בחירה מרובה", boolean: "נכון / לא נכון", open: "שאלה פתוחה" };
  const THEME_CARDS = [
    ["cinematic", "גלאס 2027", "זכוכית חלבית כהה, הילה מרחבית וניגודיות גבוהה", "#070b18", "#1e2747"],
    ["editorial", "זכוכית בהירה", "משטחי זכוכית חלביים בהירים וטיפוגרפיה חדה", "#eef2ff", "#ffffff"],
    ["corporate", "ארגוני נייבי", "זכוכית נייבי עמוקה ומבנה הסמכה מדויק", "#081426", "#162d4f"],
  ];

  const time = (value) => {
    const ticks = Math.round(Math.max(0, value || 0) * 100);
    return (
      Math.floor(ticks / 6000) +
      ":" +
      String(Math.floor(ticks / 100) % 60).padStart(2, "0") +
      "." +
      String(ticks % 100).padStart(2, "0")
    );
  };
  const shortTime = (value) => {
    const secs = Math.max(0, Math.round(value || 0));
    return Math.floor(secs / 60) + ":" + String(secs % 60).padStart(2, "0");
  };

  function source(id) {
    const asset = P.assets?.find((item) => item.id === id);
    if (asset) return asset;
    const scene = P.scenes.find((item) => item.id === id);
    if (!scene) return {};
    const take = scene.takes.find((item) => item.id === scene.chosen);
    return { name: scene.script, kind: "video", ...take, ...scene.editorSource };
  }
  function span(id, audio = false) {
    const info = source(id);
    const ranges = [...state.clips, ...state.film.clips].filter(
      (c) => (audio ? c.audioSourceId || c.sourceId : c.sourceId) === id,
    );
    return Math.max(info.duration || 0, ...ranges.map((c) => (audio ? c.audioEnd : c.end)));
  }
  function status(message) {
    const output = $("#editStatus");
    if (output) output.textContent = message;
  }
  function leave() {
    if (state) clearTimeout(state.timer);
    state = null;
  }
  function open(film) {
    const clips = film.draftClips ?? film.clips;
    if (state?.project !== P.id || state.film.id !== film.id) {
      leave();
      state = {
        project: P.id,
        film,
        clips: copy(clips),
        selected: clips[0]?.id,
        time: 0,
        undo: [],
        redo: [],
        dirty: false,
        saving: null,
        timer: 0,
        preview: null,
        rev: P.rev,
        blocked: false,
        generating: null,
        qFilter: "all",
        previewQuestionId: null,
      };
    } else {
      state.film = film;
      if (!state.dirty && !state.saving) {
        state.clips = copy(clips);
        state.rev = P.rev;
      }
    }
    if (!current()) state.selected = state.clips[0]?.id;
    state.time = clamp(state.time, 0, total());
  }
  function snapshot() {
    return { clips: copy(state.clips), selected: state.selected, time: state.time };
  }
  function checkpoint() {
    state.undo.push(snapshot());
    if (state.undo.length > 60) state.undo.shift();
    state.redo = [];
  }
  async function flush() {
    const editing = state;
    if (!editing) return;
    clearTimeout(editing.timer);
    if (editing.blocked) throw Error("נמצאו שינויים בחלון אחר. יש לרענן את העריכה.");
    if (editing.saving) {
      await editing.saving;
      return flush();
    }
    if (!editing.dirty) return;
    const payload = JSON.stringify(editing.clips);
    editing.saving = (async () => {
      const body = {
        action: "draft",
        id: editing.film.id,
        rev: editing.rev,
        clips: JSON.parse(payload),
      };
      const doc = await api("project/" + editing.project, body);
      editing.rev = doc.rev;
      editing.film = doc.films.find((f) => f.id === editing.film.id);
      if (JSON.stringify(editing.clips) === payload) {
        editing.dirty = false;
        editing.clips = copy(editing.film.draftClips ?? editing.film.clips);
      }
      if (state === editing && P?.id === editing.project) P = doc;
    })();
    try {
      await editing.saving;
    } catch (e) {
      if (e.message.includes("חלון אחר")) editing.blocked = true;
      status(e.message);
      const refresh = $("#editReload");
      if (refresh) refresh.hidden = !editing.blocked;
      throw e;
    } finally {
      editing.saving = null;
    }
    if (state === editing) {
      status(editing.dirty ? "שומר טיוטה…" : "הטיוטה נשמרה");
      if (editing.dirty) return flush();
    }
  }
  function changed(redraw = true) {
    state.dirty = true;
    state.preview = null;
    state.time = clamp(state.time, 0, total());
    $("#monitor")?.pause();
    clearTimeout(state.timer);
    state.timer = setTimeout(() => flush().catch(error), 260);
    if (redraw) draw();
    else {
      const deliver = $(".edit-deliver");
      if (deliver) deliver.outerHTML = delivery();
      const downloads = $("#editDownloads");
      if (downloads) downloads.hidden = true;
      const monitor = $("#monitor");
      if (monitor) monitor.controls = false;
      const stage = $(".edit-stage");
      if (stage && !stage.querySelector(".preview-prompt")) {
        stage.insertAdjacentHTML(
          "beforeend",
          `<div class="preview-prompt">${editButton("preview", `${icon("play")} תצוגה מקדימה של העריכה`)}</div>`,
        );
      }
      status("שומר טיוטה…");
    }
  }
  function firstTime(id) {
    let start = 0;
    for (const c of state.clips) {
      if (c.id === id) return start;
      start += length(c);
    }
    return start;
  }
  function clipAt(t) {
    let elapsed = 0;
    for (const c of state.clips) {
      const d = length(c);
      if (t <= elapsed + d + 0.001) return c;
      elapsed += d;
    }
    return state.clips[0] || null;
  }
  function waves(clip) {
    const audio = source(clip.audioSourceId || clip.sourceId);
    const peaks = audio.waveform || [];
    if (!peaks.length) return '<span class="sound-line"></span>';
    const duration = audio.duration || clip.audioEnd;
    const bars = Array.from({ length: 36 }, (_, i) => {
      const pos = clip.audioStart + (i / 36) * length(clip);
      const peak =
        pos < clip.audioEnd
          ? peaks[Math.min(peaks.length - 1, Math.floor((pos / duration) * peaks.length))]
          : 0;
      return (
        '<i style="height:' +
        (4 + 96 * Math.min(1, (peak || 0) * clip.gain * (clip.muted ? 0 : 1))) +
        '%"></i>'
      );
    });
    return '<span class="wave-bars" aria-hidden="true">' + bars.join("") + "</span>";
  }
  const editButton = (action, label, attrs = "") =>
    `<button type="button" data-edit="${action}" ${attrs}>${label}</button>`;

  function questions() {
    return Array.isArray(P?.questions) ? P.questions : [];
  }
  function filmQuestions() {
    return questions()
      .filter((q) => q.placement === "video" && (!q.filmId || q.filmId === state.film.id))
      .sort((a, b) => (a.time || 0) - (b.time || 0));
  }

  function lane(type, label) {
    return `<div class="track-name">${label}</div><div class="cut-track ${type}">${state.clips
      .map((c, index) => {
        const active = c.id === state.selected;
        const src = source(c.sourceId);
        const dur = length(c);
        const handles =
          type === "picture" && active
            ? '<i class="cut-grip" data-edge="start" title="חיתוך התחלה"></i><i class="cut-grip" data-edge="end" title="חיתוך סוף"></i>'
            : "";
        const text =
          type === "audio"
            ? waves(c)
            : type === "subtitles"
              ? esc(c.caption || "—")
              : `<b class="seg-num">${index + 1}</b> ${esc(src.name || "מקטע " + (index + 1))} <em class="seg-dur">${dur.toFixed(1)}s</em>`;
        return `<button type="button" class="edit-segment ${active ? "active" : ""} ${c.muted && type === "audio" ? "seg-muted" : ""}" aria-pressed="${active}" aria-label="${label} · מקטע ${index + 1}" data-segment="${esc(c.id)}" style="flex-grow:${dur}">${handles}<span>${text}</span></button>`;
      })
      .join("")}</div>`;
  }

  function checkpointLane() {
    if (P.template === "media") return "";
    const qs = filmQuestions();
    const dur = total() || 1;
    const markers = qs
      .map((q, i) => {
        const pct = clamp(((q.time || 0) / dur) * 100, 2, 98);
        const active = state.previewQuestionId === q.id;
        return `<button type="button" class="q-pin ${active ? "active" : ""}" data-edit="jumpQuestion" data-qid="${esc(q.id)}" style="left:${pct}%" title="${esc(q.prompt)} (${shortTime(q.time)})"><span class="q-dot">?</span><small>${i + 1}</small></button>`;
      })
      .join("");
    return `<div class="track-name track-name-qa">שאלות הבנה</div><div class="cut-track checkpoints">${
      qs.length
        ? markers
        : `<button type="button" class="track-empty-cta" data-edit="addVideoQuestion">${icon("plus")} הוסיפו עצירת הבנה על ציר הווידאו בזמן הסמן</button>`
    }</div>`;
  }

  function stageQuestionOverlay() {
    if (!state.previewQuestionId) return "";
    const q = questions().find((item) => item.id === state.previewQuestionId);
    if (!q) return "";
    return `<div class="stage-q-preview" role="region" aria-label="תצוגה מקדימה של שאלת הבנה">
      <div class="stage-q-card">
        <div class="row between"><span class="badge badge-ok">${icon("quiz")} עצירת הבנה · ${shortTime(q.time || 0)}</span>${editButton("closeQPreview", "×", 'class="quiet icon-close" aria-label="סגירת תצוגה מקדימה"')}</div>
        <h4>${esc(q.prompt)}</h4>
        ${
          q.kind === "open"
            ? `<div class="stage-q-open">תיבת תגובה פתוחה ללומד + השוואה לתשובת מודל</div>`
            : `<div class="stage-q-opts">${(q.options || [])
                .map(
                  (opt, i) =>
                    `<div class="stage-q-opt ${i === q.correctIndex ? "correct" : ""}"><b>${LETTERS[i] || i + 1}</b><span>${esc(opt)}</span>${i === q.correctIndex ? icon("check") : ""}</div>`,
                )
                .join("")}</div>`
        }
        ${q.explanation ? `<p class="stage-q-exp">${esc(q.explanation)}</p>` : ""}
        <div class="row">${editButton("editQuestion", `${icon("edit")} עריכת שאלה`, `class="sm primary" data-qid="${esc(q.id)}"`)}${editButton("closeQPreview", "סגירת תצוגה", 'class="sm quiet"')}</div>
      </div>
    </div>`;
  }

  function inspector() {
    const c = current();
    if (!c)
      return `<aside class="edit-inspector empty-inspector"><p class="dim">בחרו מקטע בציר הזמן כדי לערוך תזמון, כתוביות ושמע.</p></aside>`;
    const src = source(c.sourceId);
    const scene = P.scenes.find((s) => s.id === c.sourceId);
    const defaultVoice = !c.audioSourceId || source(c.audioSourceId).legacyTrack;
    const audioSources = [
      ...(P.assets || []),
      ...P.scenes
        .filter((s) => s.editorSource)
        .map((s) => ({ ...s.editorSource, id: s.id, name: s.script })),
    ].filter((a) => a.hasAudio !== false && a.id !== c.sourceId);
    const ranges = (cls, title, value, max) =>
      `<label>${title}<input type="number" class="${cls}" data-field="${cls}" min="0" max="${max}" step=".001" value="${value}" dir="ltr"></label>`;
    return `<aside class="edit-inspector" data-clip="${esc(c.id)}">
      <header>
        <div><h3>${icon("sliders")} עריכת המקטע</h3><small>${esc(src.name || "")}</small></div>
        <span class="badge">${icon("clock")} ${length(c).toFixed(2)}s</span>
      </header>
      <div class="insp-group">
        <div class="insp-label">חיתוך ותזמון</div>
        <div class="edit-fields">
          ${ranges("start", "כניסה (ש׳)", c.start, span(c.sourceId))}
          ${ranges("end", "יציאה (ש׳)", c.end, span(c.sourceId))}
        </div>
      </div>
      <div class="insp-group">
        <div class="insp-label">כתוביות וכותרות על הווידאו</div>
        <div class="edit-text">
          <label>כתוביות בתחתית הסרטון<input class="caption" data-field="caption" maxlength="2000" value="${esc(c.caption)}" placeholder="הטקסט שיופיע ככתובית…"></label>
          <label>תגית מודגשת על המסך<input class="element" data-field="element" maxlength="80" value="${esc(c.element)}" placeholder="למשל, שלב 1 · דגש בטיחות"></label>
        </div>
      </div>
      <div class="insp-group">
        <div class="insp-label">שמע וקריינות</div>
        <div class="edit-fields">
          <label class="edit-check"><input type="checkbox" data-field="linked" ${c.linked ? "checked" : ""}>חיבור שמע לתמונה</label>
          <label class="edit-check"><input type="checkbox" data-field="muted" ${c.muted ? "checked" : ""}>השתקה</label>
        </div>
        <div class="edit-fields gain-row">
          <label class="gain-label"><span>עוצמה</span><output id="gainValue">${Math.round(c.gain * 100)}%</output><input type="range" dir="ltr" min="0" max="2" step=".01" data-field="gain" value="${c.gain}"></label>
        </div>
        <div class="row sound-actions">
          ${editButton("replaceSound", `${icon("mic")} החלפת שמע מקובץ`, 'class="sm"')}
          ${scene && defaultVoice && S.mode === "live" ? editButton("newVoice", "הפקת קריינות מחדש", 'class="sm quiet"') : ""}
        </div>
        ${
          !c.linked
            ? `<div class="edit-fields audio-settings"><label>מקור השמע<select data-field="audioSourceId"><option value="${esc(c.sourceId)}">שמע מקורי</option>${audioSources
                .map(
                  (a) =>
                    `<option value="${esc(a.id)}" ${c.audioSourceId === a.id ? "selected" : ""}>${esc(a.name)}</option>`,
                )
                .join("")}</select></label>${ranges(
                "audioStart",
                "כניסת שמע",
                c.audioStart,
                span(c.audioSourceId || c.sourceId, true),
              )}${ranges(
                "audioEnd",
                "יציאת שמע",
                c.audioEnd,
                span(c.audioSourceId || c.sourceId, true),
              )}</div>`
            : ""
        }
      </div>
    </aside>`;
  }

  function qaStudio() {
    if (P.template === "media") return "";
    const allQs = questions();
    const videoQs = allQs.filter((q) => q.placement === "video");
    const practiceQs = allQs.filter((q) => q.placement === "practice");
    const filtered = allQs.filter(
      (q) => state.qFilter === "all" || q.placement === state.qFilter,
    );
    const filmName = (fid) => P.films.find((f) => f.id === fid)?.name || "סרטון ההדרכה";
    const cards = filtered.length
      ? `<div class="qa-list">${filtered
          .map((q) => {
            const isVideo = q.placement === "video";
            return `<article class="qa-card ${isVideo ? "qa-video" : "qa-practice"}">
              <div class="qa-card-head">
                <div class="row">
                  ${
                    isVideo
                      ? editButton(
                          "jumpQuestion",
                          `${icon("clock")} ${shortTime(q.time || 0)} · בתוך ${esc(filmName(q.filmId))}`,
                          `class="sm qa-time-chip" data-qid="${esc(q.id)}"`,
                        )
                      : `<span class="badge">${icon("award")} שלב התרגול</span>`
                  }
                  <span class="badge">${esc(KIND_LABELS[q.kind] || q.kind)}</span>
                </div>
                <div class="row">
                  ${isVideo ? editButton("previewQuestion", `${icon("eye")} תצוגה`, `class="sm quiet" data-qid="${esc(q.id)}"`) : ""}
                  ${editButton("editQuestion", `${icon("edit")} עריכה`, `class="sm quiet" data-qid="${esc(q.id)}"`)}
                  ${editButton("deleteQuestion", icon("trash"), `class="sm quiet icon-btn" data-qid="${esc(q.id)}" aria-label="מחיקת שאלה" title="מחיקת שאלה"`)}
                </div>
              </div>
              <h4 class="qa-prompt">${esc(q.prompt)}</h4>
              ${
                q.kind === "open"
                  ? `<p class="qa-open-note">${icon("doc")} שאלת הבנה פתוחה · ${esc(q.explanation || "השוואה עצמית לתשובת מודל")}</p>`
                  : `<ul class="qa-opts">${(q.options || [])
                      .map(
                        (opt, i) =>
                          `<li class="${i === q.correctIndex ? "is-correct" : ""}"><b>${LETTERS[i] || i + 1}</b><span>${esc(opt)}</span>${i === q.correctIndex ? icon("check") : ""}</li>`,
                      )
                      .join("")}</ul>`
              }
              ${q.explanation && q.kind !== "open" ? `<p class="qa-exp"><b>משוב ללומד:</b> ${esc(q.explanation)}</p>` : ""}
            </article>`;
          })
          .join("")}</div>`
      : `<div class="qa-empty">
          <div class="qa-empty-icon">${icon("quiz")}</div>
          <h4>הוסיפו שאלות ווידאו הבנה ללומדה</h4>
          <p>עצירות הבנה עוצרות את הסרטון ברגע שבחרתם לבדיקת קליטה מיידית, ושאלות התרגול בונות מבדק ידע אינטראקטיבי בסיום הצפייה.</p>
          <div class="row center-row">
            ${editButton("autoQuestions", `${icon("sparkles")} יצירה חכמה של שאלות מהסצנות`, 'class="primary"')}
            ${editButton("addVideoQuestion", `${icon("plus")} עצירת הבנה בזמן הסמן`, 'class="quiet"')}
            ${editButton("addPracticeQuestion", `${icon("plus")} שאלת תרגול חדשה`, 'class="quiet"')}
          </div>
        </div>`;

    return `<section class="qa-studio" id="qaStudio">
      <div class="qa-head">
        <div>
          <h3>${icon("quiz")} שאלות ווידאו הבנה</h3>
          <div class="row qa-counts">
            <span class="badge ${videoQs.length ? "badge-ok" : ""}">${icon("video")} ${videoQs.length} עצירות הבנה בווידאו</span>
            <span class="badge ${practiceQs.length ? "badge-ok" : ""}">${icon("award")} ${practiceQs.length} שאלות תרגול</span>
          </div>
        </div>
        <div class="row">
          ${editButton("autoQuestions", `${icon("sparkles")} יצירה חכמה מהסצנות`, 'class="sm"')}
          ${editButton("addVideoQuestion", `${icon("plus")} עצירת הבנה כאן (${shortTime(state.time)})`, 'class="sm primary"')}
          ${editButton("addPracticeQuestion", `${icon("plus")} שאלת תרגול`, 'class="sm quiet"')}
        </div>
      </div>
      ${
        allQs.length
          ? `<div class="qa-filter-row">
              ${editButton("filterQ", `הכל (${allQs.length})`, `class="filter-chip ${state.qFilter === "all" ? "active" : ""}" data-qf="all"`)}
              ${editButton("filterQ", `בתוך הווידאו (${videoQs.length})`, `class="filter-chip ${state.qFilter === "video" ? "active" : ""}" data-qf="video"`)}
              ${editButton("filterQ", `תרגול ומבחן (${practiceQs.length})`, `class="filter-chip ${state.qFilter === "practice" ? "active" : ""}" data-qf="practice"`)}
            </div>`
          : ""
      }
      ${cards}
    </section>`;
  }

  function lessonDesigner() {
    if (P.template === "media") return "";
    const settings = {
      theme: "cinematic",
      passScore: 70,
      instantFeedback: true,
      allowRewatch: true,
      requireCheckpoints: false,
      ...(P.lessonSettings || {}),
    };
    return `<section class="lesson-design-card">
      <h3>${icon("layers")} תבנית ועיצוב הלומדה</h3>
      <div class="design-grid">
        <div>
          <label for="studioTemplate">תבנית פעילות הלומד</label>
          <select id="studioTemplate" data-lesson-field="template">
            ${S.templates
              .filter(([id]) => id !== "custom")
              .map(
                ([id, name, _, desc]) =>
                  `<option value="${esc(id)}" ${P.template === id ? "selected" : ""}>${esc(name)} — ${esc(desc)}</option>`,
              )
              .join("")}
          </select>
        </div>
        <div>
          <label for="lessonPassScore">ציון מעבר נדרש (%)</label>
          <input id="lessonPassScore" type="number" min="0" max="100" step="5" dir="ltr" data-lesson-field="passScore" value="${settings.passScore}">
        </div>
      </div>
      <div class="theme-picker-label">מראה מסך הלומד</div>
      <div class="theme-cards">
        ${THEME_CARDS.map(
          ([id, name, desc, bg, card]) =>
            `<button type="button" class="theme-card ${settings.theme === id ? "selected" : ""}" data-edit="setTheme" data-theme="${id}">
              <span class="theme-swatch" style="background:${bg}"><i style="background:${card};border-inline-start:3px solid var(--accent)"></i></span>
              <span><b>${esc(name)}</b><small>${esc(desc)}</small></span>
            </button>`,
        ).join("")}
      </div>
      <div class="design-toggles">
        <label class="inline-check"><input type="checkbox" data-lesson-field="instantFeedback" ${settings.instantFeedback ? "checked" : ""}> הצגת הסבר ומשוב מיידי לאחר כל תשובה</label>
        <label class="inline-check"><input type="checkbox" data-lesson-field="allowRewatch" ${settings.allowRewatch ? "checked" : ""}> כפתור "צפייה חוזרת בקטע" בשאלות הבנה</label>
        <label class="inline-check"><input type="checkbox" data-lesson-field="requireCheckpoints" ${settings.requireCheckpoints ? "checked" : ""}> הדגשת השלמת כל עצירות ההבנה בווידאו</label>
      </div>
    </section>`;
  }

  function recordingOnly() {
    return (
      P.template === "media" &&
      state.clips.length > 0 &&
      state.clips.every((c) => source(c.sourceId).kind === "audio")
    );
  }
  function notes(film) {
    return `<details class="edit-notes"><summary>הערות בדיקה לפי זמן (${film.comments.length})</summary><div class="edit-fields"><label>שנייה בסרטון<input id="noteTime" type="number" min="0" step=".01" dir="ltr" value="${round(state.time)}"></label><label>הערת בדיקה<input id="note" maxlength="500" placeholder="הערה לתיקון או בדיקה…"></label></div><div class="actions">${B("שימוש בזמן הנגן", "playhead", "sm")}${B("הוספת הערה", "comment", "sm primary")}</div>${film.comments
      .map(
        (n) =>
          `<div class="listItem"><span>${time(n.time)} · ${esc(n.text)}</span>${B("הסרה", "uncomment", "sm quiet", `data-id="${esc(n.id)}"`)}</div>`,
      )
      .join("")}</details>`;
  }
  function delivery() {
    if (P.template === "media") return "";
    const canDeliver = !state.dirty && !P.films.some((film) => film.draftClips || !film.output);
    const qCount = questions().length;
    const vCount = questions().filter((q) => q.placement === "video").length;
    return `<section class="edit-deliver">
      <h3>${icon("award")} מסירת הלומדה וייצוא</h3>
      <div class="deliver-checklist">
        <span class="badge ${canDeliver ? "badge-ok" : ""}">${icon("check")} ${canDeliver ? "כל הסרטונים מיוצאים ועדכניים" : "יש טיוטת וידאו לייצוא"}</span>
        <span class="badge ${qCount ? "badge-ok" : ""}">${icon("quiz")} ${qCount ? `${qCount} שאלות הבנה (${vCount} בווידאו)` : "תרגול מובנה לפי תבנית"}</span>
        <span class="badge ${P.stage === "ready" ? "badge-ok" : ""}">${icon("eye")} ${P.stage === "ready" ? "מסלול לומד מאומת ✓" : "ממתין לבדיקת מסלולים"}</span>
      </div>
      ${
        canDeliver
          ? `<div class="actions">${link(`${icon("eye")} תצוגת לומד`, "/lesson/" + P.id + "/preview")}${B(`${icon("check")} בדיקת מסלולים וסיומים`, "check", "sm primary")}${
              P.stage === "ready"
                ? B("אישור מהדורה מקומית", "freeze", "sm") +
                  link(`${icon("download")} הורדת HTML`, "/lesson/" + P.id + "/html", true) +
                  link(`${icon("download")} הורדת SCORM`, "/lesson/" + P.id + "/scorm", true)
                : ""
            }</div>`
          : '<p class="dim">כדי למסור את הלומדה, לחצו למעלה על <b>ייצוא העריכה</b> לעדכון קובצי הסרטון.</p>'
      }
    </section>`;
  }

  function body() {
    const film = state.film;
    const clean = !state.dirty && !film.draftClips && film.output;
    const single = state.clips.length === 1 ? current() : null;
    const native =
      single &&
      !single.caption &&
      !single.element &&
      single.start === 0 &&
      Math.abs(single.end - (source(single.sourceId).duration || 0)) < 0.002 &&
      single.linked &&
      !single.muted &&
      single.gain === 1;
    const file =
      state.preview?.mp4 ||
      (clean && film.output.mp4) ||
      (native && source(single.sourceId).file);
    const oldFile = film.output?.mp4;
    const audioOnly = recordingOnly();
    const monitor = file || oldFile;
    const mediaTag = audioOnly ? "audio" : "video";
    const disabled = !state.clips.length ? "disabled" : "";
    const hasChecks = P.template !== "media";
    return `<div class="studio-top-grid">
      <div class="stage-col">
        <div class="edit-stage ${audioOnly ? "audio-only" : ""}">
          ${audioOnly ? `<div class="audio-cover">${state.clips.map((c) => waves(c)).join("")}</div>` : ""}
          ${monitor ? `<${mediaTag} id="monitor" ${audioOnly ? "" : 'class="monitor" playsinline'} preload="metadata" ${file ? "controls" : ""} src="${media(monitor)}"></${mediaTag}>` : ""}
          ${!file ? `<div class="preview-prompt">${state.clips.length ? editButton("preview", `${icon("play")} תצוגה מקדימה של העריכה`) : editButton("import", `${icon("upload")} פתיחת קובץ מדיה`)}</div>` : ""}
          ${stageQuestionOverlay()}
        </div>
        <div class="edit-transport">
          <div class="actions">
            ${editButton("play", "▶ הפעלה", `aria-keyshortcuts="Space" ${disabled}`)}
            ${editButton("stepBack", "-1s", `class="quiet sm" title="אחורה שנייה" ${disabled}`)}
            ${editButton("stepFwd", "+1s", `class="quiet sm" title="קדימה שנייה" ${disabled}`)}
            <b id="timecode" dir="ltr">${time(state.time)}</b><span dir="ltr">/ ${time(total())}</span>
          </div>
          <div class="actions">
            ${hasChecks ? editButton("addVideoQuestion", `${icon("quiz")} ＋ שאלת הבנה כאן`, 'class="sm qa-quick-btn"') : ""}
            <div class="actions" id="editDownloads" ${clean ? "" : "hidden"}>${
              clean
                ? (audioOnly ? ["mp3"] : ["mp4", "mov", "mp3"])
                    .map((ext) =>
                      link("↓ " + ext.toUpperCase(), media(film.output[ext]) + "?download=1", true),
                    )
                    .join("")
                : ""
            }</div>
          </div>
        </div>
      </div>
      ${inspector()}
    </div>
    <div class="timeline-console">
      <div class="edit-actions">
        ${editButton("split", `${icon("scissors")} פיצול בסמן <kbd>S</kbd>`, disabled)}
        ${editButton("remove", `${icon("trash")} מחיקת מקטע`, disabled)}
        ${editButton("earlier", `${icon("arrowRight")} הזזה מוקדם`, disabled)}
        ${editButton("later", `${icon("arrowLeft")} הזזה מאוחר`, disabled)}
        <span class="action-sep" aria-hidden="true"></span>
        ${editButton("undo", `${icon("undo")} ביטול`, state.undo.length ? "" : "disabled")}
        ${editButton("redo", `${icon("redo")} ביצוע שוב`, state.redo.length ? "" : "disabled")}
      </div>
      <div class="cut-grid ${hasChecks ? "has-checks" : ""}">
        <span class="track-name">זמן</span>
        <div class="cut-ruler"><span>0:00</span><input id="editSeek" aria-label="סמן הזמן" type="range" min="0" step=".01" max="${total()}" value="${state.time}" dir="ltr"><span>${time(total())}</span></div>
        ${lane("picture", audioOnly ? "הקלטה" : "תמונה")}
        ${lane("audio", "שמע")}
        ${lane("subtitles", "כתוביות")}
        ${checkpointLane()}
        <div class="time-indicator"><i id="editNeedle"></i></div>
      </div>
    </div>
    ${qaStudio()}
    ${
      hasChecks
        ? `<div class="lesson-studio-grid">${lessonDesigner()}${delivery()}</div>`
        : ""
    }
    ${notes(film)}`;
  }

  function view(film) {
    open(film);
    const canQuickPreview =
      P.template !== "media" && !state.dirty && !P.films.some((f) => f.draftClips || !f.output);
    return `<section class="cut-room">
      <header class="edit-heading">
        <div>
          <h1>סטודיו עריכה</h1>
          <div class="film-tabs">${P.films
            .map((f) => {
              const isDraft = Boolean(f.draftClips || !f.output);
              return B(
                `<i class="tab-dot ${isDraft ? "is-draft" : "is-ready"}"></i>${esc(f.name)}`,
                "filmTab",
                film.id === f.id ? "selected" : "",
                `data-id="${esc(f.id)}"`,
              );
            })
            .join("")}</div>
        </div>
        <div class="actions">
          ${editButton("import", `${icon("plus")} הוספת קובץ`)}
          ${canQuickPreview ? link(`${icon("eye")} תצוגת לומד`, "/lesson/" + P.id + "/preview") : ""}
          ${B(`${icon("download")} ייצוא העריכה`, "saveFilm", "primary")}
        </div>
      </header>
      <div class="edit-save">
        <span class="save-dot ${state.dirty ? "saving" : ""}"></span>
        <span id="editStatus" role="status">${state.dirty ? "שומר טיוטה…" : "כל השינויים נשמרו"}</span>
        ${editButton("reload", "טעינת הגרסה מהשרת", 'id="editReload" hidden')}
      </div>
      <div id="cutPane">${body()}</div>
    </section>`;
  }

  function showTime() {
    if (!state || !$("#editSeek")) return;
    $("#editSeek").value = state.time;
    $("#timecode").textContent = time(state.time);
    $("#editNeedle").style.left = (total() ? (100 * state.time) / total() : 0) + "%";
  }
  function seek(value) {
    state.time = clamp(value, 0, total());
    const monitor = $("#monitor");
    if (monitor?.controls && monitor.readyState && Number.isFinite(monitor.duration))
      monitor.currentTime = Math.min(state.time, monitor.duration);
    showTime();
  }
  function bind() {
    if (!state) return;
    const monitor = $("#monitor");
    const playButton = $('[data-edit="play"]');
    if (playButton && monitor) {
      monitor.addEventListener("play", () => {
        playButton.textContent = "Ⅱ השהיה";
      });
      monitor.addEventListener("pause", () => {
        playButton.textContent = "▶ הפעלה";
      });
    }
    monitor?.addEventListener("timeupdate", () => {
      if (monitor !== $("#monitor") || !monitor.controls || !state) return;
      state.time = clamp(monitor.currentTime, 0, total());
      showTime();
    });
    monitor?.addEventListener(
      "loadedmetadata",
      () => {
        if (monitor === $("#monitor") && monitor.controls && state) seek(state.time);
      },
      { once: true },
    );
    showTime();
  }
  function draw() {
    if (!$("#cutPane") || !state) return;
    $("#cutPane").innerHTML = body();
    status(state.dirty ? "שומר טיוטה…" : "כל השינויים נשמרו");
    bind();
  }
  function adjust(clip, edge, value) {
    const info = span(clip.sourceId);
    const shortest = Math.min(minClip, info);
    if (edge === "start") clip.start = round(clamp(value, 0, clip.end - shortest));
    else clip.end = round(clamp(value, clip.start + shortest, info));
    if (clip.linked) {
      clip.audioStart = clip.start;
      clip.audioEnd = clip.end;
    }
  }
  function split() {
    const c = state.clips.find((clip) => {
      const delta = state.time - firstTime(clip.id);
      return delta >= minClip - 0.0001 && length(clip) - delta >= minClip - 0.0001;
    });
    if (!c)
      throw Error("יש למקם את הסמן בתוך מקטע ולהשאיר לפחות עשירית שנייה מכל צד.");
    checkpoint();
    const delta = round(state.time - firstTime(c.id));
    const boundary = round(c.start + delta);
    const audioBoundary = round(Math.min(c.audioEnd, c.audioStart + delta));
    const right = {
      ...c,
      id: crypto.randomUUID().replaceAll("-", ""),
      start: boundary,
      audioStart: audioBoundary,
    };
    c.end = boundary;
    c.audioEnd = audioBoundary;
    state.clips.splice(state.clips.indexOf(c) + 1, 0, right);
    state.selected = right.id;
    changed();
  }
  async function preview(play = true) {
    await flush();
    const edit = state;
    const key = JSON.stringify(edit.clips);
    if (!edit.generating) {
      status("מכין תצוגה מקדימה…");
      const path = "editor/" + edit.project + "/" + edit.film.id + "/preview?rev=" + edit.rev;
      edit.generating = api(path, {})
        .then((data) => {
          if (state !== edit || JSON.stringify(edit.clips) !== key) return;
          edit.preview = data;
          draw();
        })
        .finally(() => {
          edit.generating = null;
        });
    }
    await edit.generating;
    if (play && state === edit && edit.preview && $("#monitor")) await $("#monitor").play();
  }
  async function publish() {
    if (!state?.clips.length) throw Error("יש להוסיף מקטע לפני הייצוא.");
    await flush();
    return op({ action: "film", id: state.film.id, clips: copy(state.clips) });
  }
  function openFile(append = false, replaceSound = false) {
    const id = replaceSound ? "editSound" : append ? "editAppend" : "editOpen";
    const title = replaceSound
      ? "החלפת פס הקול במקטע"
      : append
        ? "הוספת קובץ לציר הזמן"
        : "פתיחת קובץ לעריכה";
    modal(
      title,
      `<label for="${id}">קובץ וידאו או שמע מהמחשב</label><input id="${id}" type="file" accept="${accepted}"><small dir="ltr">MP4 · MOV · WebM · MP3 · M4A · WAV</small><p role="status" id="uploadProgress"></p>`,
    );
  }
  async function uploadFile(input) {
    const file = input.files[0];
    if (!file) return;
    if (file.size > 128 * 1024 * 1024) throw Error("גודל הקובץ המרבי הוא 128 מ״ב.");
    const append = input.id !== "editOpen";
    const replaceSound = input.id === "editSound" ? state.selected : "";
    await flush();
    const before = append ? snapshot() : null;
    const name = encodeURIComponent(file.name);
    const path = append
      ? `/api/editor/${P.id}/${state.film.id}/upload?rev=${P.rev}&name=${name}&replaceSound=${encodeURIComponent(replaceSound)}`
      : "/api/editor/new?name=" + name;
    input.disabled = true;
    $("#uploadProgress").textContent = "מכין את הקובץ לעריכה…";
    try {
      const response = await fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream" },
        body: file,
      });
      const result = await response.json();
      if (!response.ok) throw Error(result.error || "טעינת המדיה נכשלה");
      close();
      if (append && P?.id === result.id) {
        state.undo.push(before);
        state.redo = [];
        state.preview = null;
        P = result;
        work();
        const last = replaceSound
          ? state.clips.find((c) => c.id === replaceSound)
          : state.clips.at(-1);
        if (last) {
          state.selected = last.id;
          state.time = firstTime(last.id);
          draw();
        }
      } else await goto("p/" + result.id);
    } finally {
      input.disabled = false;
      if ($("#uploadProgress")) $("#uploadProgress").textContent = "";
    }
  }

  /* Question & Video Comprehension Composer Modal */
  function openQuestionModal(existing = null, defaults = {}) {
    const activeClip = clipAt(state.time);
    const activeScene = P.scenes.find((s) => s.id === activeClip?.sourceId);
    const q = existing || {
      id: "",
      placement: defaults.placement || "video",
      kind: defaults.kind || "mcq",
      filmId: defaults.filmId || state.film.id,
      time: defaults.time !== undefined ? round(defaults.time) : round(state.time),
      sceneId: activeScene?.id || P.scenes.find((s) => s.selected)?.id || "",
      prompt: activeScene ? `בדיקת הבנה: מהי הפעולה הנדרשת בקטע זה?` : "",
      options: activeScene
        ? [activeScene.knowledge, "לדלג על שלב זה ולהמשיך הלאה ללא בדיקה.", "לבצע פעולה זו רק לאחר סיום כל התהליך."]
        : ["", "", ""],
      correctIndex: 0,
      explanation: activeScene ? `מדויק! לפי ההנחיה: ${activeScene.knowledge}` : "",
      hint: "",
    };
    const isEdit = Boolean(existing);
    const scenesOpts =
      '<option value="">ללא שיוך לסצנה</option>' +
      P.scenes
        .filter((s) => s.selected)
        .map(
          (s, i) =>
            `<option value="${esc(s.id)}" ${q.sceneId === s.id ? "selected" : ""}>סצנה ${i + 1}: ${esc(s.script.slice(0, 55))}</option>`,
        )
        .join("");

    modal(
      isEdit ? "עריכת שאלת הבנה" : q.placement === "video" ? "עצירת הבנה חדשה בווידאו" : "שאלת תרגול חדשה",
      `<form id="questionForm" data-qid="${esc(q.id)}">
        <div class="grid2">
          <div>
            <label for="qPlacement">מיקום השאלה בלומדה</label>
            <select id="qPlacement">
              <option value="video" ${q.placement === "video" ? "selected" : ""}>עצירת הבנה בתוך הווידאו</option>
              <option value="practice" ${q.placement === "practice" ? "selected" : ""}>שאלת תרגול / מבחן מסכם</option>
            </select>
          </div>
          <div>
            <label for="qKind">סוג השאלה</label>
            <select id="qKind">
              <option value="mcq" ${q.kind === "mcq" ? "selected" : ""}>בחירה מרובה (2–4 אפשרויות)</option>
              <option value="boolean" ${q.kind === "boolean" ? "selected" : ""}>נכון / לא נכון</option>
              <option value="open" ${q.kind === "open" ? "selected" : ""}>שאלת הבנה פתוחה</option>
            </select>
          </div>
        </div>
        <div id="qVideoTiming" class="grid2 q-timing-box" ${q.placement === "video" ? "" : "hidden"}>
          <div>
            <label for="qFilm">סרטון</label>
            <select id="qFilm">${P.films
              .map(
                (f) =>
                  `<option value="${esc(f.id)}" ${(q.filmId || state.film.id) === f.id ? "selected" : ""}>${esc(f.name)}</option>`,
              )
              .join("")}</select>
          </div>
          <div>
            <label for="qTime">שנייה לעצירת הווידאו</label>
            <div class="row nowrap-row">
              <input id="qTime" type="number" min="0" max="7200" step="0.1" dir="ltr" value="${q.time ?? 0}">
              ${editButton("usePlayheadQ", "מהנגן", 'class="sm quiet"')}
            </div>
          </div>
        </div>
        <label for="qPrompt">נוסח השאלה</label>
        <textarea id="qPrompt" rows="2" required maxlength="500" placeholder="כתבו שאלת הבנה ברורה ומדויקת…">${esc(q.prompt)}</textarea>
        <div id="qOptionsWrap"></div>
        <div class="grid2">
          <div>
            <label for="qScene">שיוך לסצנה (לצפייה חוזרת בקטע)</label>
            <select id="qScene">${scenesOpts}</select>
          </div>
          <div>
            <label for="qHint">רמז קצר (אופציונלי)</label>
            <input id="qHint" maxlength="400" value="${esc(q.hint || "")}" placeholder="למשל, שימו לב לצבע שנבחר בשלב 2">
          </div>
        </div>
        <label for="qExplanation">משוב והסבר ללומד (או נקודות מפתח לשאלה פתוחה)</label>
        <textarea id="qExplanation" rows="2" maxlength="800" placeholder="יוצג ללומד לאחר בחירת תשובה…">${esc(q.explanation || "")}</textarea>
        <div class="actions">
          <button type="submit" class="primary">${isEdit ? "שמירת השינויים" : "הוספת השאלה"}</button>
          ${B("ביטול", "close", "quiet")}
        </div>
      </form>`,
    );
    renderQuestionOptions(q.kind, q.options, q.correctIndex);
  }

  function renderQuestionOptions(kind, opts = [], correctIndex = 0) {
    const wrap = $("#qOptionsWrap");
    if (!wrap) return;
    if (kind === "open") {
      wrap.innerHTML = `<div class="inset small-inset">בשאלה פתוחה הלומד כותב תשובה חופשית ומשווה אותה להסבר / נקודות המפתח שתזינו למטה.</div>`;
      return;
    }
    const list =
      kind === "boolean"
        ? [opts[0] || "נכון", opts[1] || "לא נכון"]
        : opts.length >= 2
          ? opts.slice(0, 4)
          : ["", "", ""];
    const ci = clamp(Number(correctIndex) || 0, 0, list.length - 1);
    wrap.innerHTML = `<div class="q-opts-editor">
      <div class="row between"><label>תשובות אפשריות (סמנו את התשובה הנכונה)</label>${kind === "mcq" && list.length < 4 ? editButton("addQOption", "＋ אפשרות", 'class="sm quiet"') : ""}</div>
      ${list
        .map(
          (val, i) => `<div class="q-opt-row">
            <label class="q-radio" title="סמנו כתשובה הנכונה"><input type="radio" name="qCorrect" value="${i}" ${i === ci ? "checked" : ""}><span>${LETTERS[i] || i + 1}</span></label>
            <input type="text" class="q-opt-input" required maxlength="240" value="${esc(val)}" placeholder="אפשרות תשובה ${i + 1}…">
            ${kind === "mcq" && list.length > 2 ? editButton("removeQOption", "×", `class="sm quiet icon-btn" data-idx="${i}" aria-label="הסרת אפשרות"`) : ""}
          </div>`,
        )
        .join("")}
    </div>`;
  }

  async function saveQuestionForm(form) {
    const qid = form.dataset.qid || crypto.randomUUID().replaceAll("-", "");
    const placement = $("#qPlacement").value;
    const kind = $("#qKind").value;
    const prompt = $("#qPrompt").value.trim();
    const explanation = $("#qExplanation").value.trim();
    const hint = $("#qHint").value.trim();
    const sceneId = $("#qScene").value || null;
    const filmIdVal = placement === "video" ? $("#qFilm").value : null;
    const timeVal = placement === "video" ? Number($("#qTime").value || 0) : null;
    let options = [];
    let correctIndex = 0;
    if (kind !== "open") {
      options = [...form.querySelectorAll(".q-opt-input")].map((i) => i.value.trim());
      const checked = form.querySelector('input[name="qCorrect"]:checked');
      correctIndex = checked ? Number(checked.value) : 0;
    }
    const item = {
      id: qid,
      placement,
      kind,
      filmId: filmIdVal,
      time: timeVal,
      sceneId,
      prompt,
      options,
      correctIndex,
      explanation,
      hint,
    };
    const next = copy(questions());
    const idx = next.findIndex((x) => x.id === qid);
    if (idx >= 0) next[idx] = item;
    else next.push(item);
    await op({ action: "questions", questions: next });
    close();
    toast(idx >= 0 ? "השאלה עודכנה" : "השאלה נוספה ללומדה");
  }

  async function updateLessonField(target) {
    const key = target.dataset.lessonField;
    if (!key) return;
    if (key === "template") {
      await op({ action: "lessonSettings", template: target.value });
      return toast("תבנית הלומדה עודכנה");
    }
    const currentSettings = { ...(P.lessonSettings || {}) };
    if (key === "passScore") currentSettings.passScore = Number(target.value);
    else currentSettings[key] = target.checked;
    await op({ action: "lessonSettings", settings: currentSettings });
    toast("הגדרות הלומדה נשמרו");
  }

  async function act(action, el) {
    if (action === "import") return openFile(true);
    if (action === "replaceSound") return openFile(true, true);
    if (!state) return;
    if (action === "addVideoQuestion")
      return openQuestionModal(null, { placement: "video", filmId: state.film.id, time: state.time });
    if (action === "addPracticeQuestion")
      return openQuestionModal(null, { placement: "practice" });
    if (action === "usePlayheadQ") {
      if ($("#qTime")) $("#qTime").value = round(state.time);
      return;
    }
    if (action === "addQOption") {
      const inputs = [...document.querySelectorAll("#questionForm .q-opt-input")].map((i) => i.value);
      const checked = Number(document.querySelector('#questionForm input[name="qCorrect"]:checked')?.value || 0);
      return renderQuestionOptions("mcq", [...inputs, ""], checked);
    }
    if (action === "removeQOption") {
      const idx = Number(el?.dataset.idx);
      const inputs = [...document.querySelectorAll("#questionForm .q-opt-input")].map((i) => i.value);
      inputs.splice(idx, 1);
      const checked = Number(document.querySelector('#questionForm input[name="qCorrect"]:checked')?.value || 0);
      return renderQuestionOptions("mcq", inputs, Math.min(checked, inputs.length - 1));
    }
    if (action === "autoQuestions") {
      await op({ action: "autoQuestions", placement: "both", filmId: state.film.id });
      return toast("נוצרו עצירות הבנה בווידאו ושאלות תרגול מהסצנות");
    }
    if (action === "filterQ") {
      state.qFilter = el?.dataset.qf || "all";
      return draw();
    }
    if (action === "jumpQuestion" || action === "previewQuestion") {
      const q = questions().find((item) => item.id === el?.dataset.qid);
      if (!q) return;
      if (q.filmId && q.filmId !== state.film.id) {
        filmId = q.filmId;
        work();
      }
      if (typeof q.time === "number") seek(q.time);
      state.previewQuestionId = q.id;
      return draw();
    }
    if (action === "closeQPreview") {
      state.previewQuestionId = null;
      return draw();
    }
    if (action === "editQuestion") {
      const q = questions().find((item) => item.id === el?.dataset.qid);
      if (q) openQuestionModal(q);
      return;
    }
    if (action === "deleteQuestion") {
      const qid = el?.dataset.qid;
      const next = questions().filter((item) => item.id !== qid);
      if (state.previewQuestionId === qid) state.previewQuestionId = null;
      await op({ action: "questions", questions: next });
      return toast("השאלה הוסרה");
    }
    if (action === "setTheme") {
      const themeName = el?.dataset.theme;
      if (!themeName) return;
      await op({
        action: "lessonSettings",
        settings: { ...(P.lessonSettings || {}), theme: themeName },
      });
      return toast("ערכת העיצוב של הלומד עודכנה");
    }
    if (action === "stepBack") return seek(state.time - 1);
    if (action === "stepFwd") return seek(state.time + 1);
    if (action === "newVoice") {
      const scene = P.scenes.find((s) => s.id === current()?.sourceId);
      if (!scene) return;
      modal(
        "הפקת קריינות חדשה",
        `<p>${esc(scene.script)}</p><p>הטקסט יישלח להפקה בתשלום בקול <bdi>${esc(S.speech.voice)}</bdi> של <bdi>${esc(S.speech.model)}</bdi>. ההקלטה תתעדכן בסרטונים המשתמשים בקריינות הסצנה.</p>${editButton("confirmVoice", "אישור והפקת קריינות", 'class="primary"')}`,
      );
      return;
    }
    if (action === "confirmVoice") {
      const sceneId = current().sourceId;
      close();
      return op({ action: "renarrate", id: sceneId, consent: true });
    }
    if (action === "reload") {
      leave();
      await refresh();
      return;
    }
    if (action === "preview") return preview();
    if (action === "play") {
      const m = $("#monitor");
      if (!m?.controls) return preview();
      return m.paused ? m.play() : m.pause();
    }
    if (action === "split") return split();
    if (["undo", "redo"].includes(action)) {
      const stack = state[action];
      if (!stack.length) return;
      state[action === "undo" ? "redo" : "undo"].push(snapshot());
      Object.assign(state, stack.pop());
      return changed();
    }
    const clip = current();
    const index = state.clips.indexOf(clip);
    if (!clip) return;
    if (action === "remove") {
      checkpoint();
      state.clips.splice(index, 1);
      state.selected = state.clips[Math.min(index, state.clips.length - 1)]?.id;
    } else if (action === "earlier" || action === "later") {
      const target = index + (action === "earlier" ? -1 : 1);
      if (target < 0 || target >= state.clips.length) return;
      checkpoint();
      state.clips.splice(target, 0, state.clips.splice(index, 1)[0]);
      state.time = firstTime(clip.id);
    } else return;
    changed();
  }

  function field(input) {
    const c = current();
    const key = input.dataset.field;
    if (!c || !key) return;
    if (
      ["start", "end", "audioStart", "audioEnd", "gain"].includes(key) &&
      (input.value === "" || !Number.isFinite(input.valueAsNumber))
    )
      return draw();
    checkpoint();
    if (key === "start" || key === "end") adjust(c, key, input.valueAsNumber);
    else if (key === "linked") {
      c.linked = input.checked;
      if (c.linked) {
        delete c.audioSourceId;
        c.audioStart = c.start;
        c.audioEnd = c.end;
      }
    } else if (key === "audioSourceId") {
      c.audioSourceId = input.value;
      c.audioStart = 0;
      c.audioEnd = round(Math.min(source(input.value).duration || length(c), length(c)));
    } else if (key === "audioStart") c.audioStart = round(clamp(input.valueAsNumber, 0, c.audioEnd));
    else if (key === "audioEnd")
      c.audioEnd = round(clamp(input.valueAsNumber, c.audioStart, span(c.audioSourceId || c.sourceId, true)));
    else if (key === "gain") c.gain = clamp(input.valueAsNumber, 0, 2);
    else if (key === "muted") c.muted = input.checked;
    else if (["element", "caption"].includes(key)) c[key] = input.value;
    if (["caption", "element", "start", "end", "audioStart", "audioEnd"].includes(key)) {
      changed(false);
      const sub = document.querySelector(".subtitles [aria-pressed=true]>span");
      if (sub) sub.textContent = c.caption || "—";
      if (key === "start" || key === "end") {
        input.value = c[key];
        $("#editSeek").max = total();
        document.querySelectorAll("[data-segment]").forEach((b) => {
          if (b.dataset.segment === c.id) b.style.flexGrow = length(c);
        });
        showTime();
      }
    } else changed();
  }

  document.addEventListener("click", (e) => {
    const edit = e.target.closest("[data-edit]");
    if (edit) {
      act(edit.dataset.edit, edit).catch(error);
      return;
    }
    const segment = e.target.closest("[data-segment]");
    if (!segment || !state || e.target.closest("[data-edge]")) return;
    state.selected = segment.dataset.segment;
    const r = segment.getBoundingClientRect();
    const offset = e.detail ? clamp((e.clientX - r.left) / r.width, 0, 1) * length(current()) : 0;
    state.time = firstTime(state.selected) + offset;
    draw();
    if ($("#monitor")?.readyState) seek(state.time);
  });
  document.addEventListener("input", (e) => {
    if (e.target.id === "editSeek") seek(Number(e.target.value));
    if (
      e.target.closest(".edit-inspector") &&
      ["caption", "element"].includes(e.target.dataset.field)
    ) {
      if (!e.target.dataset.undoStarted) {
        checkpoint();
        e.target.dataset.undoStarted = "1";
      }
      current()[e.target.dataset.field] = e.target.value;
      changed(false);
      const sub = document.querySelector(".subtitles [aria-pressed=true]>span");
      if (sub) sub.textContent = current().caption || "—";
      const undo = document.querySelector('[data-edit="undo"]');
      if (undo) undo.disabled = false;
    }
    if (e.target.dataset.field === "gain" && $("#gainValue"))
      $("#gainValue").textContent = Math.round(e.target.valueAsNumber * 100) + "%";
  });
  document.addEventListener("change", (e) => {
    if (["editAppend", "editOpen", "editSound"].includes(e.target.id))
      uploadFile(e.target).catch(error);
    if (e.target.id === "qPlacement") {
      const box = $("#qVideoTiming");
      if (box) box.hidden = e.target.value !== "video";
      return;
    }
    if (e.target.id === "qKind") {
      return renderQuestionOptions(e.target.value, [], 0);
    }
    if (e.target.dataset.lessonField) {
      updateLessonField(e.target).catch(error);
      return;
    }
    if (e.target.dataset.undoStarted) delete e.target.dataset.undoStarted;
    else if (e.target.closest(".edit-inspector")) field(e.target);
  });
  document.addEventListener("pointerdown", (e) => {
    const grip = e.target.closest("[data-edge]");
    if (!grip || !state) return;
    e.preventDefault();
    const clip = current();
    const edge = grip.dataset.edge;
    const original = clip[edge],
      x = e.clientX;
    const secondsPerPixel = total() / grip.closest(".cut-track").getBoundingClientRect().width;
    grip.setPointerCapture(e.pointerId);
    const originalClip = copy(clip);
    let started = false;
    const move = (event) => {
      if (!started) {
        checkpoint();
        started = true;
      }
      adjust(clip, edge, original + (event.clientX - x) * secondsPerPixel);
      grip.closest(".edit-segment").style.flexGrow = length(clip);
      const field = $('.edit-inspector [data-field="' + edge + '"]');
      if (field) field.value = clip[edge];
      status("משך המקטע " + time(length(clip)));
    };
    const finish = (event) => {
      grip.removeEventListener("pointermove", move);
      grip.removeEventListener("pointerup", finish);
      grip.removeEventListener("pointercancel", finish);
      if (!started) return;
      if (event.type === "pointercancel") {
        Object.assign(clip, originalClip);
        state.undo.pop();
        draw();
      } else changed();
    };
    grip.addEventListener("pointermove", move);
    grip.addEventListener("pointerup", finish);
    grip.addEventListener("pointercancel", finish);
  });
  document.addEventListener("keydown", (e) => {
    if (
      !state ||
      !$("#cutPane") ||
      $("#modal")?.open ||
      e.target.closest(
        "input:not(#editSeek),textarea,select,[contenteditable],video,audio,button,a",
      ) ||
      e.altKey
    )
      return;
    const key = e.key.toLowerCase(),
      command = e.ctrlKey || e.metaKey;
    let action =
      command && key === "z"
        ? e.shiftKey
          ? "redo"
          : "undo"
        : !command && key === "s"
          ? "split"
          : !command && key === "delete"
            ? "remove"
            : !command && key === " "
              ? "play"
              : "";
    if (!action) return;
    e.preventDefault();
    act(action).catch(error);
  });
  window.addEventListener("pagehide", () => {
    if (!state?.dirty || state.blocked || state.saving) return;
    fetch("/api/project/" + state.project, {
      method: "POST",
      keepalive: true,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: "draft",
        id: state.film.id,
        rev: state.rev,
        clips: state.clips,
      }),
    }).catch(() => {});
  });
  return {
    view,
    bind,
    flush,
    leave,
    publish,
    openFile,
    saveQuestionForm,
    position: () => state?.time || 0,
  };
})();
